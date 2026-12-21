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
    """Small client for a locally running Ollama language model."""

    def __init__(self):
        self.base_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
        self.model = os.getenv("OLLAMA_MODEL", "llama3.2")

        prompt_path = Path(__file__).parent / "prompts" / "prompt_1.txt"
        self.system_prompt = prompt_path.read_text(encoding="utf-8")

    def chat(self, message, history=None):
        messages = [{"role": "system", "content": self.system_prompt}]

        for entry in history or []:
            messages.append({"role": "user", "content": entry.user_message})
            messages.append({"role": "assistant", "content": entry.llm_reply})

        messages.append({"role": "user", "content": message})

        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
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
                f"{self.base_url}. В отдельном окне CMD выполните: ollama list"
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
            raise RuntimeError("Модель вернула пустой ответ.")
        return reply


llm_service = LLMService()


def chat_with_llm(user_message, history=None):
    """Application service called by the Flask controller."""
    return llm_service.chat(user_message, history)
