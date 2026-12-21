require("dotenv").config();

const express = require("express");
const path = require("path");

const app = express();
const PORT = Number(process.env.PORT) || 3000;

app.use(express.json({ limit: "1mb" }));
app.use(express.static(path.join(__dirname, "public")));

function получитьНастройки() {
    return {
        провайдер: (process.env.LLM_PROVIDER || "ollama").toLowerCase(),
        температура: Number(process.env.TEMPERATURE) || 0.7,
        максимумТокенов: Number(process.env.MAX_TOKENS) || 1000
    };
}

// Отправка запроса локальной модели Ollama
async function запросOllama(сообщения, настройки) {
    const адрес = process.env.OLLAMA_URL || "http://127.0.0.1:11434";
    const модель = process.env.OLLAMA_MODEL || "llama3.2";

    const ответ = await fetch(`${адрес}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            model: модель,
            messages: сообщения,
            stream: false,
            options: {
                temperature: настройки.температура,
                num_predict: настройки.максимумТокенов
            }
        })
    });

    if (!ответ.ok) {
        const текстОшибки = await ответ.text();
        throw new Error(`Ошибка Ollama: ${ответ.status}. ${текстОшибки}`);
    }

    const данные = await ответ.json();
    return данные.message?.content || "Модель не вернула ответ.";
}

// Отправка запроса в Yandex GPT
async function запросYandex(сообщения, настройки) {
    const ключ = process.env.YANDEX_API_KEY;
    const каталог = process.env.YANDEX_FOLDER_ID;
    const модель = process.env.YANDEX_MODEL || "yandexgpt-5.1";

    if (!ключ || !каталог) {
        throw new Error("Для Yandex GPT укажите YANDEX_API_KEY и YANDEX_FOLDER_ID в файле .env.");
    }

    const ответ = await fetch("https://ai.api.cloud.yandex.net/foundationModels/v1/completion", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "Authorization": `Api-Key ${ключ}`
        },
        body: JSON.stringify({
            modelUri: `gpt://${каталог}/${модель}`,
            completionOptions: {
                stream: false,
                temperature: настройки.температура,
                maxTokens: String(настройки.максимумТокенов)
            },
            messages: сообщения.map((сообщение) => ({
                role: сообщение.role,
                text: сообщение.content
            }))
        })
    });

    if (!ответ.ok) {
        const текстОшибки = await ответ.text();
        throw new Error(`Ошибка Yandex GPT: ${ответ.status}. ${текстОшибки}`);
    }

    const данные = await ответ.json();
    return данные.alternatives?.[0]?.message?.text
        || данные.result?.alternatives?.[0]?.message?.text
        || "Модель не вернула ответ.";
}

// Приём вопроса и возврат ответа языковой модели
app.post("/api/chat", async (req, res) => {
    try {
        const { messages, settings } = req.body;

        if (!Array.isArray(messages) || messages.length === 0) {
            return res.status(400).json({ error: "Передайте хотя бы одно сообщение." });
        }

        const допустимыеРоли = ["user", "assistant", "system"];
        const проверенныеСообщения = messages
            .filter((сообщение) =>
                сообщение &&
                допустимыеРоли.includes(сообщение.role) &&
                typeof сообщение.content === "string" &&
                сообщение.content.trim().length > 0
            )
            .slice(-20)
            .map((сообщение) => ({
                role: сообщение.role,
                content: сообщение.content.trim().slice(0, 10000)
            }));

        if (проверенныеСообщения.length === 0) {
            return res.status(400).json({ error: "Сообщения не содержат текста." });
        }

        const настройки = получитьНастройки();
        if (settings && typeof settings === "object") {
            if (Number.isFinite(Number(settings.temperature))) {
                настройки.температура = Math.min(1, Math.max(0, Number(settings.temperature)));
            }
            if (Number.isFinite(Number(settings.maxTokens))) {
                настройки.максимумТокенов = Math.min(4000, Math.max(100, Number(settings.maxTokens)));
            }
        }
        let текстОтвета;

        if (настройки.провайдер === "yandex") {
            текстОтвета = await запросYandex(проверенныеСообщения, настройки);
        } else if (настройки.провайдер === "ollama") {
            текстОтвета = await запросOllama(проверенныеСообщения, настройки);
        } else {
            return res.status(400).json({ error: "Неизвестный провайдер. Выберите ollama или yandex." });
        }

        res.json({ answer: текстОтвета });
    } catch (ошибка) {
        console.error("Ошибка обработки запроса:", ошибка.message);
        res.status(500).json({ error: ошибка.message || "Не удалось получить ответ модели." });
    }
});

// Получение текущих параметров приложения
app.get("/api/settings", (req, res) => {
    const настройки = получитьНастройки();
    res.json({
        provider: настройки.провайдер,
        temperature: настройки.температура,
        maxTokens: настройки.максимумТокенов,
        model: настройки.провайдер === "yandex"
            ? (process.env.YANDEX_MODEL || "yandexgpt-5.1")
            : (process.env.OLLAMA_MODEL || "llama3.2")
    });
});

app.listen(PORT, () => {
    console.log(`Сервер запущен: http://localhost:${PORT}`);
});