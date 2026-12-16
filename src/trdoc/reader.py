from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
MIN_TEXT_WORDS = 20


@dataclass
class Chunk:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class Line:
    chunks: list[Chunk] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(c.text for c in self.chunks)

    @property
    def cy(self) -> float:
        return statistics.mean(c.cy for c in self.chunks)


@dataclass
class Page:
    lines: list[Line]
    width: float
    height: float
    source: str


def read(path: str | Path, engine: str = "auto", dpi: int = 200) -> list[Page]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    if engine not in {"auto", "text", "ocr"}:
        raise ValueError(f"unknown engine {engine!r}")

    if path.suffix.lower() in IMAGE_SUFFIXES:
        if engine == "text":
            raise ValueError("images have no text layer; use engine 'ocr' or 'auto'")
        pix = pymupdf.Pixmap(str(path))
        return [_ocr_page(_to_array(pix), pix.width, pix.height)]

    pages = []
    with pymupdf.open(path) as doc:
        for page in doc:
            words = page.get_text("words")
            if engine == "text" or (engine == "auto" and len(words) >= MIN_TEXT_WORDS):
                # some PDF generators map "-" to a soft hyphen
                chunks = [Chunk(w[4].replace("\u00ad", "-"), w[0], w[1], w[2], w[3]) for w in words]
                lines = group_lines(merge_words(chunks))
                pages.append(Page(lines, page.rect.width, page.rect.height, "text"))
            else:
                pix = page.get_pixmap(dpi=dpi)
                pages.append(_ocr_page(_to_array(pix), pix.width, pix.height))
    return pages


def group_lines(chunks: list[Chunk]) -> list[Line]:
    if not chunks:
        return []
    tolerance = 0.5 * statistics.median(c.height for c in chunks)
    lines: list[Line] = []
    for chunk in sorted(chunks, key=lambda c: c.cy):
        if lines and abs(chunk.cy - lines[-1].cy) <= tolerance:
            lines[-1].chunks.append(chunk)
        else:
            lines.append(Line([chunk]))
    for line in lines:
        line.chunks.sort(key=lambda c: c.x0)
    return lines


def merge_words(words: list[Chunk]) -> list[Chunk]:
    merged = []
    for line in group_lines(words):
        current = None
        for w in line.chunks:
            if current and w.x0 - current.x1 < 0.6 * w.height:
                current = Chunk(
                    f"{current.text} {w.text}",
                    current.x0,
                    min(current.y0, w.y0),
                    w.x1,
                    max(current.y1, w.y1),
                )
            else:
                if current:
                    merged.append(current)
                current = w
        merged.append(current)
    return merged


_engine = None


def _ocr_engine():
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR

        _engine = RapidOCR(params={"Rec.lang_type": "tr", "Global.log_level": "error"})
    return _engine


def _ocr_page(image, width: int, height: int) -> Page:
    result = _ocr_engine()(image)
    chunks = []
    if result.boxes is not None:
        slope = math.tan(_skew(result.boxes))
        for box, text in zip(result.boxes, result.txts):
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            # undo page skew so rows stay on one line across the page
            shift = slope * (min(xs) + max(xs)) / 2
            chunks.append(Chunk(text.strip(), min(xs), min(ys) - shift, max(xs), max(ys) - shift))
    return Page(group_lines([c for c in chunks if c.text]), width, height, "ocr")


def _skew(boxes) -> float:
    angles = []
    for box in boxes:
        (x0, y0), (x1, y1) = box[0], box[1]
        w = x1 - x0
        h = abs(box[3][1] - box[0][1])
        if w > 4 * h > 0:
            angles.append(math.atan2(y1 - y0, w))
    return statistics.median(angles) if angles else 0.0


def _to_array(pix):
    import numpy as np

    if pix.alpha:
        pix = pymupdf.Pixmap(pix, 0)
    if pix.n == 1:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
