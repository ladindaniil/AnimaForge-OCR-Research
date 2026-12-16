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

The implementation follows the `Unique Wear/my-app/backend` FastAPI style
(lifespan, middleware, logging, rate limiting, CORS, centralized error handling)
but reuses the `CRNN_VGG16_BN` package instead of adding another OCR library.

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
change CORS origins, upload limits, rate limits, device selection, or the CRNN
weights path.

For a CPU-only installation (recommended for this backend):

```powershell
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
python -m pip install -r Backend/requirements.txt
```

### Model weights

The model is `CRNN_VGG16_BN` with an English vocabulary (100 characters, no
space). The repository currently contains only the docTR VGG backbone
pretraining weights. It does **not** contain a trained English CRNN recognition
checkpoint, and docTR does not publish an English-vocab checkpoint for this
architecture.

The backend resolves recognition weights in this order:

1. `CRNN_WEIGHTS_PATH` from the environment/`.env`, relative to the repository
   root (or an absolute path).
2. The most recent `CRNN_VGG16_BN/checkpoints/*/best.pt`.
3. No checkpoint: the pretrained backbone is used with a freshly initialized
   output head. This is useful for wiring/testing, but the returned text is not
   meaningful until the model is trained.

To train a checkpoint on the b-mod dataset and let the backend pick it up:

```powershell
python -m CRNN_VGG16_BN.train --data-dir b-mod_lines --device cuda --amp --epochs 10
# restart uvicorn afterwards; the newest CRNN_VGG16_BN/checkpoints/*/best.pt is used
```

You can also point at a specific checkpoint:

```powershell
$env:CRNN_WEIGHTS_PATH = "CRNN_VGG16_BN\checkpoints\2026-12-16_120000\best.pt"
python -m uvicorn Backend.main:app --reload --port 8000
```

## API

### Request

```json
{
  "image": "<raw base64 or data:image/png;base64,...>",
  "model": "crnn_vgg16_bn"
}
```

- `image` is required and can include a data-URL prefix.
- `model` is required; the only currently registered model is `crnn_vgg16_bn`
  (case-insensitive).
- Images are limited to 10 MB and 25 million pixels by default.
- Supported input formats: JPEG, PNG, WebP, BMP, TIFF, GIF.

Example (PowerShell):

```powershell
$bytes = [IO.File]::ReadAllBytes("C:\path\to\crop.png")
$payload = @{
    image = [Convert]::ToBase64String($bytes)
    model = "crnn_vgg16_bn"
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
  "model": "crnn_vgg16_bn"
}
```

`confidence` is the model's minimum winning-character probability (a heuristic,
not a calibrated word probability).

### Errors

| Status | Meaning |
|---|---|
| `400` | Invalid base64/image, unsupported image format, or unknown model |
| `413` | Image exceeds the byte or pixel limit |
| `422` | Missing/invalid request fields |
| `429` | Per-client rate limit exceeded |
| `503` | Model runtime unavailable or configured weights file missing |
| `500` | Unexpected server error |

The API docs are at `/docs`/`/redoc` in development and are disabled when
`ENVIRONMENT=production`.

## Frontend integration

The frontend is in [`Frontend/OCR Frontend`](../Frontend/OCR%20Frontend). It:

- selects an image file and converts it to base64 with `FileReader`,
- sends `{image, model}` to this endpoint,
- displays the returned text and confidence,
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

## Docker

The image needs the repository root as the build context so it can copy both
`Backend` and `CRNN_VGG16_BN`:

```powershell
docker build -f Backend/Dockerfile -t animaocr-backend .
docker run --rm -p 8080:8080 animaocr-backend
```

The Dockerfile installs CPU-only PyTorch wheels. Provide a trained checkpoint
with a bind mount or by building it into the image, for example:

```powershell
docker run --rm -p 8080:8080 `
  -v "${PWD}\CRNN_VGG16_BN\checkpoints:/app/CRNN_VGG16_BN/checkpoints:ro" `
  animaocr-backend
```

## Limitations

- This is **text recognition**, not text detection. It is designed for a single
  text line/word crop. For full-page images, crop lines first with a detector.
- The vocabulary is English with no space character. Multi-word line text is
  usually returned without spaces. Accented characters are not in the vocabulary.
- The model's practical decode budget is 32 CTC timesteps per crop; wide crops
  are split into overlapping slices by the recognizer.
- Without a trained recognition checkpoint, the output head is random and
  predictions are not meaningful. See [Model weights](#model-weights).
- Uploaded images are processed in memory and are not saved by this backend.
