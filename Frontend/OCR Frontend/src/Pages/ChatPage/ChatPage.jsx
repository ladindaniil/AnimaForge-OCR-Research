import { useState } from "react";
import SideBar from "./Components/SideBar";
import ChatContainer from "./Components/ChatContainer";
import { generateTestChat } from "./Components/GenerateTestChat";

export default function ChatPage() {
    const [title, setTitle] = useState();
    const [messages, setMessages] = useState([]); // TODO: Replace these 2 states with a single "chat" state

    const [chats, setChats] = useState(() =>
        Array.from({ length: 15 }, () => generateTestChat())
    );

    const [isSideBarOpen, setIsSideBarOpen] = useState(true);

    const handleLoadChat = (chat) => {
        setTitle(chat.title);
        setMessages(chat.messages);
    }

    const handleSend = (text) => {
        setTitle("Test Chat");
        setMessages((prev) => [
            ...prev,
            { id: crypto.randomUUID(), sender: "user", content: text },
            { id: crypto.randomUUID(), sender: "bot", content: "Response" },
        ]);
    };

    const handleNewChat = () => {
        setMessages([]);
    };

    return (
        <div className="w-screen min-h-screen bg-gray-300">
            <SideBar
                chats={chats}
                isOpen={isSideBarOpen}
                setIsOpen={setIsSideBarOpen}
                onNewChat={handleNewChat}
                onLoadChat={handleLoadChat}
            />
            <ChatContainer
                isSideBarOpen={isSideBarOpen}
                chatTitle={title}
                messages={messages}
                onSend={handleSend}
            />
        </div>
    );
}
