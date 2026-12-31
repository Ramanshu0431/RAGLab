import argparse
from pathlib import Path

from .chunkers import chunk_markdown
from .index import parse_strategies
from .store import DEFAULT_CHROMA_DIR, DEFAULT_EMBED_MODEL, collection_name_for, index_chunks


def main():
    parser = argparse.ArgumentParser(description="Batch index all OCR Markdown files into ChromaDB.")
    parser.add_argument("--subject-dir", default="output/mlf", help="Root folder containing .md files")
    parser.add_argument("--strategies", default="page,fixed,heading,question")
    parser.add_argument("--ocr-method", default="pymupdf", help="Metadata label (e.g. pymupdf or chandra)")
    parser.add_argument("--model", default=DEFAULT_EMBED_MODEL)
    parser.add_argument("--chunk-size", type=int, default=500)
    parser.add_argument("--overlap", type=int, default=100)
    parser.add_argument("--chroma-dir", default=str(DEFAULT_CHROMA_DIR))
    args = parser.parse_args()

    subject_dir = Path(args.subject_dir)
    md_files = sorted(subject_dir.rglob("*.md"))

    if not md_files:
        print(f"No .md files found in {subject_dir}")
        return

    strategies = parse_strategies(args.strategies)
    print(f"Found {len(md_files)} Markdown file(s) in {subject_dir}")
    print(f"Strategies: {', '.join(strategies)} | Model: {args.model}\n")

    for i, md_path in enumerate(md_files, 1):
        rel = md_path.relative_to(subject_dir)
        pdf_name = str(rel.with_suffix(".pdf"))
        markdown = md_path.read_text(encoding="utf-8")

        print(f"[{i}/{len(md_files)}] {pdf_name}")
        for strategy in strategies:
            chunks = chunk_markdown(
                markdown=markdown,
                source_pdf=pdf_name,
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
            print(f"  [indexed] {collection_name}: {count} chunk(s)")

    print("\nAll files indexed into ChromaDB!")


if __name__ == "__main__":
    main()