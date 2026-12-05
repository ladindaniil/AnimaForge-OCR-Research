const TITLE_WORDS = ["Quick", "Random", "Test", "Debug", "Sample", "Demo", "Mock", "Alpha", "Beta", "Gamma", "Happy", "Silent", "Bright", "Clever", "Swift", "Cosmic", "Neon", "Retro", "Prime", "Echo", "Nova", "Pixel", "Cyber", "Turbo"];
const MESSAGE_WORDS = ["hello", "world", "test", "message", "response", "question", "answer", "code", "data", "system", "user", "bot", "chat", "random", "sample", "please", "thanks", "okay", "sure", "maybe", "yes", "no", "great", "works", "fails", "loading", "ready", "done", "wait", "now", "later"];

const pick = (a) => a[Math.floor(Math.random() * a.length)];
const randWords = (n, a) => Array.from({ length: n }, () => pick(a)).join(" ");
const cap = (s) => s[0].toUpperCase() + s.slice(1);

function getRandomEven(max) {
    if (max < 2) return null;
    const maxHalf = Math.floor(max / 2);
    return (Math.floor(Math.random() * maxHalf) * 2) + 2;
}

function getRandomInt(max) {
    if (max <= 1) return null;
    return Math.floor(Math.random() * (max - 1)) + 1;
}

export const generateTestChat = ({ titleWordCount = getRandomInt(5), messageWordCount = getRandomInt(5), messagePairs = getRandomEven(4) } = {}) => ({
    age: getRandomInt(10),
    title: cap(randWords(titleWordCount, TITLE_WORDS)),
    messages: Array.from({ length: messagePairs }).flatMap(() => [
        { id: crypto.randomUUID(), sender: "user", content: cap(randWords(messageWordCount, MESSAGE_WORDS)) },
        { id: crypto.randomUUID(), sender: "bot", content: cap(randWords(messageWordCount, MESSAGE_WORDS)) },
    ]),
});
