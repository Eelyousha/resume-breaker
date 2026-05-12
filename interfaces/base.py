from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from core.agent import ResumeAgent
from core.config import LLMConfig, QdrantConfig, app_config_from_env
from core.models import GeneratedResume


class BaseInterface(ABC):
    def __init__(
        self,
        llm_config: Optional[LLMConfig] = None,
        qdrant_config: Optional[QdrantConfig] = None,
    ):
        cfg = app_config_from_env()
        self.llm_config = llm_config or cfg.llm
        self.qdrant_config = qdrant_config or cfg.qdrant
        self._agent: Optional[ResumeAgent] = None

    @property
    def agent(self) -> ResumeAgent:
        if self._agent is None:
            from core.knowledge_base import KnowledgeBase

            kb = KnowledgeBase(qdrant_config=self.qdrant_config)
            self._agent = ResumeAgent(
                llm_config=self.llm_config,
                kb=kb,
            )
            self._agent.ask_user = self.ask_user
        return self._agent

    @abstractmethod
    async def ask_user(self, question: str) -> str:
        ...

    @abstractmethod
    async def run(self):
        ...

    async def on_resume_ready(self, resume: GeneratedResume):
        if resume.filepath:
            print(f"\n\u2705 Resume saved to: {resume.filepath}")
        if resume.pdf_path:
            print(f"\U0001f4c4 PDF compiled: {resume.pdf_path}")
        if resume.compiled:
            print("\U0001f389 Compilation successful!")
