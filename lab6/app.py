import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()

from models import ChatHistory, db, chat_with_llm

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "local-development-key")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Store the SQLite database in the Flask instance directory.
instance_dir = Path(app.instance_path)
instance_dir.mkdir(parents=True, exist_ok=True)
database_path = (instance_dir / "chat_history.db").as_posix()
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{database_path}"

db.init_app(app)

with app.app_context():
    db.create_all()


@app.get("/")
def index():
    """Render the chat and load the saved conversation history."""
    chat_history = ChatHistory.query.order_by(
        ChatHistory.timestamp.asc(), ChatHistory.id.asc()
    ).all()
    return render_template(
        "index.html",
        chat_history=chat_history,
        model_name=os.getenv("OLLAMA_MODEL", "llama3.2"),
    )


@app.post("/chat")
def chat():
    """Receive a message, call the LLM, and save the exchange."""
    data = request.get_json(silent=True) or {}
    user_message = str(data.get("message", "")).strip()

    if not user_message:
        return jsonify({"error": "Введите сообщение."}), 400
    if len(user_message) > 4000:
        return jsonify({"error": "Сообщение слишком длинное (максимум 4000 символов)."}), 400

    # Use recent saved exchanges as context for the next answer.
    previous_messages = (
        ChatHistory.query.order_by(
            ChatHistory.timestamp.desc(), ChatHistory.id.desc()
        )
        .limit(10)
        .all()
    )

    try:
        llm_reply = chat_with_llm(user_message, list(reversed(previous_messages)))
    except RuntimeError as error:
        logger.warning("LLM is unavailable: %s", error)
        return jsonify({"error": str(error)}), 503
    except Exception:
        logger.exception("Unexpected error while generating an answer")
        return jsonify({"error": "Не удалось получить ответ от модели. Проверьте настройки и журнал сервера."}), 500

    entry = ChatHistory(user_message=user_message, llm_reply=llm_reply)
    db.session.add(entry)
    db.session.commit()
    db.session.refresh(entry)

    return jsonify({"reply": llm_reply, "timestamp": entry.timestamp.isoformat()})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=True)
