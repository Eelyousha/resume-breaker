from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Container, Vertical
from textual.screen import Screen
from textual.widgets import Button, Header, Footer, Input, Label, RichLog, Static

from core.models import GeneratedResume
from interfaces.base import BaseInterface

logger = logging.getLogger(__name__)


class AskQuestionScreen(Screen):
    def __init__(self, question: str):
        super().__init__()
        self.question = question
        self.answer: str | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static(self.question, id="question"),
            Input(placeholder="Ваш ответ...", id="answer-input"),
            Button("Отправить", variant="primary", id="submit-btn"),
        )
        yield Footer()

    @on(Button.Pressed, "#submit-btn")
    @on(Input.Submitted, "#answer-input")
    def submit_answer(self):
        input_widget = self.query_one("#answer-input", Input)
        self.answer = input_widget.value
        self.dismiss(self.answer)


class ResumeTUI(App, BaseInterface):
    def __init__(self, **kwargs):
        super().__init__()
        BaseInterface.__init__(self, **kwargs)
        self._answer_future: asyncio.Future[str] | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static("📝 Resume Helper", id="title"),
            Static("Введите ссылку на вакансию или текст описания:", id="prompt"),
            Input(placeholder="Ссылка или текст вакансии...", id="vacancy-input"),
            Button("Обработать", variant="primary", id="process-btn"),
            RichLog(id="log", highlight=True, markup=True),
            id="main-container",
        )
        yield Footer()

    async def ask_user(self, question: str) -> str:
        self._answer_future = asyncio.get_event_loop().create_future()
        log = self.query_one("#log", RichLog)
        log.write(f"[bold yellow]❓ {question}[/]")

        answer = await self._answer_future
        return answer

    async def handle_user_input(self, answer: str):
        if self._answer_future and not self._answer_future.done():
            self._answer_future.set_result(answer)
            self._answer_future = None

    @on(Button.Pressed, "#process-btn")
    async def process_vacancy(self):
        input_widget = self.query_one("#vacancy-input", Input)
        url_or_text = input_widget.value
        if not url_or_text.strip():
            return

        log = self.query_one("#log", RichLog)
        log.clear()
        log.write("[bold green]🔍 Анализирую вакансию...[/]")

        try:
            ctx = await self.agent.process_vacancy(url_or_text)
            log.write("[bold green]✅ Резюме сгенерировано![/]")

            saved_path = await self.agent.save_and_compile(ctx)
            log.write(f"[bold]📄 Сохранено: {saved_path}[/]")

            if ctx.resume and ctx.resume.compiled:
                log.write("[bold green]🎉 PDF скомпилирован успешно![/]")
            elif ctx.resume:
                log.write("[bold yellow]⚠️ PDF не скомпилирован (Docker недоступен)[/]")

        except Exception as e:
            log.write(f"[bold red]❌ Ошибка: {e}[/]")
            logger.exception("Error processing vacancy")

    @on(Input.Submitted, "#vacancy-input")
    async def on_input_submitted(self):
        await self.process_vacancy()

    async def on_run(self) -> None:
        self.title = "Resume Helper"


def run_tui():
    from core.config import app_config_from_env

    cfg = app_config_from_env()
    app = ResumeTUI(llm_config=cfg.llm, qdrant_config=cfg.qdrant)
    app.run()


if __name__ == "__main__":
    run_tui()
