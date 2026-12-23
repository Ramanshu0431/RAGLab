"""OCR extractors: PyMuPDF textlayer, Tesseract, and Gemini Vision."""

from __future__ import annotations

import io
import os
import random
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from .render import RenderedStrip

AVAILABLE_METHODS = ("textlayer", "tesseract", "vision")
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"

VISION_PROMPT = (
    "Transcribe ALL visible content from this document image into clean Markdown.\n"
    "Rules:\n"
    "- Preserve headings, lists, tables, and reading order faithfully.\n"
    "- Write mathematical equations in LaTeX ($...$ inline, $$...$$ display).\n"
    "- For diagrams, plots, logos, or figures without plain text, insert a concise note "
    "like [DIAGRAM: brief description].\n"
    "- Do NOT summarize, explain, solve problems, or add commentary.\n"
    "- Output only the transcription."
)


def load_env_file(env_path: str | Path | None = None) -> None:
    """Load key=value pairs from .env without overriding existing environment variables."""
    candidates = [Path(env_path)] if env_path else [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent.parent / ".env",
    ]
    target = next((p for p in candidates if p.is_file()), None)
    if target is None:
        return

    try:
        from dotenv import load_dotenv

        load_dotenv(dotenv_path=target, override=False)
        return
    except ImportError:
        pass

    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def format_pages_markdown(page_texts: dict[int, str]) -> str:
    """Format per-page OCR output with HTML page markers."""
    blocks = []
    for page_num in sorted(page_texts):
        text = page_texts[page_num].strip()
        blocks.append(f"<!-- page {page_num} -->\n{text}" if text else f"<!-- page {page_num} -->")
    return "\n\n".join(blocks) + "\n"


def extract_textlayer(pdf_path: str | Path, pages: Iterable[int]) -> dict[int, str]:
    """Extract embedded text layer from selected 1-indexed PDF pages using PyMuPDF."""
    import fitz

    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")

    results: dict[int, str] = {}
    with fitz.open(path) as doc:
        num_pages = len(doc)
        for page_num in pages:
            if page_num < 1 or page_num > num_pages:
                raise ValueError(
                    f"Page {page_num} is out of range for '{path.name}' (1..{num_pages})."
                )
            results[page_num] = doc[page_num - 1].get_text("text").strip()
    return results


def extract_tesseract(
    strips: Iterable[RenderedStrip],
    lang: str = "eng",
) -> dict[int, str]:
    """Run Tesseract OCR on rendered PNG strips and merge strips by page."""
    import pytesseract
    from PIL import Image

    grouped: dict[int, list[str]] = defaultdict(list)
    for strip in strips:
        with Image.open(io.BytesIO(strip.png_bytes)) as img:
            text = pytesseract.image_to_string(img, lang=lang).strip()
        if text:
            grouped[strip.page_num].append(text)
        else:
            grouped.setdefault(strip.page_num, [])

    return {page_num: "\n\n".join(parts) for page_num, parts in sorted(grouped.items())}


def _is_rate_limit_error(exc: Exception) -> bool:
    """Detect HTTP 429 / RESOURCE_EXHAUSTED errors from google-genai."""
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code == 429:
        return True
    status = str(getattr(exc, "status", "")).upper()
    if status == "RESOURCE_EXHAUSTED":
        return True
    msg = str(exc).upper()
    return "429" in msg or "RESOURCE_EXHAUSTED" in msg or "TOO MANY REQUESTS" in msg


def _extract_retry_after(exc: Exception) -> float | None:
    """Attempt to read a numeric Retry-After header from an API exception."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except (TypeError, ValueError):
        return None


def _build_strip_prompt(strip: RenderedStrip) -> str:
    if strip.total_strips == 1:
        return VISION_PROMPT
    if strip.strip_index == 0:
        note = (
            f"\n\nNote: This is strip 1 of {strip.total_strips} from a tall page "
            f"(page {strip.page_num}). Transcribe all visible content on this strip."
        )
    else:
        note = (
            f"\n\nNote: This is strip {strip.strip_index + 1} of {strip.total_strips} "
            f"from a tall page (page {strip.page_num}). Its top edge slightly overlaps "
            "the bottom of the previous strip; transcribe cleanly without adding extra text."
        )
    return VISION_PROMPT + note


def _call_gemini_with_retry(
    client,
    model_name: str,
    png_bytes: bytes,
    prompt: str,
    max_retries: int = 5,
    base_delay: float = 2.0,
    max_delay: float = 60.0,
) -> str:
    from google.genai import types

    part = types.Part.from_bytes(data=png_bytes, mime_type="image/png")
    for attempt in range(max_retries + 1):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[part, prompt],
            )
            return (response.text or "").strip()
        except Exception as exc:
            if not _is_rate_limit_error(exc) or attempt >= max_retries:
                raise
            retry_after = _extract_retry_after(exc)
            if retry_after is not None:
                delay = min(retry_after, max_delay)
            else:
                delay = min(base_delay * (2**attempt) + random.uniform(0.0, 1.0), max_delay)
            print(
                f"[vision] 429 rate limit hit (attempt {attempt + 1}/{max_retries}); "
                f"retrying in {delay:.1f}s...",
                file=sys.stderr,
            )
            time.sleep(delay)
    return ""


def get_gemini_model(model: str | None = None) -> str:
    """Resolve the Gemini model name from explicit arg, env var, or default."""
    load_env_file()
    return (model or os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()


def extract_vision(
    strips: Iterable[RenderedStrip],
    model: str | None = None,
    max_retries: int = 5,
    base_delay: float = 2.0,
) -> dict[int, str]:
    """Run Gemini Vision OCR on rendered PNG strips using the google-genai SDK."""
    from google import genai

    load_env_file()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Add it to .env or export it in your shell."
        )

    model_name = get_gemini_model(model)
    client = genai.Client(api_key=api_key)

    grouped: dict[int, list[str]] = defaultdict(list)
    for strip in strips:
        prompt = _build_strip_prompt(strip)
        text = _call_gemini_with_retry(
            client=client,
            model_name=model_name,
            png_bytes=strip.png_bytes,
            prompt=prompt,
            max_retries=max_retries,
            base_delay=base_delay,
        )
        if text:
            grouped[strip.page_num].append(text)
        else:
            grouped.setdefault(strip.page_num, [])

    return {page_num: "\n\n".join(parts) for page_num, parts in sorted(grouped.items())}
