"""AnimaOCR API.

The backend deliberately exposes a single application endpoint: POST /api/ocr.
It accepts a base64 image and a model name and returns the recognized text.
Chat history is stored in browser cookies by the frontend, not on the server.

Note: postponed annotations are intentionally not enabled in this module. slowapi
wraps the endpoint and FastAPI then cannot resolve Pydantic annotations that were
captured as string forward references.
"""

import asyncio
import logging
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

if __package__ in (None, ""):
    # Allow `python Backend/main.py` as well as `python -m Backend.main`.
    # Running a script puts only its own directory on sys.path, so add the repo
    # root to make the absolute Backend.* imports below resolvable.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from Backend.config import get_settings
from Backend.ocr import (
    ImageTooLargeError,
    InvalidImageError,
    ModelUnavailableError,
    OCRService,
    OCRServiceError,
    UnknownModelError,
)
from Backend.schemas import OCRRequest, OCRResponse

settings = get_settings()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting AnimaOCR API (%s)", settings.environment)
    yield
    logger.info("Shutting down AnimaOCR API")


limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="AnimaOCR API",
    description="OCR endpoint for the AnimaOCR web app.",
    version="1.0.0",
    docs_url=settings.docs_url,
    redoc_url=settings.redoc_url,
    lifespan=lifespan,
)
app.state.limiter = limiter
app.state.ocr_service = OCRService(settings)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=list(settings.allowed_hosts),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start_time
    client = request.client.host if request.client else "unknown"
    logger.info(
        '%s - "%s %s" %s - %.3fs',
        client,
        request.method,
        request.url.path,
        response.status_code,
        elapsed,
    )
    return response


def get_ocr_service(request: Request) -> OCRService:
    return request.app.state.ocr_service


@app.post("/api/ocr", response_model=OCRResponse, summary="Recognize text in an image")
@limiter.limit(settings.rate_limit)
async def recognize_text(
    request: Request,
    payload: OCRRequest,
    service: OCRService = Depends(get_ocr_service),
) -> OCRResponse:
    """Extract text from a base64-encoded image with the requested OCR model.

    Request body::

        {"image": "<base64 or data URL>", "model": "crnn_vgg16_bn"}

    The heavy inference work runs in a worker thread so it does not block the
    event loop.
    """
    try:
        text, confidence, model_name = await asyncio.to_thread(
            service.recognize,
            payload.image,
            payload.model,
        )
    except UnknownModelError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ImageTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except InvalidImageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OCRServiceError as exc:
        logger.error("OCR request failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("Unexpected OCR failure", exc_info=True)
        raise HTTPException(status_code=500, detail="OCR request failed.") from exc

    logger.info(
        "OCR model=%s chars=%d confidence=%.3f",
        model_name,
        len(text),
        confidence,
    )
    return OCRResponse(text=text, confidence=confidence, model=model_name)


@app.exception_handler(404)
async def not_found_handler(request: Request, _: HTTPException):
    logger.warning("Resource not found: %s", request.url.path)
    return JSONResponse(status_code=404, content={"detail": "Resource not found"})


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc: Exception):
    logger.error("Internal server error for %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


if __name__ == "__main__":
    if not settings.is_production:
        uvicorn.run(
            "Backend.main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info",
        )
