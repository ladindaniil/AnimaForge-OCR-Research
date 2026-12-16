import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import SideBar from "./Components/SideBar";
import ChatContainer from "./Components/ChatContainer";
import { recognizeImage } from "../../Services/ocrApi";
import { loadChats, saveChats } from "../../Utils/chatCookies";

function makeTitle(value, fallback) {
    const firstLine = String(value ?? "")
        .trim()
        .split(/\r?\n/)[0]
        .replace(/\s+/g, " ")
        .trim();

    if (!firstLine) return fallback;
    return firstLine.length > 42 ? `${firstLine.slice(0, 41)}…` : firstLine;
}

function withoutExtension(fileName) {
    return String(fileName ?? "").replace(/\.[^.]+$/, "");
}

export default function ChatPage() {
    const { t } = useTranslation();

    const [chats, setChats] = useState(() => loadChats());
    const [activeChatId, setActiveChatId] = useState(() => chats[0]?.id ?? null);
    const [pendingChatId, setPendingChatId] = useState(null);
    const [composerKey, setComposerKey] = useState(0);
    const [isSideBarOpen, setIsSideBarOpen] = useState(true);

    useEffect(() => {
        saveChats(chats);
    }, [chats]);

    const activeChat = chats.find((chat) => chat.id === activeChatId) ?? null;
    const messages = activeChat?.messages ?? [];
    const isLoadingActiveChat = pendingChatId !== null && pendingChatId === activeChatId;

    const appendMessage = (
        chatId,
        message,
        { fallbackTitle, title, titleIfUnchanged = null, createIfMissing = false } = {},
    ) => {
        setChats((previousChats) => {
            const existing = previousChats.find((chat) => chat.id === chatId);

            if (!existing) {
                if (!createIfMissing) return previousChats;

                const newChat = {
                    id: chatId,
                    title: title ?? fallbackTitle ?? t("ChatPage.DefaultTitle"),
                    createdAt: message.timestamp,
                    updatedAt: message.timestamp,
                    messages: [message],
                };
                return [newChat, ...previousChats];
            }

            const shouldReplaceTitle =
                title !== undefined && (titleIfUnchanged === null || existing.title === titleIfUnchanged);
            const updated = {
                ...existing,
                title: shouldReplaceTitle ? title : existing.title,
                updatedAt: message.timestamp,
                messages: [...existing.messages, message],
            };
            return [updated, ...previousChats.filter((chat) => chat.id !== chatId)];
        });
    };

    const handleLoadChat = (chat) => {
        setActiveChatId(chat.id);
        setComposerKey((key) => key + 1);
    };

    const handleSend = async ({ imageBase64, imagePreview, fileName, model, caption }) => {
        const timestamp = new Date().toISOString();
        const chatId = activeChatId ?? crypto.randomUUID();
        const isNewChat = activeChatId === null;
        const displayName = caption || fileName || t("ChatPage.UploadedImage");
        const fallbackTitle = makeTitle(
            caption || withoutExtension(fileName) || t("ChatPage.DefaultTitle"),
            t("ChatPage.DefaultTitle"),
        );

        appendMessage(
            chatId,
            {
                id: crypto.randomUUID(),
                sender: "user",
                content: displayName,
                image: imagePreview,
                imageName: fileName,
                timestamp,
            },
            { fallbackTitle, createIfMissing: true },
        );

        if (isNewChat) {
            setActiveChatId(chatId);
        }
        setPendingChatId(chatId);

        try {
            const result = await recognizeImage({ imageBase64, model });
            const text = (result.text ?? "").trim();
            const botMessage = {
                id: crypto.randomUUID(),
                sender: "bot",
                content: text || t("ChatPage.NoText"),
                model: result.model,
                timestamp: new Date().toISOString(),
            };

            if (typeof result.confidence === "number") {
                botMessage.confidence = Math.min(1, Math.max(0, result.confidence));
            }

            appendMessage(chatId, botMessage, {
                title: isNewChat && !caption && text ? makeTitle(text, fallbackTitle) : undefined,
                titleIfUnchanged: fallbackTitle,
                createIfMissing: false,
            });
        } catch (error) {
            const detail = error instanceof Error ? error.message : "";
            appendMessage(
                chatId,
                {
                    id: crypto.randomUUID(),
                    sender: "bot",
                    content: `${t("ChatPage.RequestFailed")}${detail ? ` ${detail}` : ""}`,
                    isError: true,
                    timestamp: new Date().toISOString(),
                },
                { createIfMissing: false },
            );
        } finally {
            setPendingChatId(null);
        }
    };

    const handleNewChat = () => {
        setActiveChatId(null);
        setComposerKey((key) => key + 1);
    };

    const handleRenameChat = (chatId, nextTitle) => {
        const title = String(nextTitle ?? "").replace(/\s+/g, " ").trim().slice(0, 60);
        if (!title) return;

        setChats((previousChats) => previousChats.map((chat) => (
            chat.id === chatId ? { ...chat, title } : chat
        )));
    };

    const handleDeleteChat = (chatId) => {
        const remainingChats = chats.filter((chat) => chat.id !== chatId);
        if (remainingChats.length === chats.length) return;

        setChats(remainingChats);
        if (activeChatId === chatId) {
            setActiveChatId(remainingChats[0]?.id ?? null);
            setComposerKey((key) => key + 1);
        }
    };

    return (
        <div className="w-screen min-h-screen bg-gray-300">
            <SideBar
                chats={chats}
                activeChatId={activeChatId}
                isOpen={isSideBarOpen}
                setIsOpen={setIsSideBarOpen}
                onNewChat={handleNewChat}
                onLoadChat={handleLoadChat}
                onRenameChat={handleRenameChat}
                onDeleteChat={handleDeleteChat}
            />
            <ChatContainer
                isSideBarOpen={isSideBarOpen}
                chatTitle={activeChat?.title}
                messages={messages}
                onSend={handleSend}
                isLoading={isLoadingActiveChat}
                isBusy={pendingChatId !== null}
                composerKey={composerKey}
            />
        </div>
    );
}
