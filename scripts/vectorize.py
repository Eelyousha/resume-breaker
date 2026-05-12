from __future__ import annotations

import argparse
import asyncio
import logging

from core.config import QdrantConfig, app_config_from_env
from core.knowledge_base import KnowledgeBase

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def vectorize(
    md_path: str = "data/base_resume.md",
    qdrant_cfg: QdrantConfig | None = None,
):
    qdrant_cfg = qdrant_cfg or app_config_from_env().qdrant
    kb = KnowledgeBase(md_path=md_path, qdrant_config=qdrant_cfg)

    text = kb.load_markdown()
    if not text:
        logger.error("No content in %s", md_path)
        return

    doc = kb.chunk_markdown(text)
    logger.info("Loaded %d chunks from %s", len(doc.chunks), md_path)

    for i, (chunk, meta) in enumerate(zip(doc.chunks, doc.metadata)):
        logger.debug("Chunk %d [%s]: %s...", i, meta["section"], chunk[:80])

    await kb.index_document(doc.chunks, doc.metadata)
    logger.info(
        "Vectorized %d chunks into '%s'",
        len(doc.chunks),
        qdrant_cfg.collection_name,
    )

    await kb.close()


def main():
    parser = argparse.ArgumentParser(description="Vectorize resume markdown into Qdrant")
    parser.add_argument("--md-path", default="data/base_resume.md")
    parser.add_argument("--qdrant-host", default=None)
    parser.add_argument("--qdrant-port", type=int, default=None)
    args = parser.parse_args()

    cfg = app_config_from_env().qdrant
    if args.qdrant_host:
        cfg.host = args.qdrant_host
    if args.qdrant_port:
        cfg.port = args.qdrant_port

    asyncio.run(vectorize(md_path=args.md_path, qdrant_cfg=cfg))


if __name__ == "__main__":
    main()
