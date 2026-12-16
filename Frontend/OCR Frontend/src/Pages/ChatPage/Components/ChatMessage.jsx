import { useTranslation } from "react-i18next";
import { OCR_MODELS } from "../../../Constants/OCR";

export default function ChatMessage({ message }) {
    const { t } = useTranslation();
    const BASE_CLASS = `w-full px-4 py-2 rounded-2xl bg-gray-400 text-wrap`;
    const USER_STYLING = `self-end text-white`;
    const BOT_STYLING = `self-start bg-transparent text-black`;
    const ERROR_STYLING = `self-start bg-transparent text-red-700`;

    const messageStyle = message.sender === "user"
        ? USER_STYLING
        : message.isError
            ? ERROR_STYLING
            : BOT_STYLING;
    const modelLabel = OCR_MODELS.find((model) => model.id === message.model)?.label;
    const hasConfidence = typeof message.confidence === "number";

    return (
        <div className={`${BASE_CLASS} ${messageStyle}`}>
            {message.image && (
                <img
                    src={message.image}
                    alt={message.imageName || ""}
                    className="mb-2 max-h-64 max-w-full rounded-xl object-contain"
                />
            )}
            <div className="whitespace-pre-wrap break-words">{message.content}</div>
            {message.sender === "bot" && !message.isError && (modelLabel || hasConfidence) && (
                <span className="mt-1 block text-xs opacity-60">
                    {modelLabel}
                    {modelLabel && hasConfidence ? " · " : ""}
                    {hasConfidence ? `${t("ChatPage.Confidence")}: ${Math.round(message.confidence * 100)}%` : ""}
                </span>
            )}
        </div>
    );
}
