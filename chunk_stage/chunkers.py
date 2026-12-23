"""OCR Markdown parsing and chunking strategies for Stage 2."""

from __future__ import annotations

import re
from typing import Callable

STRATEGIES = ("page", "fixed", "heading", "question")

_PAGE_MARKER_RE = re.compile(r"<!--\s*page\s+(\d+)\s*-->", flags=re.IGNORECASE)
_HEADING_SPLIT_RE = re.compile(r"(?=^[ \t]*#{1,3}[ \t]+)", flags=re.MULTILINE)
_QUESTION_SPLIT_RE = re.compile(
    r"(?=^[ \t]*(?:#{1,3}[ \t]+)?(?:\d+\.[ \t]+Question(?:-\d+)?|Question-\d+)\b)",
    flags=re.MULTILINE | re.IGNORECASE,
)
_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _slug(value: str) -> str:
    cleaned = _SLUG_RE.sub("_", value.strip()).strip("_").lower()
    return cleaned or "doc"


def _make_chunk(
    source_pdf: str,
    ocr_method: str,
    strategy: str,
    page: int,
    index: int,
    text: str,
) -> dict:
    chunk_id = f"{_slug(source_pdf)}__{_slug(ocr_method)}__{strategy}__p{page}_c{index}"
    return {
        "chunk_id": chunk_id,
        "text": text,
        "metadata": {
            "source_pdf": source_pdf,
            "ocr_method": ocr_method,
            "strategy": strategy,
            "page": int(page),
        },
    }


def parse_pages(markdown: str) -> list[tuple[int, str]]:
    """Parse ``<!-- page N -->`` markers into ``(page_num, text)`` pairs.

    If no markers are present, returns ``[(1, markdown.strip())]`` when non-empty.
    """
    matches = list(_PAGE_MARKER_RE.finditer(markdown))
    if not matches:
        text = markdown.strip()
        return [(1, text)] if text else []

    pages: list[tuple[int, str]] = []
    leading = markdown[: matches[0].start()].strip()
    if leading:
        pages.append((1, leading))

    for i, match in enumerate(matches):
        page_num = int(match.group(1))
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(markdown)
        body = markdown[start:end].strip()
        if body:
            pages.append((page_num, body))
    return pages


def _chunk_page(
    pages: list[tuple[int, str]],
    source_pdf: str,
    ocr_method: str,
    **_: object,
) -> list[dict]:
    chunks: list[dict] = []
    for page_num, text in pages:
        chunks.append(_make_chunk(source_pdf, ocr_method, "page", page_num, 0, text))
    return chunks


def _chunk_fixed(
    pages: list[tuple[int, str]],
    source_pdf: str,
    ocr_method: str,
    chunk_size: int = 500,
    overlap: int = 100,
    **_: object,
) -> list[dict]:
    if chunk_size <= 0:
        raise ValueError(f"chunk_size must be > 0, got {chunk_size}")
    if not (0 <= overlap < chunk_size):
        raise ValueError(f"overlap must satisfy 0 <= overlap < chunk_size, got {overlap}")

    step = chunk_size - overlap
    chunks: list[dict] = []
    for page_num, text in pages:
        idx = 0
        start = 0
        length = len(text)
        while start < length:
            end = min(start + chunk_size, length)
            window = text[start:end].strip()
            if window:
                chunks.append(_make_chunk(source_pdf, ocr_method, "fixed", page_num, idx, window))
                idx += 1
            if end >= length:
                break
            start += step
    return chunks


def _split_and_chunk(
    pages: list[tuple[int, str]],
    pattern: re.Pattern[str],
    strategy: str,
    source_pdf: str,
    ocr_method: str,
) -> list[dict]:
    chunks: list[dict] = []
    for page_num, text in pages:
        parts = [part.strip() for part in pattern.split(text) if part.strip()]
        for idx, part in enumerate(parts):
            chunks.append(_make_chunk(source_pdf, ocr_method, strategy, page_num, idx, part))
    return chunks


def _chunk_heading(
    pages: list[tuple[int, str]],
    source_pdf: str,
    ocr_method: str,
    **_: object,
) -> list[dict]:
    return _split_and_chunk(pages, _HEADING_SPLIT_RE, "heading", source_pdf, ocr_method)


def _chunk_question(
    pages: list[tuple[int, str]],
    source_pdf: str,
    ocr_method: str,
    **_: object,
) -> list[dict]:
    return _split_and_chunk(pages, _QUESTION_SPLIT_RE, "question", source_pdf, ocr_method)


_STRATEGY_FUNCS: dict[str, Callable[..., list[dict]]] = {
    "page": _chunk_page,
    "fixed": _chunk_fixed,
    "heading": _chunk_heading,
    "question": _chunk_question,
}


def chunk_markdown(
    markdown: str,
    source_pdf: str,
    ocr_method: str,
    strategy: str,
    chunk_size: int = 500,
    overlap: int = 100,
) -> list[dict]:
    """Chunk an OCR Markdown string using the requested strategy."""
    key = strategy.strip().lower()
    if key not in _STRATEGY_FUNCS:
        valid = ", ".join(STRATEGIES)
        raise ValueError(f"Unknown strategy '{strategy}'. Choose from: {valid}")
    pages = parse_pages(markdown)
    return _STRATEGY_FUNCS[key](
        pages=pages,
        source_pdf=source_pdf,
        ocr_method=ocr_method,
        chunk_size=chunk_size,
        overlap=overlap,
    )
