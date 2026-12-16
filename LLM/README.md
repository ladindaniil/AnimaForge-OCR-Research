# LLM post-processing

Qwen-based OCR post-processing. Qwen sits between the CRNN OCR output and the
returned text or the CER/WER benchmark:

```text
image -> CRNN OCR text -> Qwen correction -> corrected text
```

The LLM server must expose an OpenAI-compatible Chat Completions API. The default
configuration points at `http://192.168.1.108:8080/v1` with model
`Qwen/Qwen3-8B`.

## Configuration

The backend reads `Backend/.env`. The standalone CLI scripts use the process
environment (or the same values exported in your shell).

| Variable | Default | Purpose |
|---|---|---|
| `LLM_BASE_URL` | `http://192.168.1.108:8080/v1` | OpenAI-compatible server base URL |
| `LLM_MODEL` | `Qwen/Qwen3-8B` | Model name sent to the server |
| `LLM_API_KEY` | `EMPTY` | API key passed to the OpenAI client |
| `LLM_TIMEOUT_SECONDS` | `60` | Request timeout |
| `LLM_TEMPERATURE` | `0.3` | Sampling temperature |
| `LLM_MAX_RETRIES` | `1` | OpenAI client retry count |

## Inference

```powershell
python -m LLM.inference line.jpg `
    --weights CRNN_VGG16_BN\weights\crnn_vgg16_bn-french.pt
```

Useful flags:

- `--json` includes the corrected `text`, raw `ocr_text`, and OCR `confidence`
- `--show-ocr` prints both the raw OCR text and the corrected text
- `--confidence` appends the OCR confidence
- `--no-split` disables wide-crop splitting
- `--device cpu|cuda` selects the device

The confidence returned by the app is the underlying CRNN confidence; Qwen does
not provide a calibrated confidence of its own.

## Benchmark

```powershell
python -m LLM.benchmark `
    --images b-mod_lines\lines `
    --answers b-mod_lines\train.easy `
    --weights CRNN_VGG16_BN\weights\crnn_vgg16_bn-french.pt `
    --progress 10
```

The primary `CER`, `WER`, and `exact_match_acc` values are computed on corrected
text. `raw_CER`, `raw_WER`, and `raw_exact_match_acc` are the uncorrected CRNN
baseline, while `*_improvement` is `raw - corrected` (positive means the LLM
helped).

`--chunk-size` controls how many images are loaded and sent to Qwen per batch.
`--progress N` prints running metrics every N chunks. `--output` writes a TSV with
`image`, per-sample corrected CER, ground truth, corrected prediction, and raw
prediction.

## Web app

The backend (`POST /api/ocr` with `"model": "llm"`) runs CRNN and then this
post-processing step. The frontend lists it as **CRNN + Qwen3-8B**. If the Qwen
server is unavailable, the endpoint returns a clear `503` error.
