import { useEffect, useRef, useState } from "react";
import { FaPen, FaTrash } from "react-icons/fa";
import { useTranslation } from "react-i18next";

export default function SideBarChatRow({ chat, onClick, onRename, onDelete, isActive = false }) {
    const { t } = useTranslation();
    const [isEditing, setIsEditing] = useState(false);
    const [draftTitle, setDraftTitle] = useState(chat.title);
    const inputRef = useRef(null);
    const editingRef = useRef(false);

    useEffect(() => {
        if (!isEditing) return;
        inputRef.current?.focus();
        inputRef.current?.select();
    }, [isEditing]);

    const startEditing = (event) => {
        event.stopPropagation();
        setDraftTitle(chat.title);
        editingRef.current = true;
        setIsEditing(true);
    };

    const finishEditing = (save) => {
        if (!editingRef.current) return;
        editingRef.current = false;
        setIsEditing(false);

        if (!save) return;

        const nextTitle = draftTitle.replace(/\s+/g, " ").trim();
        if (nextTitle && nextTitle !== chat.title) {
            onRename(chat.id, nextTitle);
        }
    };

    const handleDelete = (event) => {
        event.stopPropagation();
        onDelete(chat);
    };

    const handleRowClick = () => {
        if (!isEditing) onClick();
    };

    return (
        <div
            data-chat-id={chat.id}
            className={`flex w-full mx-auto items-center gap-1 rounded-xl text-sm px-2 py-2 cursor-pointer duration-100 transition-all ${isActive ? "bg-gray-500 text-white" : "bg-gray-none text-black hover:bg-gray-500 hover:text-white"}`}
            onClick={handleRowClick}
        >
            {isEditing ? (
                <input
                    ref={inputRef}
                    value={draftTitle}
                    maxLength={60}
                    onChange={(event) => setDraftTitle(event.target.value)}
                    onClick={(event) => event.stopPropagation()}
                    onBlur={() => finishEditing(true)}
                    onKeyDown={(event) => {
                        if (event.key === "Enter") {
                            event.preventDefault();
                            finishEditing(true);
                        } else if (event.key === "Escape") {
                            event.preventDefault();
                            event.stopPropagation();
                            finishEditing(false);
                        }
                    }}
                    aria-label={t("SideBar.RenameChat")}
                    className="w-full min-w-0 rounded bg-gray-300 px-1 text-sm text-black outline-none"
                />
            ) : (
                <>
                    <span className="min-w-0 flex-1 truncate" title={chat.title}>
                        {chat.title}
                    </span>
                    <div className="flex shrink-0 items-center gap-1">
                        <button
                            type="button"
                            title={t("SideBar.RenameChat")}
                            aria-label={t("SideBar.RenameChat")}
                            onClick={startEditing}
                            className="flex items-center justify-center rounded p-0.5 text-current opacity-70 hover:opacity-100 hover:bg-gray-600/30 transition-all duration-100 cursor-pointer"
                        >
                            <FaPen size={10} />
                        </button>
                        <button
                            type="button"
                            title={t("SideBar.DeleteChat")}
                            aria-label={t("SideBar.DeleteChat")}
                            onClick={handleDelete}
                            className="flex items-center justify-center rounded p-0.5 text-current opacity-70 hover:opacity-100 hover:bg-gray-600/30 hover:text-red-200 transition-all duration-100 cursor-pointer"
                        >
                            <FaTrash size={10} />
                        </button>
                    </div>
                </>
            )}
        </div>
    );
}
