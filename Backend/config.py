"""Runtime configuration for the AnimaOCR backend."""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent

DEFAULT_CRNN_WEIGHTS_URL = (
    "https://doctr-static.mindee.com/models?id=v0.12.0/"
    "crnn_vgg16_bn-0417f351.pt&src=0"
)

# Keep local configuration in Backend/.env. Real environment variables always win.
load_dotenv(BACKEND_DIR / ".env")


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    """Read a ';' or ',' separated list from the environment.

    Falls back to ``default`` when the variable is unset, empty or only separators,
    so a malformed value cannot silently broaden the allow-list.
    """
    raw = os.getenv(name)
    if not raw:
        return default

    values = tuple(item.strip() for item in re.split(r"[;,]", raw) if item.strip())
    return values or default


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default

    try:
        value = int(raw)
    except ValueError:
        logger.warning("Invalid %s=%r; using %s", name, raw, default)
        return default

    if value < minimum:
        logger.warning("%s must be >= %s; using %s", name, minimum, default)
        return default
    return value


def _env_path(name: str) -> Path | None:
    """Read a path from the environment, resolving relative paths from the repo root."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    return path if path.is_absolute() else (REPO_ROOT / path)


@dataclass(frozen=True)
class Settings:
    environment: str
    allowed_origins: tuple[str, ...]
    allowed_hosts: tuple[str, ...]
    max_image_bytes: int
    max_image_pixels: int
    rate_limit: str
    device: str | None
    crnn_weights_path: Path | None
    crnn_weights_url: str

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def docs_url(self) -> str | None:
        return None if self.is_production else "/docs"

    @property
    def redoc_url(self) -> str | None:
        return None if self.is_production else "/redoc"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        environment=os.getenv("ENVIRONMENT", "development").strip().lower() or "development",
        allowed_origins=_env_list(
            "ALLOWED_ORIGINS",
            (
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:4173",
                "http://127.0.0.1:4173",
            ),
        ),
        allowed_hosts=_env_list(
            "ALLOWED_HOSTS",
            ("localhost", "127.0.0.1", "testserver"),
        ),
        max_image_bytes=_env_int("MAX_IMAGE_BYTES", 10_000_000),
        max_image_pixels=_env_int("MAX_IMAGE_PIXELS", 25_000_000),
        rate_limit=os.getenv("OCR_RATE_LIMIT", "60/minute").strip() or "60/minute",
        device=os.getenv("OCR_DEVICE", "").strip() or None,
        crnn_weights_path=_env_path("CRNN_WEIGHTS_PATH"),
        crnn_weights_url=os.getenv("CRNN_WEIGHTS_URL", "").strip() or DEFAULT_CRNN_WEIGHTS_URL,
    )


__all__ = [
    "BACKEND_DIR",
    "DEFAULT_CRNN_WEIGHTS_URL",
    "REPO_ROOT",
    "Settings",
    "get_settings",
]
