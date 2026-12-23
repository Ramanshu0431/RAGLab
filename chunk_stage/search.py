"""CLI entrypoint to search a Stage 2 ChromaDB collection by strategy.

Usage:
    python -m chunk_stage.search --strategy <name> --query "<text>" --top-k 3
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from .chunkers import STRATEGIES
from .store import DEFAULT_CHROMA_DIR, DEFAULT_EMBED_MODEL, collection_name_for, query_chunks

SNIPPET_LEN = 200


def _snippet(text: str, limit: int = SNIPPET_LEN) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 3] + "..."


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m chunk_stage.search",
        description="Retrieve top-k chunks from a strategy-specific ChromaDB collection.",
    )
    parser.add_argument(
        "--strategy",
        required=True,
        choices=STRATEGIES,
        help="Chunking strategy collection to search.",
    )
    parser.add_argument("--query", required=True, help="Search query text.")
    parser.add_argument(
        "--top-k",
        type=int,
        default=3,
        help="Number of chunks to retrieve (default: 3).",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_EMBED_MODEL,
        help=f"SentenceTransformer model name (default: {DEFAULT_EMBED_MODEL}).",
    )
    parser.add_argument(
        "--chroma-dir",
        default=str(DEFAULT_CHROMA_DIR),
        help=f"Local ChromaDB directory (default: {DEFAULT_CHROMA_DIR}).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        collection_name = collection_name_for(args.strategy)
        results = query_chunks(
            collection_name=collection_name,
            query=args.query,
            top_k=args.top_k,
            model_name=args.model,
            persist_dir=args.chroma_dir,
        )
        if not results:
            print(f"No chunks found in '{collection_name}'.")
            return 0

        for item in results:
            meta = item["metadata"]
            source_pdf = meta.get("source_pdf", "unknown")
            page = meta.get("page", "?")
            print(
                f"#{item['rank']}  score={item['score']:.4f}  dist={item['distance']:.4f}  "
                f"source={source_pdf}  page={page}"
            )
            print(f"    {_snippet(item['text'])}")
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
