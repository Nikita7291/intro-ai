"""Модуль интеграции с языковой моделью (YandexGPT или Ollama)."""
import logging
import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from openai import OpenAI

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
logger = logging.getLogger(__name__)

PROMPT_PATH = BASE_DIR / "prompts" / "prompt_1.txt"
SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")

PROVIDER = os.getenv("LLM_PROVIDER", "yandex").strip().lower()
YANDEX_API_KEY = (
    os.getenv("YANDEX_API_KEY")
    or os.getenv("YA_API_KEY")
    or os.getenv("AI_API_KEY")
)
YANDEX_FOLDER_ID = os.getenv("YANDEX_FOLDER_ID") or os.getenv("YA_FOLDER_ID")
YANDEX_MODEL = os.getenv("YANDEX_MODEL", "yandexgpt-lite")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")


def _prepare_messages(message: str, history: list, user_name: str) -> list:
    """Формирование системного промпта, истории и нового сообщения."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history[-10:])
    messages.append(
        {"role": "user", "content": f"{message}\nИмя пользователя: {user_name}"}
    )
    return messages


def _yandex_chat(messages: list) -> str:
    """Запрос к YandexGPT через совместимый с OpenAI интерфейс."""
    if not YANDEX_API_KEY:
        raise RuntimeError("Не задан YANDEX_API_KEY (допускаются YA_API_KEY или AI_API_KEY).")
    if not YANDEX_FOLDER_ID:
        raise RuntimeError("Не задан YANDEX_FOLDER_ID (допускается YA_FOLDER_ID).")

    client = OpenAI(
        api_key=YANDEX_API_KEY,
        base_url="https://ai.api.cloud.yandex.net/v1",
        project=YANDEX_FOLDER_ID,
    )
    model_uri = f"gpt://{YANDEX_FOLDER_ID}/{YANDEX_MODEL}"
    response = client.chat.completions.create(
        model=model_uri,
        messages=messages,
        temperature=0.3,
        max_tokens=1000,
    )
    content = response.choices[0].message.content
    return content or "Модель вернула пустой ответ."


def _ollama_chat(messages: list) -> str:
    """Запрос к локальному серверу Ollama."""
    response = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["message"]["content"]


def chat_with_llm(user_message: str, history: list, user_name: str = "Пользователь") -> str:
    """Получить ответ модели и добавить пару сообщений в историю."""
    messages = _prepare_messages(user_message, history, user_name)
    try:
        if PROVIDER == "yandex":
            answer = _yandex_chat(messages)
        elif PROVIDER == "ollama":
            answer = _ollama_chat(messages)
        else:
            raise ValueError("LLM_PROVIDER должен быть yandex или ollama.")
    except Exception:
        logger.exception("Ошибка обращения к языковой модели")
        raise

    history.append({"role": "user", "content": user_message})
    history.append({"role": "assistant", "content": answer})
    # Храним только последние 10 пар сообщений.
    del history[:-20]
    return answer
