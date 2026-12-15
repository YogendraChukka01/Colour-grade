import asyncio
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.formparsers import MultiPartParser

from backend.core.images import LIMIT
from backend.engine.correction.cube import MAX_CUBE_BYTES
from backend.engine.segmentation import model
from backend.schemas import RequestConfig, controls, styles
from backend.services import ingest, process, prune, register_lut, ttl

maximum = int(os.getenv("MAX_UPLOAD_MB", "40")) * 1024**2
timeout = int(os.getenv("TIMEOUT_SECONDS", "120"))
pool = ThreadPoolExecutor(1)
slots = asyncio.Semaphore(4)
MultiPartParser.spool_max_size = max(maximum, MAX_CUBE_BYTES) + 65536


async def run(fn, *args):
    return await asyncio.wait_for(
        asyncio.get_running_loop().run_in_executor(pool, fn, *args), timeout
    )


@asynccontextmanager
async def lifespan(app):
    async def cleanup():
        while True:
            await asyncio.sleep(30)
            await asyncio.get_running_loop().run_in_executor(pool, prune)

    task = asyncio.create_task(cleanup())
    yield
    task.cancel()


app = FastAPI(title="Chroma Engine", version="1.0", lifespan=lifespan)


def error(code, msg):
    return JSONResponse({"error": {"code": code, "message": msg}}, status_code=code)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return error(422, "Invalid settings or image ID")


@app.middleware("http")
async def guard(request: Request, call_next):
    start = time.monotonic()
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or "transfer-encoding" in request.headers:
            return error(411, "Content-Length required")
        max_body = {
            "/api/analyze": maximum + 65536,
            "/api/luts": MAX_CUBE_BYTES + 65536,
        }
        if int(length) > max_body.get(request.url.path, 16384):
            return error(413, "Request too large")
        if request.headers.get("sec-fetch-site") == "cross-site":
            return error(403, "Cross-site upload blocked")
    try:
        if request.method == "POST":
            if slots.locked():
                return error(503, "Busy. Retry shortly.")
            async with slots:
                result = await asyncio.wait_for(call_next(request), timeout + 5)
        else:
            result = await call_next(request)
    except KeyError:
        return error(404, "Image expired. Upload again.")
    except ValueError as e:
        return error(422, str(e))
    except TimeoutError:
        return error(504, "Processing timed out")
    except Exception:
        return error(500, "Processing failed")
    result.headers["Server-Timing"] = (
        f"total;dur={(time.monotonic() - start) * 1000:.1f}"
    )
    result.headers["Cache-Control"] = "no-store"
    return result


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/styles")
def options():
    return dict(styles=styles, controls=controls)


@app.get("/api/capabilities")
def capabilities():
    return dict(
        formats=["JPEG", "PNG", "WEBP"],
        max_bytes=maximum,
        max_pixels=LIMIT,
        ttl=ttl,
        detector="YuNet" if model() is not None else "Haar",
        scene="heuristics",
        device=getattr(model(), "device", "CPU"),
    )


@app.post(
    "/api/analyze",
    openapi_extra={
        "requestBody": {
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                }
            }
        }
    },
)
async def analyze(request: Request):
    async with request.form(max_files=1, max_fields=0) as form:
        file = form.get("file")
        if not file:
            return error(422, "Missing file")
        data = await file.read(maximum + 1)
        if len(data) > maximum:
            return error(413, "Image too large")
    return await run(ingest, data)


@app.post("/api/luts")
async def upload_lut(request: Request):
    async with request.form(max_files=1, max_fields=0) as form:
        file = form.get("file")
        if not file or not hasattr(file, "read"):
            return error(422, "Choose a .cube file")
        data = await file.read(MAX_CUBE_BYTES + 1)
        if len(data) > MAX_CUBE_BYTES:
            return error(413, "LUT exceeds 16 MiB")
    return await run(register_lut, data)


@app.post("/api/grade")
async def grade(req: RequestConfig):
    return await run(process, req, "grade")


@app.post("/api/preview")
async def preview(req: RequestConfig):
    return await run(process, req, "preview")


@app.post("/api/export")
async def export(req: RequestConfig):
    data, intensity, q = await run(process, req, "export")
    return Response(
        data,
        media_type="image/" + req.format.lower(),
        headers={
            "X-Intensity": str(intensity),
            "X-Quality": json.dumps(q),
            "Content-Disposition": "attachment; filename=chroma." + req.format.lower(),
        },
    )
