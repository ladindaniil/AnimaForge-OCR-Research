import Cookies from "universal-cookie";

const cookies = new Cookies();

const CHAT_COOKIE_PREFIX = "anima_chats_";
const CHAT_COOKIE_COUNT = "anima_chats_chunks";
const CHUNK_SIZE = 1800;
const MAX_CHUNKS = 30;
const MAX_AGE_SECONDS = 30 * 24 * 60 * 60;

const COOKIE_OPTIONS = {
    path: "/",
    sameSite: "lax",
    secure: typeof window !== "undefined" && window.location.protocol === "https:",
};

const SET_COOKIE_OPTIONS = {
    ...COOKIE_OPTIONS,
    maxAge: MAX_AGE_SECONDS,
};

function encodeBase64Url(value) {
    const bytes = new TextEncoder().encode(value);
    let binary = "";

    for (let index = 0; index < bytes.length; index += 0x8000) {
        binary += String.fromCharCode(...bytes.subarray(index, index + 0x8000));
    }

    return btoa(binary)
        .replace(/\+/g, "-")
        .replace(/\//g, "_")
        .replace(/=+$/, "");
}

function decodeBase64Url(value) {
    const base64 = value.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64 + "=".repeat((4 - (base64.length % 4)) % 4);
    const binary = atob(padded);
    const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
    return new TextDecoder().decode(bytes);
}

function toStorableChats(chats) {
    if (!Array.isArray(chats)) return [];

    return chats.map((chat) => ({
        id: chat.id,
        title: chat.title,
        createdAt: chat.createdAt,
        updatedAt: chat.updatedAt,
        messages: Array.isArray(chat.messages)
            ? chat.messages.map((message) => {
                // Image previews can be megabytes each; cookies cannot hold them.
                const stored = {
                    id: message.id,
                    sender: message.sender,
                    content: message.content,
                    timestamp: message.timestamp,
                };

                if (typeof message.model === "string") stored.model = message.model;
                if (typeof message.confidence === "number") stored.confidence = message.confidence;
                if (message.isError) stored.isError = true;
                if (typeof message.imageName === "string") stored.imageName = message.imageName;
                return stored;
            })
            : [],
    }));
}

function fitChatsInCookieLimit(chats) {
    let stored = toStorableChats(chats);
    const maxEncodedLength = CHUNK_SIZE * MAX_CHUNKS;

    while (stored.length > 0 && encodeBase64Url(JSON.stringify(stored)).length > maxEncodedLength) {
        if (stored.length > 1) {
            // Chats are ordered newest first, so drop the oldest conversation.
            stored = stored.slice(0, -1);
            continue;
        }

        const [onlyChat] = stored;
        if (onlyChat.messages.length > 1) {
            stored = [{ ...onlyChat, messages: onlyChat.messages.slice(1) }];
        } else if (onlyChat.messages.length === 1) {
            stored = [{ ...onlyChat, messages: [] }];
        } else {
            stored = [];
        }
    }

    return stored;
}

function sanitizeLoadedChats(value) {
    if (!Array.isArray(value)) return [];

    return value
        .filter((chat) => chat && typeof chat === "object" && typeof chat.id === "string")
        .map((chat) => ({
            id: chat.id,
            title: typeof chat.title === "string" ? chat.title : "",
            createdAt: typeof chat.createdAt === "string" ? chat.createdAt : new Date().toISOString(),
            updatedAt: typeof chat.updatedAt === "string" ? chat.updatedAt : new Date().toISOString(),
            messages: Array.isArray(chat.messages)
                ? chat.messages.filter((message) =>
                    message &&
                    typeof message === "object" &&
                    typeof message.id === "string" &&
                    (message.sender === "user" || message.sender === "bot") &&
                    typeof message.content === "string"
                )
                : [],
        }))
        .sort((a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt));
}

function readChunkCount() {
    const count = Number(cookies.get(CHAT_COOKIE_COUNT, { doNotParse: true })) || 0;
    return Number.isInteger(count) && count >= 0 ? count : 0;
}

export function loadChats() {
    try {
        const chunkCount = readChunkCount();
        if (chunkCount < 1 || chunkCount > MAX_CHUNKS) return [];

        let encoded = "";
        for (let index = 0; index < chunkCount; index += 1) {
            const chunk = cookies.get(`${CHAT_COOKIE_PREFIX}${index}`, { doNotParse: true });
            if (typeof chunk !== "string") return [];
            encoded += chunk;
        }

        return sanitizeLoadedChats(JSON.parse(decodeBase64Url(encoded)));
    } catch {
        // Corrupted cookies must not prevent the app from opening.
        return [];
    }
}

export function saveChats(chats) {
    const stored = fitChatsInCookieLimit(chats);
    const encoded = encodeBase64Url(JSON.stringify(stored));
    const chunks = [];

    for (let index = 0; index < encoded.length; index += CHUNK_SIZE) {
        chunks.push(encoded.slice(index, index + CHUNK_SIZE));
    }

    const previousChunkCount = readChunkCount();

    chunks.forEach((chunk, index) => {
        cookies.set(`${CHAT_COOKIE_PREFIX}${index}`, chunk, SET_COOKIE_OPTIONS);
    });

    for (let index = chunks.length; index < previousChunkCount; index += 1) {
        cookies.remove(`${CHAT_COOKIE_PREFIX}${index}`, COOKIE_OPTIONS);
    }

    if (chunks.length === 0) {
        cookies.remove(CHAT_COOKIE_COUNT, COOKIE_OPTIONS);
    } else {
        cookies.set(CHAT_COOKIE_COUNT, String(chunks.length), SET_COOKIE_OPTIONS);
    }
}

export function getChatAgeDays(chat) {
    const timestamp = Date.parse(chat.updatedAt || chat.createdAt || "");
    if (!Number.isFinite(timestamp)) return 0;
    return Math.max(0, (Date.now() - timestamp) / 86_400_000);
}
