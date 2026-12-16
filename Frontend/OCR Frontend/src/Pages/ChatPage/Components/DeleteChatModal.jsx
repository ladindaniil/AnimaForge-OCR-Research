import { useEffect } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useTranslation } from "react-i18next";

export default function DeleteChatModal({ isOpen, chatTitle, onCancel, onConfirm }) {
    const { t } = useTranslation();

    useEffect(() => {
        if (!isOpen) return undefined;

        const handleKeyDown = (event) => {
            if (event.key === "Escape") {
                event.preventDefault();
                onCancel();
            }
        };

        document.addEventListener("keydown", handleKeyDown);
        return () => document.removeEventListener("keydown", handleKeyDown);
    }, [isOpen, onCancel]);

    return (
        <AnimatePresence>
            {isOpen && (
                <motion.div
                    key="delete-chat-modal"
                    role="dialog"
                    aria-modal="true"
                    aria-labelledby="delete-chat-modal-title"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.15 }}
                    onClick={onCancel}
                    className="fixed inset-0 z-50 flex items-center justify-center px-4 bg-black/70 sm:px-0"
                >
                    <motion.div
                        initial={{ opacity: 0, scale: 0.95 }}
                        animate={{ opacity: 1, scale: 1 }}
                        exit={{ opacity: 0, scale: 0.95 }}
                        transition={{ duration: 0.15 }}
                        onClick={(event) => event.stopPropagation()}
                        className="relative w-full max-w-md p-6 bg-white shadow-lg rounded-2xl sm:max-w-lg md:max-w-xl"
                    >
                        <h2
                            id="delete-chat-modal-title"
                            className="text-lg font-semibold text-gray-800 break-words sm:text-xl"
                        >
                            {t("SideBar.DeleteModalTitle")}
                        </h2>
                        <p className="mt-2 text-sm text-gray-600 break-words sm:text-base">
                            {t("SideBar.DeleteConfirm", { title: chatTitle })}
                        </p>

                        {/* Action Buttons */}
                        <div className="flex flex-col justify-end gap-3 mt-6 sm:flex-row">
                            <button
                                type="button"
                                autoFocus
                                onClick={onCancel}
                                className="w-full px-4 py-2 text-sm text-gray-600 transition border border-gray-300 rounded-lg sm:w-auto hover:bg-gray-100 hover:cursor-pointer sm:text-base"
                            >
                                {t("SideBar.Back")}
                            </button>
                            <button
                                type="button"
                                onClick={onConfirm}
                                className="w-full px-4 py-2 text-sm font-medium text-white transition bg-red-500 rounded-lg sm:w-auto hover:bg-red-600 hover:cursor-pointer sm:text-base"
                            >
                                {t("SideBar.DeleteAction")}
                            </button>
                        </div>
                    </motion.div>
                </motion.div>
            )}
        </AnimatePresence>
    );
}
