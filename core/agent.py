from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Optional

from core.knowledge_base import KnowledgeBase
from core.llm import LLMClient, LLMConfig
from core.models import (
    AgentContext,
    GeneratedResume,
    JobRequirement,
    ResumeSection,
    VacancyInfo,
)
from core.resume_builder import ResumeBuilder

logger = logging.getLogger(__name__)

SKILLS_PATH = Path("skills/agents.md")
SYSTEM_PROMPT_TEMPLATE = """{agent_instructions}

## Base info about candidate
{base_info}
"""


class ResumeAgent:
    def __init__(
        self,
        llm_config: Optional[LLMConfig] = None,
        kb: Optional[KnowledgeBase] = None,
        builder: Optional[ResumeBuilder] = None,
    ):
        self.llm = LLMClient(llm_config)
        self.kb = kb or KnowledgeBase()
        self.builder = builder or ResumeBuilder()
        self._system_prompt: Optional[str] = None

    async def _load_system_prompt(self) -> str:
        if self._system_prompt:
            return self._system_prompt

        instructions = ""
        if SKILLS_PATH.exists():
            instructions = SKILLS_PATH.read_text(encoding="utf-8")

        base_info = self.kb.load_markdown()
        self._system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            agent_instructions=instructions,
            base_info=base_info,
        )
        return self._system_prompt

    async def _fetch_vacancy_text(self, url_or_text: str) -> str:
        """Извлекает текст вакансии: если URL — парсит, иначе возвращает как есть."""
        url_pattern = re.compile(r"https?://[^\s]+")
        if url_pattern.fullmatch(url_or_text.strip()):
            return await self._fetch_url(url_or_text)
        return url_or_text

    async def _fetch_url(self, url: str) -> str:
        """Заглушка для извлечения текста по URL.
        В реальности можно использовать Jina Reader, Firecrawl, и т.д."""
        try:
            import httpx
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(
                    f"https://r.jina.ai/{url}",
                    headers={"X-Return-Format": "text"},
                )
                if resp.status_code == 200:
                    return resp.text[:8000]
        except Exception as e:
            logger.warning("Failed to fetch URL via Jina: %s", e)
        return f"[Не удалось загрузить вакансию по ссылке: {url}]"

    async def _parse_vacancy(self, text: str) -> VacancyInfo:
        """Парсит текст вакансии в структурированный вид через LLM."""
        system = await self._load_system_prompt()
        messages = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": (
                    "Проанализируй следующее описание вакансии и верни JSON:\n"
                    "{\n"
                    '  "title": "название должности",\n'
                    '  "company": "компания или null",\n'
                    '  "description": "полный текст",\n'
                    '  "requirements": [{"category": "технологии/опыт/софт-скиллы", '
                    '"skills": ["скилл1", "скилл2"], "importance": "must/should/nice"}],\n'
                    '  "responsibilities": ["обязанность1", "обязанность2"]\n'
                    "}\n\n"
                    f"Текст вакансии:\n{text}"
                ),
            },
        ]
        try:
            result = await self.llm.chat_structured(messages, dict)
            reqs = [
                JobRequirement(**r) for r in result.get("requirements", [])
            ]
            return VacancyInfo(
                title=result.get("title", "Unknown"),
                company=result.get("company"),
                description=result.get("description", text),
                requirements=reqs,
                responsibilities=result.get("responsibilities", []),
            )
        except Exception as e:
            logger.warning("Failed to parse vacancy: %s", e)
            return VacancyInfo(
                title="Unknown",
                description=text,
            )

    async def _search_relevant_facts(self, vacancy: VacancyInfo) -> list:
        """Ищет релевантные факты по каждому требованию."""
        all_facts = []
        seen = set()

        queries = [vacancy.title, vacancy.description[:500]]
        for req in vacancy.requirements:
            queries.extend(req.skills)

        for query in queries:
            facts = await self.kb.search(query, top_k=3)
            for fact in facts:
                if fact.content not in seen:
                    seen.add(fact.content)
                    all_facts.append(fact)

        return all_facts

    async def _identify_gaps(self, vacancy: VacancyInfo, facts: list) -> list[str]:
        """Определяет пробелы между требованиями и фактами."""
        gaps = []
        facts_text = "\n\n".join(f.content for f in facts)

        system = await self._load_system_prompt()
        messages = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": (
                    "Сравни требования вакансии с фактами из базы знаний кандидата.\n\n"
                    f"Требования вакансии:\n{json.dumps([{'category': r.category, 'skills': r.skills} for r in vacancy.requirements], ensure_ascii=False, indent=2)}\n\n"
                    f"Факты о кандидате:\n{facts_text}\n\n"
                    "Верни JSON-список пробелов: массив строк вида "
                    '["Нет информации об опыте с X", "Не указан Y"]. '
                    "Если пробелов нет — верни пустой массив []."
                ),
            },
        ]
        try:
            result = await self.llm.chat_structured(messages, list)
            return result if isinstance(result, list) else []
        except Exception as e:
            logger.warning("Failed to identify gaps: %s", e)
            return []

    async def ask_user(self, question: str) -> str:
        """Задаёт вопрос пользователю (переопределяется интерфейсом)."""
        raise NotImplementedError("Must be overridden by interface")

    async def _resolve_gaps(self, gaps: list[str]) -> dict[str, str]:
        """Разрешает пробелы через диалог с пользователем."""
        answers = {}
        if not gaps:
            return answers

        logger.info("Found %d gaps to resolve", len(gaps))
        system = await self._load_system_prompt()
        messages = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": (
                    "У нас есть следующие пробелы между требованиями вакансии и данными кандидата:\n"
                    + "\n".join(f"- {g}" for g in gaps)
                    + "\n\nДля каждого пробела предложи вариант решения: "
                    "может ли кандидат иметь этот опыт судя по его бэкграунду, "
                    "нужно ли задать уточняющий вопрос, или стоит просто исключить "
                    "это требование. Ответь в свободной форме."
                ),
            },
        ]
        suggestion = await self.llm.chat(messages)
        logger.info("Suggestion for gaps: %s", suggestion)

        for gap in gaps:
            user_answer = await self.ask_user(
                f"По вакансии требуется: {gap}\n"
                f"Рекомендация: у тебя есть этот опыт? (да/нет/уточнение)"
            )
            answers[gap] = user_answer

        return answers

    async def _generate_latex(self, context: AgentContext) -> str:
        """Генерирует LaTeX-код резюме через LLM."""
        template = self.builder.load_template()
        facts_text = "\n\n".join(f.content for f in context.relevant_facts)
        answers_text = "\n".join(
            f"- {k}: {v}" for k, v in context.user_answers.items()
        )
        requirements_text = json.dumps(
            [
                {"category": r.category, "skills": r.skills, "importance": r.importance}
                for r in context.vacancy.requirements
            ],
            ensure_ascii=False,
            indent=2,
        )

        system = await self._load_system_prompt()
        messages = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": (
                    "Сгенерируй резюме под вакансию. Используй шаблон как образец форматирования.\n\n"
                    f"## Шаблон (для справки):\n```latex\n{template}\n```\n\n"
                    f"## Требования вакансии:\n{requirements_text}\n\n"
                    f"## Релевантные факты:\n{facts_text}\n\n"
                    f"## Ответы пользователя на уточнения:\n{answers_text}\n\n"
                    "Верни ПОЛНЫЙ LaTeX-документ (от \\documentclass до \\end{document}). "
                    "Подстрой порядок навыков и достижения под вакансию. "
                    "Можешь переформулировать, но не выдумывай то, чего нет в фактах."
                ),
            },
        ]
        return await self.llm.chat(messages)

    async def process_vacancy(self, url_or_text: str) -> AgentContext:
        """Основной метод обработки вакансии."""
        vacancy_text = await self._fetch_vacancy_text(url_or_text)
        vacancy = await self._parse_vacancy(vacancy_text)
        facts = await self._search_relevant_facts(vacancy)
        gaps = await self._identify_gaps(vacancy, facts)

        context = AgentContext(
            vacancy=vacancy,
            relevant_facts=facts,
            gaps=gaps,
        )

        if gaps:
            answers = await self._resolve_gaps(gaps)
            context.user_answers = answers

        latex_content = await self._generate_latex(context)
        context.resume = GeneratedResume(
            filepath="",
            latex_content=latex_content,
        )

        return context

    async def save_and_compile(self, context: AgentContext, output_name: str = "resume") -> Path:
        """Сохраняет .tex и компилирует в .pdf."""
        if not context.resume:
            raise ValueError("No resume generated yet")

        output_dir = Path("data/output")
        tex_path = output_dir / f"{output_name}.tex"
        pdf_path = output_dir / f"{output_name}.pdf"

        saved_path = self.builder.save_resume(context.resume.latex_content, tex_path)
        context.resume.filepath = str(saved_path)

        compiled = await self._compile_latex(tex_path)
        if compiled:
            context.resume.compiled = True
            context.resume.pdf_path = str(pdf_path)
            logger.info("Successfully compiled %s", pdf_path)
        else:
            logger.error("Failed to compile LaTeX")

        return saved_path

    async def _compile_latex(self, tex_path: Path) -> bool:
        """Компилирует LaTeX через Docker."""
        import subprocess

        tex_path = tex_path.resolve()
        output_dir = tex_path.parent.resolve()

        try:
            result = subprocess.run(
                [
                    "docker", "run", "--rm",
                    "-v", f"{output_dir}:/data",
                    "texlive/texlive:latest",
                    "pdflatex", "-interaction=nonstopmode",
                    f"/data/{tex_path.name}",
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode != 0:
                logger.warning("LaTeX compilation log:\n%s", result.stdout[-2000:])
                return False
            return True
        except FileNotFoundError:
            logger.warning("Docker not available. LaTeX compilation skipped.")
            return False
        except Exception as e:
            logger.error("Compilation failed: %s", e)
            return False

    async def close(self):
        await self.llm.close()
        await self.kb.close()
