"""CLI entrypoint for Stage 1 OCR extraction and caching.

Usage:
    python -m ocr_stage.pipeline --pdf <path> --pages 1,4 --methods textlayer,tesseract,vision
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .extractors import (
    AVAILABLE_METHODS,
    extract_tesseract,
    extract_textlayer,
    extract_vision,
    format_pages_markdown,
    get_gemini_model,
    load_env_file,
)
from .render import DEFAULT_DPI, RenderedStrip, render_pdf_pages

IMAGE_METHODS = frozenset({"tesseract", "vision"})


def parse_pages(pages_str: str) -> list[int]:
    """Parse a comma-separated list of 1-indexed pages and ranges (e.g. '1,4' or '1-3,5')."""
    pages: set[int] = set()
    for token in pages_str.split(","):
        part = token.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            try:
                start = int(bounds[0].strip())
                end = int(bounds[1].strip())
            except ValueError as exc:
                raise ValueError(f"Invalid page range: '{part}'") from exc
            if start < 1 or end < start:
                raise ValueError(f"Invalid page range: '{part}' (must satisfy 1 <= start <= end)")
            pages.update(range(start, end + 1))
        else:
            try:
                page = int(part)
            except ValueError as exc:
                raise ValueError(f"Invalid page number: '{part}'") from exc
            if page < 1:
                raise ValueError(f"Page numbers must be >= 1, got {page}")
            pages.add(page)

    if not pages:
        raise ValueError("No valid pages specified.")
    return sorted(pages)


def parse_methods(methods_str: str) -> list[str]:
    """Parse and validate comma-separated extractor method names."""
    methods: list[str] = []
    seen: set[str] = set()
    for token in methods_str.split(","):
        name = token.strip().lower()
        if not name:
            continue
        if name not in AVAILABLE_METHODS:
            valid = ", ".join(AVAILABLE_METHODS)
            raise ValueError(f"Unknown method '{name}'. Choose from: {valid}")
        if name not in seen:
            methods.append(name)
            seen.add(name)

    if not methods:
        raise ValueError("No valid methods specified.")
    return methods


def _load_meta(meta_path: Path) -> dict:
    if not meta_path.is_file():
        return {"methods": {}}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("methods", {})
            return data
    except (json.JSONDecodeError, OSError):
        pass
    return {"methods": {}}


def _save_meta(meta_path: Path, meta: dict) -> None:
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_pipeline(
    pdf_path: str | Path,
    pages: list[int],
    methods: list[str],
    output_dir: str | Path = "output",
    dpi: int = DEFAULT_DPI,
    force: bool = False,
    model: str | None = None,
    lang: str = "eng",
) -> Path:
    """Run requested OCR methods on a PDF and cache outputs under output/<pdf_stem>/."""
    load_env_file()

    pdf = Path(pdf_path)
    if not pdf.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf}")

    pdf_stem = pdf.stem
    cache_dir = Path(output_dir) / pdf_stem
    cache_dir.mkdir(parents=True, exist_ok=True)
    meta_path = cache_dir / "meta.json"

    meta = _load_meta(meta_path)
    meta.update(
        {
            "pdf": pdf.name,
            "pdf_path": str(pdf),
            "pdf_stem": pdf_stem,
            "last_pages_requested": pages,
            "dpi": dpi,
        }
    )

    to_run: list[str] = []
    for method in methods:
        out_file = cache_dir / f"{method}.md"
        if out_file.exists() and not force:
            print(f"[skip] {method}: cached at {out_file}")
        else:
            to_run.append(method)

    if not to_run:
        if not meta_path.exists():
            _save_meta(meta_path, meta)
        print(f"All requested methods are already cached in {cache_dir} (use --force to rerun).")
        return cache_dir

    strips: list[RenderedStrip] | None = None
    strip_counts: dict[str, int] = {}
    if any(m in IMAGE_METHODS for m in to_run):
        print(f"[render] {pdf.name} pages={pages} dpi={dpi}...")
        render_start = time.perf_counter()
        strips = render_pdf_pages(pdf_path=pdf, pages=pages, dpi=dpi)
        counts = Counter(s.page_num for s in strips)
        strip_counts = {str(p): counts[p] for p in pages}
        render_elapsed = time.perf_counter() - render_start
        print(
            f"[render] produced {len(strips)} strip(s) across {len(pages)} page(s) "
            f"in {render_elapsed:.2f}s"
        )

    for method in to_run:
        out_file = cache_dir / f"{method}.md"
        start = time.perf_counter()
        used_model: str | None = None

        print(f"[run] {method} -> {out_file}...")
        if method == "textlayer":
            page_texts = extract_textlayer(pdf_path=pdf, pages=pages)
        elif method == "tesseract":
            assert strips is not None
            page_texts = extract_tesseract(strips=strips, lang=lang)
        elif method == "vision":
            assert strips is not None
            used_model = get_gemini_model(model)
            page_texts = extract_vision(strips=strips, model=used_model)
        else:
            raise ValueError(f"Unsupported method: {method}")

        markdown = format_pages_markdown(page_texts)
        out_file.write_text(markdown, encoding="utf-8")
        elapsed = time.perf_counter() - start

        entry = {
            "output_file": out_file.name,
            "pages": pages,
            "dpi": dpi if method in IMAGE_METHODS else None,
            "model": used_model,
            "strip_counts": strip_counts if method in IMAGE_METHODS else None,
            "char_count": len(markdown),
            "elapsed_seconds": round(elapsed, 3),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        meta["methods"][method] = entry
        _save_meta(meta_path, meta)
        print(f"[done] {method}: {len(markdown)} chars in {elapsed:.2f}s")

    return cache_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m ocr_stage.pipeline",
        description="Run Stage 1 OCR extractors on PDF pages and cache Markdown outputs.",
    )
    parser.add_argument("--pdf", required=True, help="Path to the input PDF file.")
    parser.add_argument(
        "--pages",
        required=True,
        help="1-indexed page numbers or ranges, e.g. '1,4' or '1-3,5'.",
    )
    parser.add_argument(
        "--methods",
        default=",".join(AVAILABLE_METHODS),
        help=f"Comma-separated OCR methods (default: {','.join(AVAILABLE_METHODS)}).",
    )
    parser.add_argument(
        "--output-dir",
        default="output",
        help="Root output directory for cached results (default: output).",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=DEFAULT_DPI,
        help=f"DPI for rendering PDF pages to PNG (default: {DEFAULT_DPI}).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Override GEMINI_MODEL for the vision extractor.",
    )
    parser.add_argument(
        "--lang",
        default="eng",
        help="Tesseract language code (default: eng).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-run methods even if cached output files already exist.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        pages = parse_pages(args.pages)
        methods = parse_methods(args.methods)
        run_pipeline(
            pdf_path=args.pdf,
            pages=pages,
            methods=methods,
            output_dir=args.output_dir,
            dpi=args.dpi,
            force=args.force,
            model=args.model,
            lang=args.lang,
        )
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
