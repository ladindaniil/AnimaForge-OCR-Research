const configuredApiUrl = import.meta.env.VITE_API_URL;

export const OCR_API_URL = (
    configuredApiUrl === undefined ? "http://localhost:8000" : configuredApiUrl
).replace(/\/+$/, "");

export async function recognizeImage({ imageBase64, model }) {
    let response;

    try {
        response = await fetch(`${OCR_API_URL}/api/ocr`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ image: imageBase64, model }),
        });
    } catch {
        throw new Error("Could not reach the OCR server.");
    }

    let payload = null;
    try {
        payload = await response.json();
    } catch {
        // The error below reports the HTTP status when the body is not JSON.
    }

    if (!response.ok) {
        const detail = typeof payload?.detail === "string" ? payload.detail : "";
        throw new Error(detail || `OCR request failed (${response.status}).`);
    }

    if (!payload || typeof payload.text !== "string") {
        throw new Error("The OCR server returned an invalid response.");
    }

    return {
        text: payload.text,
        confidence: typeof payload.confidence === "number" ? payload.confidence : null,
        model: typeof payload.model === "string" ? payload.model : model,
    };
}

export function readImageFile(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();

        reader.onload = () => {
            const result = reader.result;
            if (typeof result !== "string") {
                reject(new Error("Could not read the image."));
                return;
            }

            const separatorIndex = result.indexOf(",");
            if (separatorIndex === -1) {
                reject(new Error("The image could not be converted to base64."));
                return;
            }

            resolve({
                dataUrl: result,
                base64: result.slice(separatorIndex + 1),
            });
        };

        reader.onerror = () => {
            reject(reader.error || new Error("Could not read the image."));
        };

        reader.readAsDataURL(file);
    });
}
