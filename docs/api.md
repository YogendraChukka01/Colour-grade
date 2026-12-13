# HTTP API

FastAPI serves interactive documentation at /docs and the schema at /openapi.json. All requests use the studio origin. Include Content-Length on POST requests. Server-Timing reports elapsed milliseconds through response preparation.

| Method and route | Input | Result |
| --- | --- | --- |
| GET /health | none | status |
| GET /api/styles | none | style names and manual control keys |
| GET /api/capabilities | none | formats, byte and pixel limits, TTL, inference method and device |
| POST /api/analyze | multipart file field named file | id, dimensions, alpha flag, original preview as PNG data URL, analysis |
| POST /api/grade | settings JSON | resolved config and quality diagnostics |
| POST /api/preview | settings JSON | same plus a graded PNG data URL |
| POST /api/export | settings JSON | image attachment, X-Intensity and X-Quality headers |

Use the returned opaque id for subsequent calls. Example with the bundled sample and a running server

```sh
base=http://127.0.0.1:3000
id=$(curl -fsS -F file=@frontend/public/coffee.png "$base/api/analyze" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -fsS "$base/api/export" -H 'Content-Type: application/json' \
  -d "{\"id\":\"$id\",\"style\":\"Cinematic\",\"intensity\":0.7,\"protect\":true,\"manual\":{\"exposure\":0.1},\"format\":\"PNG\"}" \
  -o /tmp/chroma.png
```

Only id is required. Defaults are Auto, intensity 1, protect true, no manual offsets and PNG. Intensity is 0–1 and each manual offset is normalized to −1 through 1. Exposure offsets span ±1.5 EV before bounding. Format accepts PNG, JPEG and WEBP. WebP dimensions cannot exceed 16,383. Grading is stateless relative to earlier edits. Send the complete desired settings each time.

Analysis includes scene scores, face count, subject and background lightness estimates where available, relative temperature, tonal and saturation statistics, six or fewer dominant colours, 64 bins per RGB channel, and 5th, median and 95th percentile LAB/HSV triplets. Correction parameters are unblended. The returned intensity reflects any safety reductions.

Errors use an error object with code and message for application failures. Expired IDs return 404, absent lengths 411, large bodies 413, invalid images or settings 422, overload 503 and processing timeouts 504. Re-upload on expiry. HTTP parsing failures may use framework error bodies.

Export these variables in the shell or set them in Compose's .env file. MAX_UPLOAD_MB defaults to 40 MiB, MAX_PIXELS to 48000000, TTL_SECONDS to 1800 and TIMEOUT_SECONDS to 120. The server rejects animated images, sides above 32,000 pixels and unrecognized formats. It accepts up to four pending POST requests with one compute worker. Timeouts stop waiting for results. Already running native operations may complete in the worker.
