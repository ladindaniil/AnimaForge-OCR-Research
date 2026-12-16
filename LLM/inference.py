#!/usr/bin/env python3
# Single-image OCR + LLM post-processing.

import argparse
import json
import os
import sys

from CRNN_VGG16_BN.predictor import Recognizer, load_image
from .llm import LLMPostprocessError, correct_text

IMG_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="crnn_vgg16_bn OCR followed by Qwen post-processing"
    )
    parser.add_argument("image", help="path to a single image (line/word crop)")
    parser.add_argument("--weights", required=True,
                        help="path to a trained CRNN checkpoint (.pt, any filename: "
                             "best.pt, epoch_001.pt, or docTR's french crnn_vgg16_bn)")
    parser.add_argument("--device", default=None, help="cpu | cuda (auto-detected by default)")
    parser.add_argument("--no-split", action="store_true", help="disable wide-crop splitting (AR>8)")
    parser.add_argument("--confidence", action="store_true", help="also print the OCR confidence")
    parser.add_argument("--show-ocr", action="store_true", help="also print the raw CRNN text")
    parser.add_argument("--json", action="store_true", help="print output as JSON")
    args = parser.parse_args()

    if not os.path.isfile(args.image):
        sys.exit(f"error: not a file: {args.image}")
    if not args.image.lower().endswith(IMG_EXTS):
        sys.exit(f"error: unsupported image extension: {args.image}")

    recognizer = Recognizer(
        weights_path=args.weights,
        split_wide_crops=not args.no_split,
        device=args.device,
    )
    ocr_text, confidence = recognizer([load_image(args.image)])[0]

    try:
        corrected_text = correct_text(ocr_text)
    except LLMPostprocessError as exc:
        sys.exit(f"error: LLM post-processing failed: {exc}")

    if args.json:
        print(json.dumps({
            "image": args.image,
            "text": corrected_text,
            "ocr_text": ocr_text,
            "confidence": confidence,
        }))
    elif args.show_ocr:
        print(f"OCR: {ocr_text}")
        if args.confidence:
            print(f"LLM: {corrected_text}\t{confidence:.4f}")
        else:
            print(f"LLM: {corrected_text}")
    elif args.confidence:
        print(f"{corrected_text}\t{confidence:.4f}")
    else:
        print(corrected_text)


if __name__ == "__main__":
    main()
