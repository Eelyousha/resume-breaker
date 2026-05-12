from __future__ import annotations

import asyncio
import logging
import os

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackContext

from core.models import GeneratedResume
from interfaces.base import BaseInterface

logger = logging.getLogger(__name__)


class TelegramInterface(BaseInterface):
    def __init__(self, token: str, **kwargs):
        super().__init__(**kwargs)
        self.token = token
        self._user_input_queue: asyncio.Queue[str] = asyncio.Queue()
        self._waiting_for_input = False
        self._current_update: Update | None = None

    async def ask_user(self, question: str) -> str:
        self._waiting_for_input = True
        if self._current_update:
            await self._current_update.message.reply_text(question)
        else:
            logger.warning("No current update to send question to")

        answer = await self._user_input_queue.get()
        self._waiting_for_input = False
        return answer

    async def handle_message(self, update: Update, context: CallbackContext):
        if self._waiting_for_input:
            await self._user_input_queue.put(update.message.text)
        else:
            self._current_update = update
            await update.message.reply_text("🔍 Анализирую вакансию...")

            try:
                ctx = await self.agent.process_vacancy(update.message.text)
                await self.agent.save_and_compile(ctx)

                await update.message.reply_text("✅ Резюме готово!")
                if ctx.resume and ctx.resume.pdf_path:
                    with open(ctx.resume.pdf_path, "rb") as f:
                        await update.message.reply_document(f)
                if ctx.resume and ctx.resume.filepath:
                    with open(ctx.resume.filepath, "rb") as f:
                        await update.message.reply_document(f)
            except Exception as e:
                logger.exception("Error processing vacancy")
                await update.message.reply_text(f"❌ Ошибка: {e}")

    async def handle_start(self, update: Update, context: CallbackContext):
        await update.message.reply_text(
            "👋 Привет! Я помогу составить резюме под вакансию.\n\n"
            "Просто отправь мне ссылку на вакансию или её текстовое описание."
        )

    async def handle_help(self, update: Update, context: CallbackContext):
        await update.message.reply_text(
            "📋 Как пользоваться:\n"
            "1. Отправь ссылку на вакансию (hh.ru, LinkedIn и т.д.)\n"
            "2. Или просто вставь текст вакансии\n"
            "3. Ответь на уточняющие вопросы\n"
            "4. Получи готовое резюме в .tex и .pdf\n\n"
            "Команды:\n"
            "/start — начать\n"
            "/help — справка"
        )

    async def run(self):
        app = Application.builder().token(self.token).build()
        app.add_handler(CommandHandler("start", self.handle_start))
        app.add_handler(CommandHandler("help", self.handle_help))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))

        logger.info("Telegram bot started")
        await app.run_polling()


def run_telegram():
    from core.config import app_config_from_env

    cfg = app_config_from_env()
    token = cfg.telegram_token or os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        print("TELEGRAM_BOT_TOKEN is not set")
        return

    interface = TelegramInterface(token=token, llm_config=cfg.llm, qdrant_config=cfg.qdrant)
    asyncio.run(interface.run())


if __name__ == "__main__":
    run_telegram()
