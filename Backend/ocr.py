"""OCR model registry and image handling for the AnimaOCR backend.

The service composes CRNN recognition with optional Qwen post-processing. New
models can be added by registering another loader; the HTTP endpoint does not
change.
"""

from __future__ import annotations

import base64
import binascii
import io
import logging
import os
import re
import threading
import urllib.request
from pathlib import Path
from typing import Callable, Protocol

import numpy as np
from PIL import Image, UnidentifiedImageError

from .config import REPO_ROOT, Settings, get_settings

logger = logging.getLogger(__name__)

__all__ = [
    "ImageTooLargeError",
    "InvalidImageError",
    "ModelUnavailableError",
    "OCRService",
    "OCRServiceError",
    "UnknownModelError",
]

_SUPPORTED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP", "BMP", "TIFF", "GIF"}
_WHITESPACE_RE = re.compile(r"\s+")
_OFFICIAL_CRNN_WEIGHTS = REPO_ROOT / "CRNN_VGG16_BN" / "weights" / "crnn_vgg16_bn-french.pt"


def _format_size(num_bytes: int) -> str:
    if num_bytes >= 1_000_000:
        return f"{num_bytes / 1_000_000:.1f} MB"
    if num_bytes >= 1_000:
        return f"{num_bytes / 1_000:.1f} KB"
    return f"{num_bytes} bytes"


class OCRServiceError(Exception):
    """Base class for errors that should be reported to the API caller."""


class UnknownModelError(OCRServiceError):
    pass


class InvalidImageError(OCRServiceError):
    pass


class ImageTooLargeError(OCRServiceError):
    pass


class ModelUnavailableError(OCRServiceError):
    pass


class CropRecognizer(Protocol):
    def __call__(self, crops: list[np.ndarray]) -> list[tuple[str, float]]: ...


class _CRNNPipeline:
    """Serialize CRNN inference because the same recognizer is shared with LLM."""

    def __init__(self, recognizer: CropRecognizer) -> None:
        self._recognizer = recognizer
        self._lock = threading.Lock()

    def __call__(self, crops: list[np.ndarray]) -> list[tuple[str, float]]:
        with self._lock:
            return self._recognizer(crops)


class _LLMPipeline:
    """CRNN recognition followed by Qwen OCR post-processing."""

    def __init__(self, recognizer: CropRecognizer, correct_text: Callable[[str], str]) -> None:
        self._recognizer = recognizer
        self._correct_text = correct_text

    def __call__(self, crops: list[np.ndarray]) -> list[tuple[str, float]]:
        corrected: list[tuple[str, float]] = []
        for text, confidence in self._recognizer(crops):
            try:
                corrected_text = self._correct_text(text)
            except Exception as exc:
                logger.exception("LLM post-processing failed")
                raise ModelUnavailableError(
                    "The LLM post-processing service is unavailable. "
                    "Check LLM_BASE_URL and the Qwen server."
                ) from exc
            corrected.append((corrected_text, confidence))
        return corrected


class OCRService:
    """Lazily loads OCR models and runs inference for the requested model."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._loaders = {
            "crnn_vgg16_bn": self._load_crnn,
            "llm": self._load_llm,
        }
        self._models: dict[str, CropRecognizer] = {}
        self._load_lock = threading.RLock()

    @property
    def available_models(self) -> tuple[str, ...]:
        return tuple(sorted(self._loaders))

    def recognize(self, image: str, model_name: str) -> tuple[str, float, str]:
        """Decode one base64 image and return ``(text, confidence, normalized_model)``."""
        normalized_model = self._validate_model(model_name)
        crop = self._decode_image(image)
        model = self._get_model(normalized_model)

        results = model([crop])

        if not results:
            raise RuntimeError(f"Model {normalized_model!r} returned no prediction")
        text, confidence = results[0]
        return str(text), float(confidence), normalized_model

    # ------------------------------------------------------------------ #
    # Model registry
    # ------------------------------------------------------------------ #
    def _validate_model(self, model_name: str) -> str:
        normalized = (model_name or "").strip().lower()
        if normalized not in self._loaders:
            available = ", ".join(self.available_models)
            raise UnknownModelError(
                f"Unknown model {model_name!r}. Available models: {available}."
            )
        return normalized

    def _get_model(self, model_name: str) -> CropRecognizer:
        model = self._models.get(model_name)
        if model is not None:
            return model

        with self._load_lock:
            model = self._models.get(model_name)
            if model is not None:
                return model

            try:
                model = self._loaders[model_name]()
            except ModelUnavailableError:
                raise
            except Exception as exc:
                logger.exception("Failed to load model %s", model_name)
                raise ModelUnavailableError(
                    f"OCR model {model_name!r} is unavailable. Check the server logs."
                ) from exc

            self._models[model_name] = model
            return model

    def _load_crnn(self) -> CropRecognizer:
        try:
            from CRNN_VGG16_BN.predictor import Recognizer
        except Exception as exc:
            logger.exception("Could not import the CRNN runtime")
            raise ModelUnavailableError(
                "The CRNN runtime is unavailable. Install Backend/requirements.txt."
            ) from exc

        weights = self._resolve_crnn_weights()
        try:
            recognizer = Recognizer(
                weights_path=str(weights),
                device=self.settings.device,
            )
        except Exception as exc:
            logger.exception("Could not initialize the CRNN recognizer")
            raise ModelUnavailableError(
                "The CRNN recognizer could not be initialized. Check the server logs."
            ) from exc

        logger.info("Loaded CRNN recognizer (weights: %s)", weights)
        return _CRNNPipeline(recognizer)

    def _load_llm(self) -> CropRecognizer:
        try:
            from LLM.llm import correct_text
        except Exception as exc:
            logger.exception("Could not import the LLM runtime")
            raise ModelUnavailableError(
                "The LLM runtime is unavailable. Install Backend/requirements.txt."
            ) from exc

        ocr_pipeline = self._get_model("crnn_vgg16_bn")
        logger.info("Loaded LLM post-processing pipeline")
        return _LLMPipeline(ocr_pipeline, correct_text)

    def _resolve_crnn_weights(self) -> Path:
        configured = self.settings.crnn_weights_path
        if configured is not None:
            if not configured.is_file():
                logger.error("Configured CRNN_WEIGHTS_PATH does not exist: %s", configured)
                raise ModelUnavailableError(
                    "The configured CRNN weights file was not found. Check CRNN_WEIGHTS_PATH."
                )
            return configured

        checkpoints_dir = REPO_ROOT / "CRNN_VGG16_BN" / "checkpoints"
        candidates = [path for path in checkpoints_dir.glob("*/best.pt") if path.is_file()]
        if candidates:
            latest = max(candidates, key=lambda path: path.stat().st_mtime)
            logger.info("Using the most recent CRNN checkpoint: %s", latest)
            return latest

        if _OFFICIAL_CRNN_WEIGHTS.is_file():
            logger.info("Using the official CRNN checkpoint: %s", _OFFICIAL_CRNN_WEIGHTS)
            return _OFFICIAL_CRNN_WEIGHTS

        return self._download_official_crnn_weights()

    def _download_official_crnn_weights(self) -> Path:
        url = self.settings.crnn_weights_url
        if not url:
            raise ModelUnavailableError(
                "No CRNN weights were found. Set CRNN_WEIGHTS_PATH or CRNN_WEIGHTS_URL."
            )

        _OFFICIAL_CRNN_WEIGHTS.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = _OFFICIAL_CRNN_WEIGHTS.with_suffix(".download")
        logger.info("Downloading the official CRNN checkpoint to %s", _OFFICIAL_CRNN_WEIGHTS)
        try:
            urllib.request.urlretrieve(url, temporary_path)
            if temporary_path.stat().st_size == 0:
                raise RuntimeError("Downloaded checkpoint is empty")
            os.replace(temporary_path, _OFFICIAL_CRNN_WEIGHTS)
        except Exception as exc:
            if temporary_path.exists():
                temporary_path.unlink()
            logger.exception("Could not download the official CRNN checkpoint")
            raise ModelUnavailableError(
                "The CRNN weights could not be downloaded. "
                "Set CRNN_WEIGHTS_PATH or check CRNN_WEIGHTS_URL."
            ) from exc

        return _OFFICIAL_CRNN_WEIGHTS

    # ------------------------------------------------------------------ #
    # Image input
    # ------------------------------------------------------------------ #
    def _decode_image(self, value: str) -> np.ndarray:
        if not isinstance(value, str) or not value:
            raise InvalidImageError("The image field must be a non-empty base64 string.")

        encoded = value.strip()
        if encoded.lower().startswith("data:"):
            header, separator, payload = encoded.partition(",")
            if not separator or ";base64" not in header.lower():
                raise InvalidImageError(
                    "Data URLs must look like 'data:image/png;base64,<data>'."
                )
            encoded = payload

        encoded = _WHITESPACE_RE.sub("", encoded)
        if not encoded:
            raise InvalidImageError("The base64 image payload is empty.")

        max_encoded_length = 4 * ((self.settings.max_image_bytes + 2) // 3)
        if len(encoded) > max_encoded_length:
            raise ImageTooLargeError(
                f"Image exceeds the {_format_size(self.settings.max_image_bytes)} limit."
            )

        encoded += "=" * (-len(encoded) % 4)
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise InvalidImageError("The image is not valid base64 data.") from exc

        if len(raw) > self.settings.max_image_bytes:
            raise ImageTooLargeError(
                f"Image exceeds the {_format_size(self.settings.max_image_bytes)} limit."
            )
        if not raw:
            raise InvalidImageError("The decoded image is empty.")

        try:
            image = Image.open(io.BytesIO(raw))
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise InvalidImageError("The uploaded data is not a readable image.") from exc

        with image:
            image_format = (image.format or "").upper()
            if image_format not in _SUPPORTED_IMAGE_FORMATS:
                raise InvalidImageError(
                    "Unsupported image format. Use JPEG, PNG, WebP, BMP, TIFF or GIF."
                )

            width, height = image.size
            if width * height > self.settings.max_image_pixels:
                raise ImageTooLargeError(
                    f"Image dimensions exceed the {self.settings.max_image_pixels:,} pixel limit."
                )

            try:
                image.load()
                rgb = image.convert("RGB")
                try:
                    # Copy so the returned array does not depend on a PIL image buffer.
                    return np.asarray(rgb, dtype=np.uint8).copy()
                finally:
                    rgb.close()
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                raise InvalidImageError("The uploaded image could not be decoded.") from exc
