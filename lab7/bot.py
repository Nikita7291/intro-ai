"""Telegram-бот с ответами языковой модели."""
import asyncio
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from model import chat_with_llm

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise RuntimeError(
        "Не задан TELEGRAM_BOT_TOKEN. Создайте lab7/.env по примеру lab7/.env.example."
    )

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Приветствие и краткая инструкция."""
    context.chat_data["history"] = []
    user = update.effective_user
    name = user.first_name if user else "друг"
    await update.message.reply_text(
        f"Привет, {name}! Я Telegram-бот с искусственным интеллектом.\n"
        "Напиши мне сообщение, и я постараюсь помочь.\n"
        "Команда /reset очищает историю диалога."
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Очистка истории текущего чата."""
    context.chat_data["history"] = []
    await update.message.reply_text("История диалога очищена. Можем начать заново!")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Передача сообщения модели и отправка ответа в Telegram."""
    if not update.message or not update.message.text:
        return

    user_text = update.message.text.strip()
    history = context.chat_data.setdefault("history", [])
    user = update.effective_user
    user_name = user.first_name if user else "Пользователь"

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action=ChatAction.TYPING
    )
    try:
        # Вызов синхронного API выполняется в отдельном потоке,
        # чтобы не блокировать асинхронную обработку Telegram.
        answer = await asyncio.to_thread(
            chat_with_llm, user_text, history, user_name
        )
        # Ограничение длины одного сообщения Telegram.
        for start_index in range(0, len(answer), 4000):
            await update.message.reply_text(answer[start_index:start_index + 4000])
    except Exception:
        logger.exception("Не удалось обработать сообщение")
        await update.message.reply_text(
            "Не получилось получить ответ от ИИ. Проверь настройки модели и попробуй ещё раз."
        )


def main() -> None:
    """Создание приложения и регистрация обработчиков."""
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("reset", reset))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )
    logger.info("Telegram-бот запущен")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
