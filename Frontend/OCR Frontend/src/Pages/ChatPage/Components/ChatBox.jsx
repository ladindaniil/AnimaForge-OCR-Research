import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { FaPaperclip, FaArrowRight, FaChevronDown, FaSpinner, FaTimes } from "react-icons/fa";
import Dropdown from "../../../Components/Buttons/Dropdown";
import { useTranslation } from "react-i18next";
import {
    ACCEPTED_IMAGE_TYPES,
    IMAGE_ACCEPT,
    MAX_IMAGE_BYTES,
    OCR_MODELS,
} from "../../../Constants/OCR";
import { readImageFile } from "../../../Services/ocrApi";

const NO_IMAGE_TOOLTIP_DURATION_MS = 3000;

export default function ChatBox({ onSend, isSending = false }) {
    const { t } = useTranslation();
    const fileInputRef = useRef(null);

    const [selectedModel, setSelectedModel] = useState(OCR_MODELS[0] ?? null);
    const [input, setInput] = useState("");
    const [image, setImage] = useState(null);
    const [localError, setLocalError] = useState("");
    const [noImageError, setNoImageError] = useState(false);
    const [shakeKey, setShakeKey] = useState(0);
    const [isReading, setIsReading] = useState(false);
    const [isSubmitting, setIsSubmitting] = useState(false);

    const isBusy = isSending || isReading || isSubmitting;
    const canSend = Boolean(image && selectedModel) && !isBusy;

    useEffect(() => {
        if (!noImageError) return undefined;

        const timer = window.setTimeout(
            () => setNoImageError(false),
            NO_IMAGE_TOOLTIP_DURATION_MS,
        );
        return () => window.clearTimeout(timer);
    }, [noImageError, shakeKey]);

    const modelItems = OCR_MODELS.map((model) => ({
        content: <span className="text-sm text-gray-700">{model.label}</span>,
        onClick: () => setSelectedModel(model),
    }));

    const handleFileChange = async (event) => {
        const file = event.target.files?.[0];
        event.target.value = "";
        if (!file) return;

        setNoImageError(false);
        setLocalError("");

        if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) {
            setLocalError(t("ChatBox.UnsupportedImage"));
            return;
        }

        if (file.size > MAX_IMAGE_BYTES) {
            setLocalError(t("ChatBox.ImageTooLarge"));
            return;
        }

        setIsReading(true);
        try {
            const { dataUrl, base64 } = await readImageFile(file);
            setImage({ preview: dataUrl, base64, name: file.name });
        } catch {
            setLocalError(t("ChatBox.ImageReadError"));
        } finally {
            setIsReading(false);
        }
    };

    const handleRemoveImage = () => {
        setImage(null);
        setLocalError("");
    };

    const handleSendMessage = async () => {
        if (isBusy) return;

        if (!image) {
            setLocalError("");
            setNoImageError(true);
            setShakeKey((key) => key + 1);
            return;
        }
        if (!selectedModel) {
            setLocalError(t("ChatBox.NoModel"));
            return;
        }

        const payload = {
            imageBase64: image.base64,
            imagePreview: image.preview,
            fileName: image.name,
            model: selectedModel.id,
            caption: input.trim(),
        };

        setLocalError("");
        setNoImageError(false);
        setIsSubmitting(true);
        setInput("");
        setImage(null);

        try {
            await onSend(payload);
        } catch {
            setLocalError(t("ChatBox.SendError"));
        } finally {
            setIsSubmitting(false);
        }
    };

    const handleKeyDown = (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            handleSendMessage();
        }
    };

    return (
        <div className="w-full flex flex-col gap-2">
            {/* Chatbox Card */}
            <div className="relative w-full h-full bg-gray-400 rounded-2xl shadow-gray-500 shadow-sm p-2 flex flex-col gap-1">
                <input
                    ref={fileInputRef}
                    type="file"
                    accept={IMAGE_ACCEPT}
                    className="hidden"
                    onChange={handleFileChange}
                />

                {image && (
                    <div className="flex items-center gap-2 rounded-xl bg-gray-500/70 p-2">
                        <img
                            src={image.preview}
                            alt={image.name}
                            className="w-16 h-16 shrink-0 rounded-lg bg-gray-600 object-contain"
                        />
                        <span className="min-w-0 flex-1 truncate text-sm text-white">
                            {image.name}
                        </span>
                        <button
                            type="button"
                            title={t("ChatBox.RemoveImage")}
                            onClick={handleRemoveImage}
                            disabled={isBusy}
                            className="flex items-center justify-center w-7 h-7 shrink-0 rounded-full text-gray-700 hover:bg-gray-500 hover:text-gray-100 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-150 cursor-pointer"
                        >
                            <FaTimes size={12} />
                        </button>
                    </div>
                )}

                <textarea
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    onKeyDown={handleKeyDown}
                    maxLength={2000}
                    className="w-full flex-1 min-h-0 bg-transparent text-white placeholder-gray-200 resize-none outline-none px-2 py-1 text-md"
                    placeholder={t("ChatBox.Message")}
                />

                {/* Controls row */}
                <div className="flex flex-row items-center justify-between gap-2">
                    {/* Model Selection */}
                    <Dropdown
                        button={
                            <button
                                type="button"
                                title={t("ChatBox.Select Model")}
                                className="flex items-center gap-1 px-2 py-1 rounded-full text-gray-600 bg-gray-400 border-gray-600 border hover:bg-gray-500 hover:text-gray-200 transition-all duration-150 cursor-pointer text-sm"
                            >
                                <span>{selectedModel ? selectedModel.label : t("ChatBox.Select Model")}</span>
                                <FaChevronDown size={10} />
                            </button>
                        }
                        dropdownItems={modelItems}
                        settings={{ dropdownPosition: "left" }}
                    />

                    {/* Buttons */}
                    <div className="flex flex-row gap-1">
                        <div className="relative flex items-center">
                            <AnimatePresence>
                                {noImageError && (
                                    <motion.span
                                        key="attachment-no-image-tooltip"
                                        id="attachment-no-image-tooltip"
                                        role="tooltip"
                                        initial={{ opacity: 0 }}
                                        animate={{ opacity: 1 }}
                                        exit={{ opacity: 0 }}
                                        transition={{ duration: 0.2, ease: "easeOut" }}
                                        className="pointer-events-none absolute bottom-full right-0 z-50 mb-2 whitespace-nowrap rounded-md bg-gray-200 px-2.5 py-1.5 text-xs font-medium text-gray-800 shadow-lg"
                                    >
                                        {t("ChatBox.NoImage")}
                                        <span className="absolute right-3 top-full border-4 border-transparent border-t-gray-200" />
                                    </motion.span>
                                )}
                            </AnimatePresence>
                            <span key={shakeKey} className={`inline-flex ${noImageError ? "attachment-shake" : ""}`}>
                                <button
                                    type="button"
                                    title={noImageError ? undefined : t("ChatBox.AttachImage")}
                                    aria-label={t("ChatBox.AttachImage")}
                                    aria-describedby={noImageError ? "attachment-no-image-tooltip" : undefined}
                                    onClick={() => fileInputRef.current?.click()}
                                    disabled={isBusy}
                                    className="flex items-center justify-center w-7 h-7 rounded-full text-gray-600 hover:bg-gray-500 hover:text-gray-200 active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-150 cursor-pointer"
                                >
                                    <FaPaperclip size={16} />
                                </button>
                            </span>
                        </div>
                        <button
                            type="button"
                            title={t("ChatBox.Send")}
                            onClick={handleSendMessage}
                            disabled={isBusy}
                            className={`flex items-center justify-center w-7 h-7 rounded-full text-gray-600 hover:bg-gray-500 hover:text-gray-200 active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-150 cursor-pointer ${!canSend && !isBusy ? "opacity-50" : ""}`}
                        >
                            {isBusy ? <FaSpinner size={16} className="animate-spin" /> : <FaArrowRight size={16} />}
                        </button>
                    </div>
                </div>
            </div>

            {localError && (
                <span className="w-full flex justify-center text-xs text-red-700">
                    {localError}
                </span>
            )}

            <span className="w-full flex justify-center text-xs text-gray-600">
                {t("ChatBox.AIDisclaimer")}
            </span>
        </div>
    );
}
