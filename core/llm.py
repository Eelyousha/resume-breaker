from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Optional

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.output_parsers import JsonOutputParser
from langchain_openai import ChatOpenAI

if TYPE_CHECKING:
    from core.config import LLMConfig

logger = logging.getLogger(__name__)


def _build_extra_headers(config: LLMConfig) -> dict[str, str]:
    headers: dict[str, str] = {}
    if config.provider == "openrouter":
        headers["HTTP-Referer"] = "https://github.com/ilya/resume-helper"
    return headers


class LLMClient:
    def __init__(self, config: Optional[LLMConfig] = None):
        from core.config import LLMConfig as _cfg

        self.config = config or _cfg()
        self._llm: Optional[ChatOpenAI] = None

    def _get_llm(self, temperature: Optional[float] = None) -> ChatOpenAI:
        if self._llm is None:
            self._llm = ChatOpenAI(
                model=self.config.model,
                temperature=temperature if temperature is not None else self.config.temperature,
                max_tokens=self.config.max_tokens,
                api_key=self.config.api_key or "sk-placeholder",
                base_url=self.config.base_url,
                default_headers=_build_extra_headers(self.config),
            )
        return self._llm

    def _as_langchain_messages(self, messages: list[dict]) -> list[BaseMessage]:
        lc_messages: list[BaseMessage] = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                lc_messages.append(SystemMessage(content=content))
            elif role == "assistant":
                lc_messages.append(AIMessage(content=content))
            else:
                lc_messages.append(HumanMessage(content=content))
        return lc_messages

    async def chat(self, messages: list[dict], stream: bool = False) -> str:
        llm = self._get_llm()
        lc_messages = self._as_langchain_messages(messages)

        if stream:
            chunks: list[str] = []
            async for chunk in llm.astream(lc_messages):
                if chunk.content:
                    chunks.append(str(chunk.content))
            return "".join(chunks)

        result = await llm.ainvoke(lc_messages)
        return str(result.content)

    async def chat_structured(self, messages: list[dict], response_model: type) -> dict:
        system_msg = (
            "You are a precise assistant. Always respond with valid JSON "
            "matching the requested schema. No markdown, no extra text."
        )
        lc_messages = self._as_langchain_messages(messages)
        prompt_messages = [SystemMessage(content=system_msg)] + lc_messages

        llm = self._get_llm(temperature=0.1)
        try:
            llm_with_fmt = llm.bind(response_format={"type": "json_object"})
            result = await llm_with_fmt.ainvoke(prompt_messages)
            return json.loads(str(result.content))
        except Exception as e:
            logger.warning("JSON mode failed (%s), falling back to parser", e)
            result = await llm.ainvoke(prompt_messages)
            parser = JsonOutputParser()
            return await parser.aparse(str(result.content))

    async def close(self):
        self._llm = None
