FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# libgomp1 is needed by the PyTorch CPU wheels; ca-certificates for HTTPS downloads.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    libgomp1 \
    && update-ca-certificates \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY Backend/requirements.txt /app/Backend/requirements.txt

# Prefer the CPU-only PyTorch wheels; no GPU is required for this backend.
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
        torch torchvision && \
    pip install --no-cache-dir -r /app/Backend/requirements.txt

COPY Backend /app/Backend
COPY CRNN_VGG16_BN /app/CRNN_VGG16_BN
COPY LLM /app/LLM

RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

CMD ["uvicorn", "Backend.main:app", "--host", "0.0.0.0", "--port", "8080"]
