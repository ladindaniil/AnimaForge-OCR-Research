# LLM post-processing
Qwen3:8b-q8_0

Qwen sits between the CRNN OCR output and either stdout or the CER/WER metric.

```
image -> CRNN OCR text -> LLM correction -> inference output / CER-WER
```

The LLM server is OpenAI-compatible and defaults to
`http://192.168.1.108:8080/v1`

## Inference

```bash
python -m LLM.inference line.jpg \
    --weights CRNN_VGG16_BN/weights/vgg16_bn_r-d108c19c.pt
```

Prints the LLM-corrected line. Useful flags: `--json` (includes raw `ocr`),
`--show-ocr`, `--confidence`, `--no-split`, `--device cpu|cuda`.

## Benchmark

```bash
python -m LLM.benchmark \
    --images b-mod_lines/lines \
    --answers b-mod_lines/train.easy \
    --weights CRNN_VGG16_BN/weights/vgg16_bn_r-d108c19c.pt \
    --progress 10
```

The primary `CER` / `WER` / `exact_match_acc` are computed on corrected text.
`raw_*` metrics are the uncorrected CRNN baseline, and `*_improvement` is
`raw - corrected` for each metric. `--output` writes per-sample TSV columns
`image, cer, gt, pred(corrected), raw_pred`.

`--batch-size` controls CRNN forward batches; `--chunk-size` controls how many
images are loaded/scored at once and is therefore also the upper bound on
parallel Qwen requests.
`--progress N` prints running metrics every N images, independent of batch and
chunk sizes.

