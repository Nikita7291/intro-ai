const chatForm = document.getElementById("chat-form");
const messageInput = document.getElementById("user-input");
const chatBox = document.getElementById("chat-box");
const sendButton = document.getElementById("send-button");

function addMessage(text, type) {
    const emptyState = document.getElementById("empty-state");
    if (emptyState) emptyState.remove();

    const article = document.createElement("article");
    article.className = `message ${type}-message`;

    const author = document.createElement("span");
    author.className = "message-author";
    author.textContent = type === "user" ? "Вы" : "Ассистент";

    const paragraph = document.createElement("p");
    paragraph.textContent = text;

    article.append(author, paragraph);
    chatBox.appendChild(article);
    chatBox.scrollTop = chatBox.scrollHeight;
    return article;
}

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = messageInput.value.trim();
    if (!message) return;

    addMessage(message, "user");
    messageInput.value = "";
    messageInput.disabled = true;
    sendButton.disabled = true;
    sendButton.querySelector("span").textContent = "Отвечает...";

    const pending = addMessage("Модель формирует ответ…", "assistant");

    try {
        const response = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message })
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "Не удалось получить ответ от сервера.");
        }

        pending.querySelector("p").textContent = data.reply;
    } catch (error) {
        pending.classList.add("error-message");
        pending.querySelector(".message-author").textContent = "Ошибка";
        pending.querySelector("p").textContent = error.message;
    } finally {
        messageInput.disabled = false;
        sendButton.disabled = false;
        sendButton.querySelector("span").textContent = "Отправить";
        messageInput.focus();
        chatBox.scrollTop = chatBox.scrollHeight;
    }
});
