"""Request and response models for the OCR API."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class OCRRequest(BaseModel):
    """A single base64-encoded image and the model that should read it."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    image: str = Field(
        ...,
        min_length=1,
        description="Base64 image data. A data:image/...;base64,... URL is also accepted.",
    )
    model: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Registered OCR model name, e.g. 'crnn_vgg16_bn'.",
    )

    @field_validator("model")
    @classmethod
    def normalize_model_name(cls, value: str) -> str:
        return value.strip().lower()


class OCRResponse(BaseModel):
    text: str = Field(..., description="Recognized text.")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Model confidence for the text.")
    model: str = Field(..., description="Model that produced the result.")
