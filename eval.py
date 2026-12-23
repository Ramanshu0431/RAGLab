"""Evaluate OCR Markdown outputs against ground truth using normalized CER and WER.

Usage:
    python eval.py <pred_path> <truth_path>
    python eval.py --table <pdf_stem> <truth_path>
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", flags=re.DOTALL)
_MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_DIAGRAM_NOTE_RE = re.compile(r"\[DIAGRAM:[^\]]*\]", flags=re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_LATEX_TEXT_RE = re.compile(r"\\text\{([^}]*)\}")
_LATEX_RIGHTARROW_RE = re.compile(r"\\rightarrow(?![a-zA-Z])")
_LATEX_TIMES_RE = re.compile(r"\\times(?![a-zA-Z])")
_LATEX_CDOT_RE = re.compile(r"\\cdot(?![a-zA-Z])")
_DOT_LEADER_RE = re.compile(r"\.{3,}")
_MARKDOWN_SYMBOL_RE = re.compile(r"[*_#]")
_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class EvalResult:
    """Evaluation metrics for a single prediction file against ground truth."""

    method: str
    pred_path: Path
    cer: float
    wer: float
    pred_chars: int
    truth_chars: int
    pred_words: int
    truth_words: int


def clean_markdown(text: str) -> str:
    """Normalize Markdown text prior to CER/WER scoring.

    Strips:
    - HTML comments (e.g. ``<!-- page N -->``)
    - Markdown image links (``![alt](url)``)
    - ``[DIAGRAM: ...]`` notes
    - HTML tags (replaced with a single space to preserve table text)
    - Common LaTeX wrappers (``$``, ``\\text{...}``, ``\\rightarrow``, ``\\times``, ``\\cdot``)
    - Dot leaders (3+ consecutive dots)
    - Markdown emphasis/heading symbols (``*``, ``_``, ``#``)
    And collapses all extra whitespace to single spaces.
    """
    cleaned = _HTML_COMMENT_RE.sub(" ", text)
    cleaned = _MD_IMAGE_RE.sub("", cleaned)
    cleaned = _DIAGRAM_NOTE_RE.sub(" ", cleaned)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = _LATEX_TEXT_RE.sub(r"\1", cleaned)
    cleaned = _LATEX_RIGHTARROW_RE.sub("→", cleaned)
    cleaned = _LATEX_TIMES_RE.sub("×", cleaned)
    cleaned = _LATEX_CDOT_RE.sub("·", cleaned)
    cleaned = cleaned.replace("$", "")
    cleaned = _DOT_LEADER_RE.sub(" ", cleaned)
    cleaned = _MARKDOWN_SYMBOL_RE.sub("", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def levenshtein_distance(ref: Sequence, hyp: Sequence) -> int:
    """Compute exact Levenshtein edit distance in O(min(len(ref), len(hyp))) memory."""
    if len(ref) < len(hyp):
        ref, hyp = hyp, ref
    if not hyp:
        return len(ref)

    prev_row = list(range(len(hyp) + 1))
    for i, ref_item in enumerate(ref, start=1):
        curr_row = [i] + [0] * len(hyp)
        for j, hyp_item in enumerate(hyp, start=1):
            cost = 0 if ref_item == hyp_item else 1
            curr_row[j] = min(
                prev_row[j] + 1,      # deletion
                curr_row[j - 1] + 1,  # insertion
                prev_row[j - 1] + cost,  # substitution
            )
        prev_row = curr_row
    return prev_row[-1]


def compute_error_rate(ref: Sequence, hyp: Sequence) -> float:
    """Return normalized edit distance as a percentage."""
    if not ref:
        return 0.0 if not hyp else 100.0
    return (levenshtein_distance(ref, hyp) / len(ref)) * 100.0


def evaluate_pair(pred_path: Path, truth_path: Path, method_name: str | None = None) -> EvalResult:
    """Clean and score a prediction Markdown file against a ground-truth file."""
    if not pred_path.is_file():
        raise FileNotFoundError(f"Prediction file not found: {pred_path}")
    if not truth_path.is_file():
        raise FileNotFoundError(f"Truth file not found: {truth_path}")

    pred_clean = clean_markdown(pred_path.read_text(encoding="utf-8"))
    truth_clean = clean_markdown(truth_path.read_text(encoding="utf-8"))

    pred_words = pred_clean.split()
    truth_words = truth_clean.split()

    cer = compute_error_rate(truth_clean, pred_clean)
    wer = compute_error_rate(truth_words, pred_words)

    return EvalResult(
        method=method_name or pred_path.stem,
        pred_path=pred_path,
        cer=cer,
        wer=wer,
        pred_chars=len(pred_clean),
        truth_chars=len(truth_clean),
        pred_words=len(pred_words),
        truth_words=len(truth_words),
    )


def evaluate_table(
    pdf_stem: str,
    truth_path: Path,
    output_dir: Path = Path("output"),
) -> list[EvalResult]:
    """Auto-discover all *.md files in output/<pdf_stem>/ and score them."""
    target_dir = output_dir / pdf_stem
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Output directory not found: {target_dir}")

    md_files = sorted(p for p in target_dir.glob("*.md") if p.is_file())
    if not md_files:
        raise FileNotFoundError(f"No .md files found in: {target_dir}")

    results = [evaluate_pair(pred_path=p, truth_path=truth_path, method_name=p.stem) for p in md_files]
    results.sort(key=lambda r: (r.cer, r.wer, r.method))
    return results


def format_markdown_table(results: Sequence[EvalResult]) -> str:
    """Format evaluation results as a clean Markdown table."""
    lines = [
        "| Method | CER (%) | WER (%) | Pred Chars | Truth Chars | Pred Words | Truth Words |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(
            f"| {r.method} | {r.cer:.2f}% | {r.wer:.2f}% | "
            f"{r.pred_chars} | {r.truth_chars} | {r.pred_words} | {r.truth_words} |"
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python eval.py",
        description="Compute normalized CER and WER (%) between OCR Markdown outputs and truth.",
    )
    parser.add_argument(
        "--table",
        nargs=2,
        metavar=("PDF_STEM", "TRUTH_PATH"),
        help="Auto-discover all *.md files under output/<PDF_STEM>/ and print a comparison table.",
    )
    parser.add_argument(
        "--output-dir",
        default="output",
        help="Root output directory used with --table (default: output).",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        metavar="PATH",
        help="Prediction and truth paths: <pred_path> <truth_path>.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.table and args.paths:
            parser.error("Use either <pred_path> <truth_path> OR --table <pdf_stem> <truth_path>.")
        if args.table:
            pdf_stem, truth_str = args.table
            results = evaluate_table(
                pdf_stem=pdf_stem,
                truth_path=Path(truth_str),
                output_dir=Path(args.output_dir),
            )
            print(format_markdown_table(results))
        elif len(args.paths) == 2:
            pred_path, truth_path = Path(args.paths[0]), Path(args.paths[1])
            result = evaluate_pair(pred_path=pred_path, truth_path=truth_path)
            print(format_markdown_table([result]))
        else:
            parser.error("Provide <pred_path> <truth_path> or --table <pdf_stem> <truth_path>.")
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
