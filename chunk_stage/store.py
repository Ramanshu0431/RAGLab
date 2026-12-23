"""Local persistent ChromaDB wrapper with cached SentenceTransformer embeddings."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

DEFAULT_CHROMA_DIR = Path("data/chroma")
DEFAULT_EMBED_MODEL = "BAAI/bge-small-en-v1.5"
COLLECTION_PREFIX = "raglab__"
DEFAULT_BATCH_SIZE = 16

_MODEL_CACHE: dict[str, object] = {}


def collection_name_for(strategy: str) -> str:
    """Return the ChromaDB collection name for a chunking strategy."""
    return f"{COLLECTION_PREFIX}{strategy.strip().lower()}"


def _get_model(model_name: str = DEFAULT_EMBED_MODEL):
    if model_name not in _MODEL_CACHE:
        from sentence_transformers import SentenceTransformer

        _MODEL_CACHE[model_name] = SentenceTransformer(model_name)
    return _MODEL_CACHE[model_name]


def _get_client(persist_dir: str | Path = DEFAULT_CHROMA_DIR):
    import chromadb

    path = Path(persist_dir)
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


def _encode(texts: Sequence[str], model_name: str = DEFAULT_EMBED_MODEL) -> list[list[float]]:
    model = _get_model(model_name)
    vectors = model.encode(
        list(texts),
        batch_size=DEFAULT_BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vectors.tolist()


def index_chunks(
    collection_name: str,
    chunks: Sequence[dict],
    model_name: str = DEFAULT_EMBED_MODEL,
    persist_dir: str | Path = DEFAULT_CHROMA_DIR,
) -> int:
    """Upsert chunks into a local persistent ChromaDB collection."""
    if not chunks:
        return 0

    client = _get_client(persist_dir)
    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )

    ids = [chunk["chunk_id"] for chunk in chunks]
    documents = [chunk["text"] for chunk in chunks]
    metadatas = [chunk["metadata"] for chunk in chunks]
    embeddings = _encode(documents, model_name=model_name)

    for start in range(0, len(ids), DEFAULT_BATCH_SIZE):
        end = start + DEFAULT_BATCH_SIZE
        collection.upsert(
            ids=ids[start:end],
            documents=documents[start:end],
            metadatas=metadatas[start:end],
            embeddings=embeddings[start:end],
        )
    return len(ids)


def query_chunks(
    collection_name: str,
    query: str,
    top_k: int = 3,
    model_name: str = DEFAULT_EMBED_MODEL,
    persist_dir: str | Path = DEFAULT_CHROMA_DIR,
) -> list[dict]:
    """Query a local persistent ChromaDB collection and return ranked results."""
    if top_k <= 0:
        raise ValueError(f"top_k must be > 0, got {top_k}")

    client = _get_client(persist_dir)
    existing = {c.name for c in client.list_collections()}
    if collection_name not in existing:
        raise ValueError(
            f"Collection '{collection_name}' does not exist in {persist_dir}. "
            "Run chunk_stage.index first."
        )

    collection = client.get_collection(name=collection_name)
    total = collection.count()
    if total == 0:
        return []

    query_embedding = _encode([query], model_name=model_name)
    raw = collection.query(
        query_embeddings=query_embedding,
        n_results=min(top_k, total),
        include=["documents", "metadatas", "distances"],
    )

    ids = raw.get("ids", [[]])[0]
    docs = raw.get("documents", [[]])[0]
    metas = raw.get("metadatas", [[]])[0]
    dists = raw.get("distances", [[]])[0]

    results: list[dict] = []
    for rank, (chunk_id, text, metadata, dist) in enumerate(zip(ids, docs, metas, dists), start=1):
        distance = float(dist)
        results.append(
            {
                "rank": rank,
                "chunk_id": chunk_id,
                "text": text,
                "distance": distance,
                "score": 1.0 - distance,
                "metadata": metadata or {},
            }
        )
    return results
