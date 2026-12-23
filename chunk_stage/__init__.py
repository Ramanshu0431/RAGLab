"""Stage 2 chunking, embedding, and local ChromaDB indexing for RAGLab."""

from .chunkers import STRATEGIES, chunk_markdown, parse_pages
from .store import (
    DEFAULT_CHROMA_DIR,
    DEFAULT_EMBED_MODEL,
    collection_name_for,
    index_chunks,
    query_chunks,
)

__all__ = [
    "DEFAULT_CHROMA_DIR",
    "DEFAULT_EMBED_MODEL",
    "STRATEGIES",
    "chunk_markdown",
    "collection_name_for",
    "index_chunks",
    "parse_pages",
    "query_chunks",
]
