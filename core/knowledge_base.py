from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import httpx

from core.config import QdrantConfig
from core.models import ExperienceFact

logger = logging.getLogger(__name__)  # all-MiniLM-L6-v2


@dataclass
class ChunkedDocument:
    chunks: list[str] = field(default_factory=list)
    metadata: list[dict] = field(default_factory=list)


class KnowledgeBase:
    def __init__(
        self,
        md_path: str | Path = "data/base_resume.md",
        qdrant_config: Optional[QdrantConfig] = None,
    ):
        self.md_path = Path(md_path)
        self.qdrant_config = qdrant_config or QdrantConfig()
        self._qdrant_url: Optional[str] = None
        self._http_client: Optional[httpx.AsyncClient] = None

    @property
    def qdrant_url(self) -> str:
        if self._qdrant_url is None:
            cfg = self.qdrant_config
            self._qdrant_url = f"http://{cfg.host}:{cfg.port}"
        return self._qdrant_url

    async def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(base_url=self.qdrant_url, timeout=30.0)
        return self._http_client

    def load_markdown(self) -> str:
        if not self.md_path.exists():
            logger.warning("Markdown file not found at %s", self.md_path)
            return ""
        return self.md_path.read_text(encoding="utf-8")

    def chunk_markdown(self, text: str) -> ChunkedDocument:
        """Разбивает markdown на логические блоки по секциям."""
        doc = ChunkedDocument()

        sections = text.split("\n## ")
        for i, section in enumerate(sections):
            if not section.strip():
                continue

            lines = section.strip().split("\n")
            if i == 0:
                header = lines[0] if lines else "header"
            else:
                header = f"## {lines[0]}" if lines else "unknown"

            body = "\n".join(lines[1:]) if len(lines) > 1 else ""
            content = f"{header}\n{body}".strip()

            if len(content) < 20:
                continue

            doc.chunks.append(content)
            doc.metadata.append({"section": header, "chunk_index": len(doc.chunks) - 1})

        return doc

    async def ensure_collection(self):
        """Создаёт коллекцию в Qdrant, если её нет."""
        client = await self._get_client()
        collections_resp = await client.get("/collections")
        collections_resp.raise_for_status()
        collections_data = collections_resp.json()
        existing = [c["name"] for c in collections_data.get("result", {}).get("collections", [])]

        if self.qdrant_config.collection_name not in existing:
            payload = {
                "name": self.qdrant_config.collection_name,
                "vectors": {
                    "size": self.qdrant_config.vector_size,
                    "distance": "Cosine",
                },
            }
            resp = await client.put("/collections", json=payload)
            resp.raise_for_status()
            logger.info("Created collection %s", self.qdrant_config.collection_name)

    async def index_document(self, chunks: list[str], metadata: list[dict]):
        """Индексирует чанки в Qdrant (требуется внешний эмбеддер)."""
        logger.info("Indexing %d chunks into Qdrant", len(chunks))
        await self.ensure_collection()

        points = []
        for i, (chunk, meta) in enumerate(zip(chunks, metadata)):
            points.append({
                "id": i + 1,
                "vector": [0.0] * self.qdrant_config.vector_size,
                "payload": {
                    "text": chunk,
                    "section": meta.get("section", ""),
                    "chunk_index": i,
                },
            })

        client = await self._get_client()
        resp = await client.put(
            f"/collections/{self.qdrant_config.collection_name}/points",
            json={"points": points},
        )
        resp.raise_for_status()

    async def search(self, query: str, top_k: int = 5) -> list[ExperienceFact]:
        """Поиск релевантных фактов. Требуется эмбеддер — пока возвращаем всё."""
        logger.info("Searching for: %s", query)

        client = await self._get_client()
        try:
            resp = await client.post(
                f"/collections/{self.qdrant_config.collection_name}/points/search",
                json={
                    "vector": [0.0] * self.qdrant_config.vector_size,
                    "limit": top_k,
                    "with_payload": True,
                },
            )
            resp.raise_for_status()
            results = resp.json().get("result", [])
            facts = []
            for r in results:
                payload = r.get("payload", {})
                facts.append(ExperienceFact(
                    content=payload.get("text", ""),
                    category=payload.get("section", "unknown"),
                    relevance_score=r.get("score", 0.0),
                    source="qdrant",
                ))
            return facts
        except httpx.HTTPError as e:
            logger.warning("Qdrant search failed (%s). Falling back to full text.", e)
            return self._fallback_search(query)

    def _fallback_search(self, query: str) -> list[ExperienceFact]:
        """Keyword-based fallback when Qdrant is unavailable."""
        text = self.load_markdown()
        if not text:
            return []

        query_lower = query.lower()
        query_words = query_lower.split()

        chunks = self.chunk_markdown(text)
        scored = []
        for chunk, meta in zip(chunks.chunks, chunks.metadata):
            chunk_lower = chunk.lower()
            score = sum(1 for w in query_words if w in chunk_lower)
            if score > 0:
                scored.append(ExperienceFact(
                    content=chunk,
                    category=meta.get("section", "unknown"),
                    relevance_score=score / len(query_words),
                    source="fallback",
                ))

        scored.sort(key=lambda x: x.relevance_score, reverse=True)
        return scored[:5]

    async def close(self):
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None
