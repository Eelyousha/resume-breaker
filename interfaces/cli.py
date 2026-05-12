from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from typing import Optional

from core.config import LLMConfig, app_config_from_env, llm_from_env
from interfaces.base import BaseInterface

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


class CLIInterface(BaseInterface):
    async def ask_user(self, question: str) -> str:
        print(f"\n\u2753 {question}")
        return input("\u2192 ").strip()

    async def run(self):
        print("Resume Helper CLI")
        print("=" * 50)

        vacancy = self._read_input()
        if not vacancy:
            print("Nothing entered")
            return

        print("\nAnalyzing vacancy...")
        try:
            ctx = await self.agent.process_vacancy(vacancy)
            print("\nResume generated!")

            saved_path = await self.agent.save_and_compile(ctx)
            print(f"\nSaved: {saved_path}")

            if ctx.resume and ctx.resume.compiled:
                print(f"PDF compiled: {ctx.resume.pdf_path}")
            else:
                print("PDF not compiled (Docker unavailable)")

        except KeyboardInterrupt:
            print("\nInterrupted")
        except Exception as e:
            logger.exception("Error")
            print(f"\nError: {e}")

    def _read_input(self) -> str | None:
        if not sys.stdin.isatty():
            return sys.stdin.read().strip() or None
        return input("Vacancy URL or description: ").strip() or None


def main():
    parser = argparse.ArgumentParser(description="Resume Helper CLI")
    parser.add_argument("--model", help="LLM model (overrides env)")
    parser.add_argument("--provider", choices=["openrouter", "ollama"], help="LLM provider")
    parser.add_argument("--base-url", help="LLM API base URL (overrides env)")
    parser.add_argument("--api-key", help="API key (overrides env)")
    parser.add_argument("vacancy", nargs="?", help="Vacancy URL or text")
    args = parser.parse_args()

    cfg = llm_from_env()
    if args.provider:
        cfg.provider = args.provider
    if args.model:
        cfg.model = args.model
    if args.base_url:
        cfg.base_url = args.base_url
    if args.api_key:
        cfg.api_key = args.api_key

    interface = CLIInterface(llm_config=cfg)
    asyncio.run(interface.run())


if __name__ == "__main__":
    main()
