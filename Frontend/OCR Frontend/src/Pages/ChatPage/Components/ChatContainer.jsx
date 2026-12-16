import { useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useTranslation } from "react-i18next";
import ChatBox from "./ChatBox";
import ChatMessage from "./ChatMessage";

export default function ChatContainer({
    isSideBarOpen,
    messages,
    onSend,
    chatTitle,
    isLoading = false,
    isBusy = false,
    composerKey = 0,
}) {
    const { t } = useTranslation();
    const messagesContainerRef = useRef(null);
    const hasMessages = messages.length > 0;

    useEffect(() => {
        const container = messagesContainerRef.current;
        if (container) {
            container.scrollTop = container.scrollHeight;
        }
    }, [messages, isLoading]);

    return (
        <div className="absolute inset-0 flex justify-center pointer-events-none">
            <motion.div
                initial={false}
                animate={{ x: isSideBarOpen ? "calc(8.75vw)" : "0vw" }}
                transition={{ duration: 0.3, ease: "easeInOut" }}
                className={`pointer-events-auto flex flex-col w-full max-w-3xl px-4 min-h-0 h-full pt-4 ${hasMessages ? "pb-14" : "pb-4"}`}
            >
                {/* Chat title */}
                <AnimatePresence initial={false}>
                    {hasMessages && (
                        <motion.header
                            key="chat-header"
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            exit={{ opacity: 0 }}
                            transition={{ duration: 0.3, ease: "easeOut" }}
                            className="shrink-0 mb-3 flex items-center justify-center"
                        >
                            <h1
                                className="max-w-full truncate text-sm font-semibold text-gray-600 tracking-wide"
                                title={chatTitle}
                            >
                                {chatTitle}
                            </h1>
                        </motion.header>
                    )}
                </AnimatePresence>

                {/* Message Column */}
                <div
                    ref={messagesContainerRef}
                    className="w-full justify-baseline flex flex-col gap-y-4 mb-2 flex-1 min-h-0 overflow-y-auto mt-16 scrollbar-none"
                >
                    <AnimatePresence initial={false}>
                        {messages.map((message) => (
                            <motion.div
                                key={message.id}
                                initial={{ opacity: 0 }}
                                animate={{ opacity: 1 }}
                                exit={{ opacity: 0 }}
                                transition={{ duration: 0.3, ease: "easeOut" }}
                                className={`${message.sender == "user" ? "self-end" : "self-start"}`}
                            >
                                <ChatMessage message={message} />
                            </motion.div>
                        ))}
                    </AnimatePresence>

                    <AnimatePresence initial={false}>
                        {isLoading && (
                            <motion.div
                                key="ocr-loading"
                                initial={{ opacity: 0 }}
                                animate={{ opacity: 1 }}
                                exit={{ opacity: 0 }}
                                transition={{ duration: 0.2, ease: "easeOut" }}
                                className="self-start"
                            >
                                <div className="w-full px-4 py-2 rounded-2xl bg-gray-400 text-gray-700 animate-pulse">
                                    {t("ChatPage.Recognizing")}
                                </div>
                            </motion.div>
                        )}
                    </AnimatePresence>
                </div>

                <div className="shrink-0 relative">
                    {/* Logo/Name */}
                    <AnimatePresence initial={false}>
                        {!hasMessages && (
                            <motion.div
                                key="logo-title"
                                style={{ y: "-35vh" }}
                                initial={{ opacity: 0 }}
                                animate={{ opacity: 1 }}
                                exit={{ opacity: 0 }}
                                transition={{ duration: 0.3, ease: "easeOut" }}
                                className="absolute bottom-full left-1/2 -translate-x-1/2 mb-4 flex flex-row pointer-events-none"
                            >
                                <img src="/Logo_512x512.png" className="w-16 aspect-square self-center" />
                                <h1 className="self-center text-gray-700 font-bold text-lg">Anima OCR</h1>
                            </motion.div>
                        )}
                    </AnimatePresence>

                    {/* Chatbox */}
                    <motion.div
                        initial={false}
                        animate={{ y: hasMessages ? 0 : "-35vh" }}
                        transition={{ duration: 0.3, ease: "easeInOut" }}
                        className="w-full"
                    >
                        <ChatBox key={composerKey} onSend={onSend} isSending={isBusy} />
                    </motion.div>
                </div>
            </motion.div>
        </div>
    );
}
