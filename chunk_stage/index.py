"""CLI entrypoint to chunk an OCR Markdown file and index into ChromaDB.

Usage:
    python -m chunk_stage.index --input <md_path> --strategies page,fixed,heading,question \
        --pdf-name <name> --ocr-method <method> [--model BAAI/bge-small-en-v1.5]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence
import subprocess

from .chunkers import STRATEGIES, chunk_markdown
from .store import DEFAULT_CHROMA_DIR, DEFAULT_EMBED_MODEL, collection_name_for, index_chunks


def parse_strategies(strategies_str: str) -> list[str]:
    """Parse and validate comma-separated chunking strategy names."""
    strategies: list[str] = []
    seen: set[str] = set()
    for token in strategies_str.split(","):
        name = token.strip().lower()
        if not name:
            continue
        if name not in STRATEGIES:
            valid = ", ".join(STRATEGIES)
            raise ValueError(f"Unknown strategy '{name}'. Choose from: {valid}")
        if name not in seen:
            strategies.append(name)
            seen.add(name)

    if not strategies:
        raise ValueError("No valid strategies specified.")
    return strategies


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m chunk_stage.index",
        description="Chunk an OCR Markdown file and upsert into local ChromaDB collections.",
    )
    parser.add_argument("--input", required=True, help="Path to the OCR Markdown file.")
    parser.add_argument(
        "--strategies",
        default=",".join(STRATEGIES),
        help=f"Comma-separated chunking strategies (default: {','.join(STRATEGIES)}).",
    )
    parser.add_argument("--pdf-name", required=True, help="Source PDF filename metadata.")
    parser.add_argument("--ocr-method", required=True, help="OCR method metadata label.")
    parser.add_argument(
        "--model",
        default=DEFAULT_EMBED_MODEL,
        help=f"SentenceTransformer model name (default: {DEFAULT_EMBED_MODEL}).",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=500,
        help="Window size in characters for the 'fixed' strategy (default: 500).",
    )
    parser.add_argument(
        "--overlap",
        type=int,
        default=100,
        help="Overlap in characters for the 'fixed' strategy (default: 100).",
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
        input_path = Path(args.input)
        if not input_path.is_file():
            raise FileNotFoundError(f"Markdown file not found: {input_path}")

        strategies = parse_strategies(args.strategies)
        markdown = input_path.read_text(encoding="utf-8")

        for strategy in strategies:
            chunks = chunk_markdown(
                markdown=markdown,
                source_pdf=args.pdf_name,
                ocr_method=args.ocr_method,
                strategy=strategy,
                chunk_size=args.chunk_size,
                overlap=args.overlap,
            )
            collection_name = collection_name_for(strategy)
            count = index_chunks(
                collection_name=collection_name,
                chunks=chunks,
                model_name=args.model,
                persist_dir=args.chroma_dir,
            )
            print(f"[indexed] {collection_name}: {count} chunk(s)")
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
