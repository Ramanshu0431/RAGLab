"""PDF page rendering to PNG images with tall-page vertical strip slicing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

DEFAULT_DPI = 200
TALL_PAGE_RATIO = 2.2
STRIP_MAX_HEIGHT_RATIO = 1.6
STRIP_OVERLAP_RATIO = 0.08


@dataclass(frozen=True)
class RenderedStrip:
    """A single rendered PNG image (whole page or vertical strip of a tall page)."""

    page_num: int
    strip_index: int
    total_strips: int
    png_bytes: bytes
    width: int
    height: int

    @property
    def filename(self) -> str:
        if self.total_strips == 1:
            return f"page_{self.page_num:03d}.png"
        return f"page_{self.page_num:03d}_strip_{self.strip_index + 1:02d}.png"


def compute_strip_ranges(
    width: float,
    height: float,
    tall_ratio: float = TALL_PAGE_RATIO,
    max_strip_ratio: float = STRIP_MAX_HEIGHT_RATIO,
    overlap_ratio: float = STRIP_OVERLAP_RATIO,
) -> list[tuple[float, float]]:
    """Compute vertical (y0, y1) clip ranges for a page in PDF points.

    If ``height <= tall_ratio * width``, returns a single full-page range.
    Otherwise, slices the page into overlapping vertical strips so OCR/vision
    models receive readable aspect ratios without losing boundary lines.
    """
    if width <= 0 or height <= 0:
        raise ValueError(f"Page dimensions must be positive, got width={width}, height={height}")
    if not (0.0 <= overlap_ratio < 0.5):
        raise ValueError(f"overlap_ratio must be in [0, 0.5), got {overlap_ratio}")

    if height <= tall_ratio * width:
        return [(0.0, height)]

    strip_height = min(height, width * max_strip_ratio)
    overlap = strip_height * overlap_ratio
    step = strip_height - overlap

    ranges: list[tuple[float, float]] = []
    y0 = 0.0
    while y0 < height:
        y1 = min(y0 + strip_height, height)
        if ranges and (y1 - y0) < strip_height * 0.25:
            # Merge a tiny trailing sliver into the previous strip.
            prev_y0, _ = ranges[-1]
            ranges[-1] = (prev_y0, height)
            break
        ranges.append((y0, y1))
        if y1 >= height:
            break
        y0 += step

    return ranges


def render_page_to_strips(
    page,
    page_num: int,
    dpi: int = DEFAULT_DPI,
    tall_ratio: float = TALL_PAGE_RATIO,
    max_strip_ratio: float = STRIP_MAX_HEIGHT_RATIO,
    overlap_ratio: float = STRIP_OVERLAP_RATIO,
) -> list[RenderedStrip]:
    """Render a single PyMuPDF page into one or more PNG strips."""
    import fitz

    rect = page.rect
    ranges = compute_strip_ranges(
        width=rect.width,
        height=rect.height,
        tall_ratio=tall_ratio,
        max_strip_ratio=max_strip_ratio,
        overlap_ratio=overlap_ratio,
    )
    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)
    total = len(ranges)

    strips: list[RenderedStrip] = []
    for idx, (y0, y1) in enumerate(ranges):
        clip = fitz.Rect(rect.x0, rect.y0 + y0, rect.x1, rect.y0 + y1)
        pix = page.get_pixmap(matrix=matrix, clip=clip, alpha=False)
        strips.append(
            RenderedStrip(
                page_num=page_num,
                strip_index=idx,
                total_strips=total,
                png_bytes=pix.tobytes("png"),
                width=pix.width,
                height=pix.height,
            )
        )
    return strips


def render_pdf_pages(
    pdf_path: str | Path,
    pages: Iterable[int],
    dpi: int = DEFAULT_DPI,
    tall_ratio: float = TALL_PAGE_RATIO,
    max_strip_ratio: float = STRIP_MAX_HEIGHT_RATIO,
    overlap_ratio: float = STRIP_OVERLAP_RATIO,
) -> list[RenderedStrip]:
    """Render selected 1-indexed pages from a PDF into PNG strips."""
    import fitz

    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")

    page_list = list(pages)
    if not page_list:
        raise ValueError("At least one page number must be provided.")

    all_strips: list[RenderedStrip] = []
    with fitz.open(path) as doc:
        num_pages = len(doc)
        for page_num in page_list:
            if page_num < 1 or page_num > num_pages:
                raise ValueError(
                    f"Page {page_num} is out of range for '{path.name}' (1..{num_pages})."
                )
            page = doc[page_num - 1]
            all_strips.extend(
                render_page_to_strips(
                    page=page,
                    page_num=page_num,
                    dpi=dpi,
                    tall_ratio=tall_ratio,
                    max_strip_ratio=max_strip_ratio,
                    overlap_ratio=overlap_ratio,
                )
            )
    return all_strips


def save_strips(strips: Iterable[RenderedStrip], out_dir: str | Path) -> list[Path]:
    """Persist rendered PNG strips to disk (useful for debugging)."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for strip in strips:
        dest = target / strip.filename
        dest.write_bytes(strip.png_bytes)
        written.append(dest)
    return written
