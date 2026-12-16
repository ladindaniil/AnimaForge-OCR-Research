export const OCR_MODELS = [
    { id: "crnn_vgg16_bn", label: "CRNN VGG16-BN" },
    { id: "llm", label: "CRNN + Qwen3-8B" },
];

export const MAX_IMAGE_BYTES = 10_000_000;

export const ACCEPTED_IMAGE_TYPES = [
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/bmp",
    "image/tiff",
    "image/gif",
];

export const IMAGE_ACCEPT = ACCEPTED_IMAGE_TYPES.join(",");
