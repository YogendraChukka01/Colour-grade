# Chroma Engine V1

A local photo grading studio built around an adaptive CPU colour pipeline. Drop in a JPEG, PNG or WebP, compare the original and graded previews, then export at the original oriented dimensions. The studio opens with an editable sample. All three examples use the same upload and processing path as your photographs.

[![Before-and-after colour grading in Chroma Engine](docs/studio.png)](benchmarks/comparison.jpg)

[View the comparison sheet](benchmarks/comparison.jpg) · [How it was evaluated](benchmarks/README.md)

This version grades **uploaded still photos**. It changes colour without regenerating the image; real-time camera grading is not part of V1.

## Run locally

Use Python 3.12, uv, Node 24 and npm 11. From the repository root run

```sh
sh scripts/setup.sh
sh scripts/start.sh
```

Open **http://127.0.0.1:3000**. The setup step installs locked dependencies and builds the studio. Once installed, the default workflow runs offline. On a cloud machine with a read-only home directory, prefix setup with `UV_CACHE_DIR=/tmp/uv npm_config_cache=/tmp/npm`.

Alternatively run `docker compose up --build` and use the same address. On this managed cloud machine, use `sh scripts/cloud-docker.sh` followed by `docker compose up --no-build` to mount the host trust bundle during build. The container runs as an unprivileged user. Use one API worker because image sessions live in process memory.

For hot reload use separate terminals for `.venv/bin/uvicorn backend.main:app --reload --port 8100` and `npm --prefix frontend run dev`. Stop the single-server studio first. Vite proxies the API on port 8100.

## Deploy on Render

Create a **Blueprint** in the Render dashboard and connect this GitHub repository.
Render reads `render.yaml` from `main` and builds the Docker image. Keep a single
instance so the upload, preview and export requests share image sessions. The
Blueprint selects the Free plan and sets hosted limits of 12 MiB per upload and
13 megapixels per image. Local limits are unchanged. Free services can sleep,
which clears image sessions.

After Render reports the service is live, open its URL, upload a photo, change an
adjustment and export a PNG. Check that the export has the original oriented
dimensions.

## Grade a photo

1. Select **Upload** or drop a file. Auto chooses a direction based on scene cues and calculates the adjustments.
2. **Colour only** is on by default. It preserves the luminance of each source pixel while grading colour. Turn it off to enable exposure, contrast and other tone controls. Drag the comparison divider. Switch to **Original** or **Graded** for an unobstructed view.
3. Try an aesthetic and adjust intensity. Expand **Grading decisions** for the measured inputs. Scroll down for manual adjustments.
4. **Reset** shows the normalized source at zero intensity. **Auto Grade** resets manual offsets and recomputes the automatic result.
5. Export PNG for lossless pixels, or use JPEG or WebP for smaller files. JPEG is unavailable for inputs with alpha.

### Use a custom LUT

Select **Import .cube LUT** under **Custom LUT**, then adjust **LUT strength**.
The LUT is applied over the selected aesthetic in both preview and export.
It uses the colour-only brightness lock and skin protection when enabled.
Choose a display-ready 3D LUT intended for sRGB input, with 2–65 points per axis
and output values from 0 to 1. Supported files are at most 16 MiB. Camera-log
LUTs and files with a 1D shaper are outside this workflow.

### Inspect the grade

Under **Image structure**, select **Focus** to see likely areas of visual attention, **Detail** to inspect local edges and texture, or **Colour cast** to see local deviations from the global neutral estimate. Cyan highlights stronger focus and detail. The cast overlay shows estimated colour shifts. These overlays are for inspection only. Select **Compare** to return to the grade.

The engine softens colour shifts over strong edges and likely subjects. It compensates for opposing colour casts using nearby neutral midtones. The focus estimate uses face detection, texture and colour contrast with the outer frame. It can pick up distinctive background objects. For closest brightness fidelity, export PNG. JPEG and WebP compression can change individual pixels.

### What drives the image analysis

The default detector uses OpenCV's trained Haar cascade to find probable faces. Scene labels, light direction, colour casts, skin likelihood and grading decisions use documented statistical rules. The score displayed for a scene measures heuristic support. It has no calibrated probability interpretation. No neural network generates pixels. The engine never warps geometry, retouches texture or replaces image regions.

The eleven aesthetic targets influence the desired tonal span, median lightness, chroma, shadow and highlight colour, and black level. Image measurements determine the actual corrections. A quality check can reduce strength or revert to the normalized input.

**Optional face inference** runs locally. Execute `.venv/bin/python -m backend.models.faces` to fetch OpenCV Zoo's [YuNet March 2023 model](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) under its MIT license. The installer checks the upstream LFS SHA-256 before writing the file. Restart the server. OpenCV DNN can run the model directly. For the optional ONNX Runtime adapter use `uv sync --locked --extra inference`. It prefers CUDA if the installed runtime provides it. The locked package uses CPU. The Docker build excludes local weights. Check /api/capabilities for the active provider. No model download happens during setup or upload.

## Testing and evaluation

Run these commands from the root with the studio running on port 3000. Use a locally installed Chromium or install Playwright's Chromium and omit CHROMIUM_PATH.

```sh
.venv/bin/pytest -q
.venv/bin/ruff check backend tests benchmarks scripts
npm --prefix frontend test
CHROMIUM_PATH=/usr/bin/chromium npm --prefix frontend run e2e
.venv/bin/python -m benchmarks.evaluate
```

- [Evaluation, measurements and limitations](benchmarks/README.md) · [Comparison sheet](benchmarks/comparison.jpg) · [Raw results](benchmarks/results.json)
- [Architecture and future training](docs/architecture.md) · [API guide](docs/api.md) · [Image provenance](datasets/README.md)
- The tested stack includes Python 3.12.14, NumPy 2.5.5, OpenCV 4.14.0.94, Pillow 13.0.0, FastAPI 0.168.0, Pydantic 2.14.4, React 19, TypeScript 7, Vite 8 and Tailwind 4. Exact versions are in uv.lock and frontend/package-lock.json.
- Check current advisories with `.venv/bin/python scripts/audit.py` and `npm --prefix frontend audit`. Both require network access.

## Privacy and scope

Photos are sent to the machine running FastAPI. Run locally to keep processing on your own device. The server retains at most 12 image sessions in RAM and expires them after 30 minutes of inactivity. Restarting the server clears them. Exports omit source EXIF including GPS. Keep this single-user service on a trusted network. It has no account system or public deployment protection.

V1 targets 8-bit sRGB output. Colour management can discard out-of-gamut detail and high bit depth. Already clipped detail cannot be recovered. Skin masks are approximate. Review faces, saturated light sources and unusual lighting before exporting. Camera capture, video, RAW and model training are outside V1.

All rights reserved for original project code. Third-party software and photographs retain their respective licenses.
