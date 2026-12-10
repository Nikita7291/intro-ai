const форма = document.getElementById("chatForm");
const полеВвода = document.getElementById("messageInput");
const кнопкаОтправки = document.getElementById("sendButton");
const сообщения = document.getElementById("messages");
const приветствие = document.getElementById("welcome");
const статусПодключения = document.getElementById("connectionStatus");
const индикаторТемпературы = document.getElementById("temperature");
const значениеТемпературы = document.getElementById("temperatureValue");
const максимумТокенов = document.getElementById("maxTokens");

let история = [];
let занятаОтправка = false;

function добавитьСообщение(роль, текст) {
    приветствие.style.display = "none";

    const контейнер = document.createElement("div");
    контейнер.className = `message ${роль}`;

    const аватар = document.createElement("div");
    аватар.className = "avatar";
    аватар.textContent = роль === "user" ? "ВЫ" : "ИИ";

    const облако = document.createElement("div");
    облако.className = "bubble";
    облако.textContent = текст;

    контейнер.append(аватар, облако);
    сообщения.appendChild(контейнер);
    контейнер.scrollIntoView({ behavior: "smooth", block: "end" });

    return облако;
}

async function отправитьСообщение(текст) {
    if (занятаОтправка || !текст.trim()) return;

    занятаОтправка = true;
    кнопкаОтправки.disabled = true;

    история.push({ role: "user", content: текст });
    добавитьСообщение("user", текст);

    const индикатор = добавитьСообщение("assistant", "Модель готовит ответ...");
    индикатор.classList.add("typing");

    try {
        const ответ = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                messages: история,
                settings: {
                    temperature: Number(индикаторТемпературы.value),
                    maxTokens: Number(максимумТокенов.value)
                }
            })
        });

        const данные = await ответ.json();

        if (!ответ.ok) {
            throw new Error(данные.error || "Не удалось получить ответ сервера.");
        }

        индикатор.classList.remove("typing");
        индикатор.textContent = данные.answer;
        история.push({ role: "assistant", content: данные.answer });
    } catch (ошибка) {
        индикатор.classList.remove("typing");
        индикатор.textContent = `Ошибка: ${ошибка.message}`;
        индикатор.style.color = "#c34c5a";
        история.pop();
    } finally {
        занятаОтправка = false;
        кнопкаОтправки.disabled = false;
        полеВвода.focus();
    }
}

форма.addEventListener("submit", async (событие) => {
    событие.preventDefault();
    const текст = полеВвода.value.trim();

    if (!текст) return;

    полеВвода.value = "";
    await отправитьСообщение(текст);
});

document.querySelectorAll(".suggestion").forEach((кнопка) => {
    кнопка.addEventListener("click", () => {
        полеВвода.value = кнопка.dataset.prompt;
        полеВвода.focus();
    });
});

document.getElementById("newChatButton").addEventListener("click", () => {
    история = [];
    сообщения.innerHTML = "";
    приветствие.style.display = "block";
    полеВвода.value = "";
});

индикаторТемпературы.addEventListener("input", () => {
    значениеТемпературы.textContent = индикаторТемпературы.value;
});

async function проверитьСервер() {
    try {
        const ответ = await fetch("/api/settings");
        if (!ответ.ok) throw new Error("Сервер недоступен");

        const настройки = await ответ.json();
        статусПодключения.textContent = "Сервер подключён";
        document.querySelector(".status-dot").classList.add("online");
        document.getElementById("modelName").textContent = настройки.model;
        индикаторТемпературы.value = настройки.temperature;
        значениеТемпературы.textContent = настройки.temperature;
        максимумТокенов.value = String(настройки.maxTokens);
    } catch (ошибка) {
        статусПодключения.textContent = "Нет соединения с сервером";
    }
}

проверитьСервер();