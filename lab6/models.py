import logging
import os
from pathlib import Path

import requests
from flask_sqlalchemy import SQLAlchemy

logger = logging.getLogger(__name__)
db = SQLAlchemy()


class ChatHistory(db.Model):
    """Database model representing one user message and the LLM reply."""

    id = db.Column(db.Integer, primary_key=True)
    user_message = db.Column(db.Text, nullable=False)
    llm_reply = db.Column(db.Text, nullable=False)
    timestamp = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )


class LLMService:
    """LLM gateway supporting both local Ollama and Yandex AI Studio."""

    def __init__(self):
        self.provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()

        self.ollama_url = os.getenv(
            "OLLAMA_URL", "http://127.0.0.1:11434"
        ).rstrip("/")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2")

        self.yandex_api_key = os.getenv("YANDEX_API_KEY", "").strip()
        self.yandex_folder_id = os.getenv("YANDEX_FOLDER_ID", "").strip()
        self.yandex_model = os.getenv("YANDEX_MODEL", "yandexgpt-5.1")

        prompt_path = Path(__file__).parent / "prompts" / "prompt_1.txt"
        self.system_prompt = prompt_path.read_text(encoding="utf-8")

        if self.provider == "yandex":
            self.display_name = f"YandexGPT · {self.yandex_model}"
        elif self.provider == "ollama":
            self.display_name = f"Ollama · {self.ollama_model}"
        else:
            self.display_name = f"Неизвестный провайдер · {self.provider}"

    def _build_messages(self, message, history):
        messages = [{"role": "system", "content": self.system_prompt}]

        for entry in history or []:
            messages.append({"role": "user", "content": entry.user_message})
            messages.append({"role": "assistant", "content": entry.llm_reply})

        messages.append({"role": "user", "content": message})
        return messages

    def _chat_ollama(self, messages):
        try:
            response = requests.post(
                f"{self.ollama_url}/api/chat",
                json={
                    "model": self.ollama_model,
                    "messages": messages,
                    "stream": False,
                },
                timeout=(5, 180),
            )
            response.raise_for_status()
            payload = response.json()
        except requests.exceptions.ConnectionError as error:
            raise RuntimeError(
                "Не удалось подключиться к Ollama. Запустите Ollama и проверьте адрес "
                f"{self.ollama_url}. В отдельном окне CMD выполните: ollama list"
            ) from error
        except requests.exceptions.Timeout as error:
            raise RuntimeError(
                "Ollama не успела ответить за отведённое время. Проверьте, загружена ли модель."
            ) from error
        except requests.exceptions.HTTPError as error:
            details = error.response.text[:500] if error.response is not None else str(error)
            raise RuntimeError(f"Ollama вернула ошибку: {details}") from error
        except ValueError as error:
            raise RuntimeError("Ollama вернула ответ в неизвестном формате.") from error

        reply = payload.get("message", {}).get("content", "").strip()
        if not reply:
            raise RuntimeError("Ollama вернула пустой ответ.")
        return reply

    def _chat_yandex(self, messages):
        if not self.yandex_api_key or not self.yandex_folder_id:
            raise RuntimeError(
                "Для YandexGPT заполните YANDEX_API_KEY и YANDEX_FOLDER_ID "
                "в локальном файле .env."
            )

        try:
            response = requests.post(
                "https://ai.api.cloud.yandex.net/v1/chat/completions",
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Api-Key {self.yandex_api_key}",
                    "OpenAI-Project": self.yandex_folder_id,
                },
                json={
                    "model": f"gpt://{self.yandex_folder_id}/{self.yandex_model}",
                    "messages": messages,
                    "temperature": 0.3,
                    "max_tokens": 2000,
                    "stream": False,
                },
                timeout=(10, 120),
            )
            response.raise_for_status()
            payload = response.json()
        except requests.exceptions.ConnectionError as error:
            raise RuntimeError(
                "Не удалось подключиться к Yandex AI Studio. Проверьте интернет-соединение."
            ) from error
        except requests.exceptions.Timeout as error:
            raise RuntimeError("Yandex AI Studio не ответила за отведённое время.") from error
        except requests.exceptions.HTTPError as error:
            details = error.response.text[:700] if error.response is not None else str(error)
            raise RuntimeError(f"Ошибка Yandex AI Studio: {details}") from error
        except ValueError as error:
            raise RuntimeError("Yandex AI Studio вернула ответ в неизвестном формате.") from error

        reply = (
            payload.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        if not reply:
            raise RuntimeError("YandexGPT вернула пустой ответ.")
        return reply

    def chat(self, message, history=None):
        messages = self._build_messages(message, history)

        if self.provider == "ollama":
            return self._chat_ollama(messages)
        if self.provider == "yandex":
            return self._chat_yandex(messages)

        raise RuntimeError(
            "Неизвестный LLM_PROVIDER. Укажите 'ollama' или 'yandex' в файле .env."
        )


llm_service = LLMService()


def chat_with_llm(user_message, history=None):
    """Application service called by the Flask controller."""
    return llm_service.chat(user_message, history)
