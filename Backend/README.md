# AnimaOCR backend

FastAPI backend for the AnimaOCR app. It exposes one application endpoint:

```text
POST /api/ocr
Body:     {"image": "<base64 or data:image/...;base64,...>", "model": "crnn_vgg16_bn"}
Response: {"text": "recognized text", "confidence": 0.93, "model": "crnn_vgg16_bn"}
```

The endpoint validates and decodes the image, runs the requested model from the
repository, and returns recognized text. Chat history is intentionally **not**
stored on the server; the frontend keeps it in browser cookies. There are no chat
or user endpoints.

## Quick start

Run commands from the repository root:

```powershell
python -m pip install -r Backend/requirements.txt
python -m uvicorn Backend.main:app --reload --port 8000
```

Or, for local development:

```powershell
python -m Backend.main
# or, from the repository root:
python Backend/main.py
```

`Backend/.env` is optional. Copy `Backend/.env.example` to `Backend/.env` to
change CORS origins, upload limits, rate limits, model paths, or LLM server
settings.

For a CPU-only installation (recommended for this backend):

```powershell
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
python -m pip install -r Backend/requirements.txt
```

### Model weights

The CRNN model is configured for docTR's **French** vocabulary (126 characters,
127 output classes including the CTC blank). The official French
`crnn_vgg16_bn` checkpoint loads as-is.

The backend resolves recognition weights in this order:

1. `CRNN_WEIGHTS_PATH` from the environment/`.env`, relative to the repository
   root (or an absolute path).
2. The most recent `CRNN_VGG16_BN/checkpoints/*/best.pt` produced by training.
3. `CRNN_VGG16_BN/weights/crnn_vgg16_bn-french.pt`, if already downloaded.
4. Download the official checkpoint from `CRNN_WEIGHTS_URL` (defaults to
   docTR's v0.12.0 `crnn_vgg16_bn` release, about 63 MB) and cache it at the path
   from the previous step.

The first OCR request can therefore take longer because of the one-time
download. If you train your own checkpoint on the b-mod dataset:

```powershell
python -m CRNN_VGG16_BN.train --data-dir b-mod_lines --device cuda --amp --epochs 10
# restart uvicorn afterwards; the newest CRNN_VGG16_BN/checkpoints/*/best.pt is used
```

To point at a specific checkpoint:

```powershell
$env:CRNN_WEIGHTS_PATH = "CRNN_VGG16_BN\checkpoints\2026-12-16_120000\best.pt"
python -m uvicorn Backend.main:app --reload --port 8000
```

### Available models

| Model name | Pipeline |
|---|---|
| `crnn_vgg16_bn` | Raw CRNN line/word recognition |
| `llm` | CRNN recognition followed by Qwen OCR post-processing |

The `llm` model uses the Qwen server configured by `LLM_BASE_URL`. The default
is the team's OpenAI-compatible endpoint at `http://192.168.1.108:8080/v1`.
Qwen settings are documented in [`LLM/README.md`](../LLM/README.md).

## API

### Request

```json
{
  "image": "<raw base64 or data:image/png;base64,...>",
  "model": "crnn_vgg16_bn"
}
```

- `image` is required and can include a data-URL prefix.
- `model` is required and case-insensitive: `crnn_vgg16_bn` or `llm`.
- Images are limited to 10 MB and 25 million pixels by default.
- Supported input formats: JPEG, PNG, WebP, BMP, TIFF, GIF.

Use `"model": "llm"` to run CRNN followed by Qwen correction:

```json
{
  "image": "<base64>",
  "model": "llm"
}
```

Example (PowerShell):

```powershell
$bytes = [IO.File]::ReadAllBytes("C:\path\to\crop.png")
$payload = @{
    image = [Convert]::ToBase64String($bytes)
    model = "llm"
} | ConvertTo-Json -Compress

Invoke-RestMethod `
    -Uri "http://localhost:8000/api/ocr" `
    -Method Post `
    -ContentType "application/json" `
    -Body $payload
```

Example (bash, curl):

```bash
python - <<'PY'
import base64, json, urllib.request
image = base64.b64encode(open("crop.png", "rb").read()).decode()
body = json.dumps({"image": image, "model": "crnn_vgg16_bn"}).encode()
req = urllib.request.Request(
    "http://localhost:8000/api/ocr",
    data=body,
    headers={"Content-Type": "application/json"},
)
print(urllib.request.urlopen(req).read().decode())
PY
```

### Response

```json
{
  "text": "Invoice 1200",
  "confidence": 0.9321,
  "model": "llm"
}
```

`confidence` is the underlying CRNN minimum winning-character probability (a
heuristic, not a calibrated word probability). Qwen does not provide a separate
confidence.

### Errors

| Status | Meaning |
|---|---|
| `400` | Invalid base64/image, unsupported image format, or unknown model |
| `413` | Image exceeds the byte or pixel limit |
| `422` | Missing/invalid request fields |
| `429` | Per-client rate limit exceeded |
| `503` | CRNN weights/runtime unavailable, or the LLM server is unavailable |
| `500` | Unexpected server error |

The API docs are at `/docs`/`/redoc` in development and are disabled when
`ENVIRONMENT=production`.

## Frontend integration

The frontend is in [`Frontend/OCR Frontend`](../Frontend/OCR%20Frontend). It:

- selects an image file and converts it to base64 with `FileReader`,
- sends `{image, model}` to this endpoint,
- lets the user choose `CRNN VGG16-BN` or `CRNN + Qwen3-8B`,
- displays the returned text, model, and confidence,
- stores chat history in browser cookies (not in this backend).

Run it with:

```powershell
cd "Frontend/OCR Frontend"
npm install
npm run dev
```

It defaults to `http://localhost:8000`. Set `VITE_API_URL` in `.env` to point at
another deployment, and add the frontend's origin to `ALLOWED_ORIGINS` here.

Chat cookies:

- `anima_chats_0`, `anima_chats_1`, ...: base64url JSON chunks
- `anima_chats_chunks`: number of chunks
- 30-day expiry; oldest chats are trimmed if the cookie budget is full
- images are not persisted in cookies, only text/filename/model/confidence

## Configuration

Copy `Backend/.env.example` to `Backend/.env` and adjust as needed.

| Variable | Default | Purpose |
|---|---|---|
| `ENVIRONMENT` | `development` | Set to `production` to disable docs |
| `ALLOWED_ORIGINS` | localhost Vite origins | Semicolon/comma-separated CORS origins |
| `ALLOWED_HOSTS` | `localhost;127.0.0.1;testserver` | Semicolon/comma-separated trusted Host headers |
| `MAX_IMAGE_BYTES` | `10000000` | Maximum decoded image size |
| `MAX_IMAGE_PIXELS` | `25000000` | Maximum decoded pixel count |
| `OCR_RATE_LIMIT` | `60/minute` | slowapi rate limit per client |
| `OCR_DEVICE` | auto | `cpu` or `cuda`; unset to auto-detect |
| `CRNN_WEIGHTS_PATH` | auto-discovery | Full CRNN recognition checkpoint |
| `CRNN_WEIGHTS_URL` | docTR official French checkpoint | Download URL when no local checkpoint exists |
| `LLM_BASE_URL` | `http://192.168.1.108:8080/v1` | OpenAI-compatible Qwen server |
| `LLM_MODEL` | `Qwen/Qwen3-8B` | Qwen model name |
| `LLM_API_KEY` | `EMPTY` | API key passed to the OpenAI client |
| `LLM_TIMEOUT_SECONDS` | `60` | Qwen request timeout |
| `LLM_TEMPERATURE` | `0.3` | Qwen sampling temperature |
| `LLM_MAX_RETRIES` | `1` | OpenAI client retry count |

## Docker

The image needs the repository root as the build context so it can copy
`Backend`, `CRNN_VGG16_BN`, and `LLM`:

```powershell
docker build -f Backend/Dockerfile -t animaocr-backend .
docker run --rm -p 8080:8080 animaocr-backend
```

The Dockerfile installs CPU-only PyTorch wheels. The official CRNN checkpoint is
downloaded on first use unless you provide one:

```powershell
docker run --rm -p 8080:8080 `
  -v "${PWD}\CRNN_VGG16_BN\checkpoints:/app/CRNN_VGG16_BN/checkpoints:ro" `
  animaocr-backend
```

## Limitations

- This is **text recognition**, not text detection. It is designed for a single
  text line/word crop. For full-page images, crop lines first with a detector.
- The French vocabulary has no space character. Raw CRNN output therefore
  usually has no spaces; Qwen post-processing may restore word spacing.
- The model's practical decode budget is 32 CTC timesteps per crop; wide crops
  are split into overlapping slices by the recognizer.
- The `llm` model requires the Qwen server to be running and reachable. If it is
  unavailable, the endpoint returns `503`.
- Uploaded images are processed in memory and are not saved by this backend.
