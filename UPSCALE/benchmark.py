"""Compare raw, bicubic x2 and ESPCN x2 inputs to the same frozen CRNN."""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

SPLIT_SIZES = {"train": 2000, "test": 3000}
VARIANTS = ("original", "bicubic_x2", "espcn_x2")
HEIGHT_THRESHOLDS = (16, 24, 32)
AREA_PREFILTER_MIN_HEIGHT = 32


def load_split(root, split):
    from scipy.io import loadmat

    key = f"{split}data"
    annotations = loadmat(root / f"{key}.mat", variable_names=[key])
    if key not in annotations:
        raise ValueError(f"Missing {key} annotations in {root / f'{key}.mat'}")
    samples = [(str(row[0][0]), str(row[1][0])) for row in annotations[key].flat]
    if len(samples) != SPLIT_SIZES[split]:
        raise ValueError(f"Expected {SPLIT_SIZES[split]} annotated {split} crops, found {len(samples)}")
    return samples


def select_variant(row, method, threshold):
    if int(row["input_height"]) >= threshold:
        return "original"
    if method == "agreement":
        return "espcn_x2" if row["bicubic_x2"] == row["espcn_x2"] else "original"
    return method


def calibrate(path):
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"image", "label", "input_height", "source_height", *VARIANTS}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing calibration columns in {path}")
        rows = list(reader)
    if (
        len(rows) != SPLIT_SIZES["train"]
        or len({row["image"] for row in rows}) != SPLIT_SIZES["train"]
        or any(
            not row["image"].startswith("train/") or row["input_height"] != row["source_height"]
            for row in rows
        )
    ):
        raise ValueError("Calibration requires predictions from the full, unmodified IIIT5K train split")

    def correct_words(method, threshold):
        return sum(row[select_variant(row, method, threshold)].lower() == row["label"].lower() for row in rows)

    best = ("original", 0)
    baseline = best_score = correct_words(*best)
    for threshold in HEIGHT_THRESHOLDS:
        for method in ("agreement", "bicubic_x2", "espcn_x2"):
            score = correct_words(method, threshold)
            if score > best_score:
                best, best_score = (method, threshold), score
    return best, best_score - baseline


def halve_crop(image, cv2):
    height, width = image.shape[:2]
    size = (max(1, width // 2), max(1, height // 2))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


def benchmark(args):
    import cv2
    import numpy as np
    from rapidfuzz.distance import Levenshtein

    for path in (args.data / f"{args.split}data.mat", args.ocr, args.espcn):
        if not path.is_file():
            raise FileNotFoundError(path)

    samples = load_split(args.data, args.split)
    policy = calibrate(args.calibration) if args.calibration else None
    ocr_net = cv2.dnn.readNetFromONNX(np.frombuffer(args.ocr.read_bytes(), np.uint8))
    recognizer = cv2.dnn_TextRecognitionModel(ocr_net)
    recognizer.setDecodeType("CTC-greedy")
    recognizer.setVocabulary(list("0123456789abcdefghijklmnopqrstuvwxyz"))
    recognizer.setInputParams(scale=1 / 127.5, size=(100, 32), mean=(127.5,))

    upscaler = cv2.dnn_superres.DnnSuperResImpl_create()
    # Keep paths under the working directory relative for OpenCV on Windows.
    sr_path = args.espcn.resolve()
    if sr_path.is_relative_to(Path.cwd()):
        sr_path = sr_path.relative_to(Path.cwd())
    upscaler.readModel(os.fspath(sr_path))
    upscaler.setModel("espcn", 2)

    variants = list(VARIANTS)
    if args.area_prefilter:
        variants.append("area_prefilter")
    if policy:
        variants.append("selective")
    exact = dict.fromkeys(variants, 0)
    edits = dict.fromkeys(variants, 0)
    fixes = regressions = characters = applied = 0
    rows = []
    for name, label in samples:
        path = args.data / name
        image = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Could not decode image: {path}")
        height = image.shape[0]
        if height < args.min_height:
            continue
        if args.degrade_x2:
            image = halve_crop(image, cv2)
        row = {"image": name, "label": label, "source_height": height, "input_height": image.shape[0]}
        bicubic = cv2.resize(image, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        espcn = upscaler.upsample(image)
        predictions = {
            variant: recognizer.recognize(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))
            for variant, crop in zip(VARIANTS, (image, bicubic, espcn))
        }
        if args.area_prefilter:
            predictions["area_prefilter"] = predictions["original"]
            if height >= AREA_PREFILTER_MIN_HEIGHT:
                gray_prefilter = cv2.cvtColor(halve_crop(image, cv2), cv2.COLOR_BGR2GRAY)
                predictions["area_prefilter"] = recognizer.recognize(gray_prefilter)
        if policy:
            variant = select_variant({**row, **predictions}, *policy[0])
            predictions["selective"] = predictions[variant]
            row["selected_variant"] = variant
            applied += variant != "original"

        target = label.lower()
        characters += len(target)
        for variant, prediction in predictions.items():
            distance = Levenshtein.distance(target, prediction.lower())
            exact[variant] += distance == 0
            edits[variant] += distance
        original_correct = predictions["original"].lower() == target
        espcn_correct = predictions["espcn_x2"].lower() == target
        fixes += espcn_correct and not original_correct
        regressions += original_correct and not espcn_correct
        rows.append({**row, **predictions})
        if len(rows) % 100 == 0:
            print(f"{len(rows)} crops processed", file=sys.stderr, flush=True)
        if len(rows) == args.limit:
            break

    count = len(rows)
    if not count:
        raise ValueError("No crops matched the requested minimum height")
    print(f"Finished {count} crops", file=sys.stderr, flush=True)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "split": args.split,
        "degraded_x2": args.degrade_x2,
        "min_source_height": args.min_height,
        "samples": count,
        "metrics": {
            variant: {
                "correct_words": exact[variant],
                "word_accuracy_pct": round(100 * exact[variant] / count, 4),
                "cer_pct": round(100 * edits[variant] / characters, 4),
            }
            for variant in variants
        },
        "espcn_vs_original_pp": round(100 * (fixes - regressions) / count, 4),
        "espcn_vs_bicubic_pp": round(100 * (exact["espcn_x2"] - exact["bicubic_x2"]) / count, 4),
        "words_fixed_by_espcn": fixes,
        "words_broken_by_espcn": regressions,
        "predictions_csv": str(args.output),
    }
    if policy:
        (method, threshold), calibration_gain = policy
        summary["selective_policy"] = {
            "method": method,
            "input_height_below": threshold,
            "calibration_gain_words": calibration_gain,
            "applied": applied,
            "vs_original_pp": round(100 * (exact["selective"] - exact["original"]) / count, 4),
        }
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="IIIT5K directory with split folders and MAT annotations")
    parser.add_argument("--ocr", type=Path, required=True, help="OpenCV CRNN_VGG-BiLSTM-CTC ONNX model")
    parser.add_argument("--espcn", type=Path, required=True, help="ESPCN_x2.pb weights")
    parser.add_argument("--limit", type=int, help="evaluate only the first N crops for a smoke run")
    parser.add_argument("--split", choices=SPLIT_SIZES, default="test")
    parser.add_argument("--min-height", type=int, default=1, help="minimum source height before any resize")
    parser.add_argument("--degrade-x2", action="store_true", help="halve crop dimensions before evaluating OCR")
    parser.add_argument("--area-prefilter", action="store_true", help="compare direct OCR with halving native crops at least 32 px tall")
    parser.add_argument("--calibration", type=Path, help="CSV from a full train-split run on native crops")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.limit is not None and not 1 <= args.limit <= SPLIT_SIZES[args.split]:
        parser.error(f"--limit must be between 1 and {SPLIT_SIZES[args.split]}")
    if args.min_height < 1:
        parser.error("--min-height must be positive")
    if args.calibration and (args.split != "test" or args.degrade_x2):
        parser.error("--calibration evaluates the selected policy on native test crops")
    if args.area_prefilter and args.degrade_x2:
        parser.error("--area-prefilter compares native crops against the prefilter without synthetic degradation")
    if args.output is None:
        suffix = "_degraded" if args.degrade_x2 else "_selective" if args.calibration else ""
        if args.area_prefilter:
            suffix += "_area"
        stem = "predictions" if args.split == "test" else "predictions_train"
        args.output = Path("UPSCALE/results") / f"{stem}{suffix}.csv"
    try:
        benchmark(args)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
