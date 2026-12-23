"""Reads receipt photos and scanned PDFs locally with RapidOCR (models bundled in the package).

The result is plain text with one line per printed line, as `parse.parse` expects it.
Files are untrusted: the pixel count is checked before decoding, pages and sizes are
limited, and only one file is read at a time.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from dataclasses import dataclass
from io import BytesIO
from statistics import median
from typing import TYPE_CHECKING, Any

from PIL import Image, ImageOps

from . import pdf

if TYPE_CHECKING:
    from rapidocr import RapidOCR

log = logging.getLogger(__name__)

# The official onnxruntime builds send usage data to Microsoft and store a device ID unless this is
# set before the library is loaded. Receipts must not cause any network traffic.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"

# Larger images are refused before they are decoded
MAX_PIXELS = 100_000_000
# Pillow's own guard against decompression bombs, aligned with ours (it raises at twice the value)
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

# Working size. Ordinary photos are shrunk to LONG_SIDE; long receipts keep their width
# (up to TALL_WIDTH) and are read in overlapping tiles.
LONG_SIDE = 2000
TALL_RATIO = 2.2
TALL_WIDTH = 1280
TALL_LENGTH = 10_000
TILE = 2000
OVERLAP = 300

MIN_SCORE = 0.5
MAX_THREADS = 4
# Fewer recognized characters than this: the image may be lying on its side
FEW_CHARACTERS = 8
MAX_PDF_PAGES = 5
# Resolution at which PDF pages are rendered, unless the working size is smaller
PDF_DPI = 200

_AMOUNT = re.compile(r"-?\d{1,6}[.,]\d{2}(?:-|€|EUR)?")

_lock = threading.Lock()
_engine: RapidOCR | None = None


class OcrError(Exception):
    """The file could not be decoded, or the engine failed."""


Point = tuple[float, float]


@dataclass
class Box:
    """A recognized piece of text; corners clockwise from the top left of the text."""

    points: tuple[Point, Point, Point, Point]
    text: str
    score: float = 1.0

    @property
    def x0(self) -> float:
        return min(p[0] for p in self.points)

    @property
    def x1(self) -> float:
        return max(p[0] for p in self.points)

    @property
    def width(self) -> float:
        return (_distance(self.points[0], self.points[1]) + _distance(self.points[3], self.points[2])) / 2

    @property
    def height(self) -> float:
        return (_distance(self.points[0], self.points[3]) + _distance(self.points[1], self.points[2])) / 2

    @property
    def cx(self) -> float:
        return sum(p[0] for p in self.points) / 4

    @property
    def cy(self) -> float:
        return sum(p[1] for p in self.points) / 4

    @property
    def slope(self) -> float:
        """Rise per pixel of the text direction, from the top and bottom edges."""
        a, b, c, d = self.points
        run = (b[0] - a[0]) + (c[0] - d[0])
        return ((b[1] - a[1]) + (c[1] - d[1])) / run if run else 0.0


def _distance(a: Point, b: Point) -> float:
    return float(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)


# --- Line grouping ----------------------------------------------------------------------------


def _slope_near(wide: list[Box], y: float, default: float) -> float:
    """The text direction around a height, so that perspective and curled paper are followed."""
    if not wide:
        return default
    return median(b.slope for b in sorted(wide, key=lambda b: abs(b.cy - y))[:7])


def group_lines(boxes: list[Box]) -> list[str]:
    """Joins the boxes that belong to one printed line, top to bottom and left to right."""
    if not boxes:
        return []
    wide = [b for b in boxes if b.width > 3 * b.height]
    overall = median(b.slope for b in wide) if wide else 0.0
    height = median(b.height for b in boxes)
    lines: list[list[Box]] = []
    for box in sorted(boxes, key=lambda b: (b.x0, b.cy)):
        best: list[Box] | None = None
        error = 0.6 * height
        for line in lines:
            last = line[-1]
            # Only continues to the right, apart from slightly overlapping boxes
            if box.cx < last.x1 - 0.3 * height:
                continue
            slope = _slope_near(wide, (last.cy + box.cy) / 2, overall)
            off = abs(box.cy - (last.cy + slope * (box.cx - last.cx)))
            if off < error:
                best, error = line, off
        if best is None:
            lines.append([box])
        else:
            best.append(box)
    lines.sort(key=lambda line: line[0].cy - _slope_near(wide, line[0].cy, overall) * line[0].cx)
    return [" ".join(b.text for b in line) for line in lines]


def _upside_down(lines: list[str]) -> bool:
    """Prices end a line. If they mostly start one, the image is upside down."""
    starts = ends = 0
    for line in lines:
        words = [w for w in line.split() if w.upper() not in ("A", "B", "C", "D", "EUR", "€", "*")]
        if len(words) < 2:
            continue
        starts += _AMOUNT.fullmatch(words[0]) is not None
        ends += _AMOUNT.fullmatch(words[-1]) is not None
    return starts > 2 and starts > 2 * ends


def _turn_over(boxes: list[Box], width: int, height: int) -> list[Box]:
    def turned(p: Point) -> Point:
        return width - p[0], height - p[1]

    return [
        Box((turned(c), turned(d), turned(a), turned(b)), box.text, box.score)
        for box in boxes
        for a, b, c, d in [box.points]
    ]


# --- Engine -----------------------------------------------------------------------------------


def _get_engine() -> RapidOCR:
    """One engine per process, created on first use (it takes a few hundred MB)."""
    global _engine
    if _engine is None:
        import cv2
        from rapidocr import RapidOCR

        threads = min(MAX_THREADS, os.cpu_count() or 1)
        cv2.setNumThreads(threads)
        _engine = RapidOCR(
            params={
                "Global.log_level": "critical",
                "Global.text_score": MIN_SCORE,
                "EngineConfig.onnxruntime.intra_op_num_threads": threads,
                "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            }
        )
    return _engine


def _recognize(pixels: Any) -> list[Box]:
    """The text boxes of one BGR image."""
    result: Any = _get_engine()(pixels)
    texts = getattr(result, "txts", None)
    if not texts:
        return []
    boxes = []
    for points, text, score in zip(result.boxes, texts, result.scores, strict=True):
        a, b, c, d = ((float(x), float(y)) for x, y in points)
        if score >= MIN_SCORE and text.strip():
            boxes.append(Box((a, b, c, d), text.strip(), float(score)))
    return boxes


def _tiles(height: int) -> list[int]:
    """Top edges of overlapping tiles that cover the height."""
    if height <= TILE:
        return [0]
    return [*range(0, height - TILE, TILE - OVERLAP), height - TILE]


def _same(a: Box, b: Box) -> bool:
    overlap = min(a.x1, b.x1) - max(a.x0, b.x0)
    return abs(a.cy - b.cy) < 0.5 * min(a.height, b.height) and overlap > 0.5 * min(a.x1 - a.x0, b.x1 - b.x0)


def _detect(pixels: Any) -> list[Box]:
    """Like `_recognize`, but tall images are read in tiles so that small text survives."""
    height = pixels.shape[0]
    found: list[Box] = []
    for top in _tiles(height):
        bottom = min(top + TILE, height)
        earlier = len(found)
        for box in _recognize(pixels[top:bottom]):
            ys = [p[1] for p in box.points]
            # Cut off at an inner edge: the neighbouring tile has the whole box
            if (top > 0 and min(ys) < 3) or (bottom < height and max(ys) > bottom - top - 3):
                continue
            a, b, c, d = ((x, y + top) for x, y in box.points)
            moved = Box((a, b, c, d), box.text, box.score)
            twin = next((i for i in range(earlier) if _same(found[i], moved)), None)
            if twin is None:
                found.append(moved)
            elif len(moved.text) > len(found[twin].text):
                found[twin] = moved
    return found


def _sideways(boxes: list[Box]) -> bool:
    words = [b for b in boxes if len(b.text) > 2]
    return bool(words) and sum(b.height > 1.5 * b.width for b in words) > len(words) / 2


def _characters(boxes: list[Box]) -> float:
    """How much was read, weighted by confidence."""
    return sum(len(b.text) * b.score for b in boxes)


def _image_lines(image: Image.Image) -> list[str]:
    """Reads an upright RGB image, turning it if the text runs sideways or upside down."""
    import numpy as np

    pixels = np.ascontiguousarray(np.asarray(image)[:, :, ::-1])  # RGB to BGR
    height, width = pixels.shape[:2]
    # A long receipt lying on its side
    if width > TILE and width > TALL_RATIO * height:
        pixels = np.ascontiguousarray(np.rot90(pixels))
    boxes = _detect(pixels)
    if _sideways(boxes) or sum(len(b.text) for b in boxes) < FEW_CHARACTERS:
        turned = np.ascontiguousarray(np.rot90(pixels))
        other = _detect(turned)
        if not _sideways(other) and (_sideways(boxes) or _characters(other) > _characters(boxes)):
            boxes, pixels = other, turned
    lines = group_lines(boxes)
    if _upside_down(lines):
        height, width = pixels.shape[:2]
        lines = group_lines(_turn_over(boxes, width, height))
    return lines


# --- Decoding ---------------------------------------------------------------------------------


def _scale(width: float, height: float) -> float:
    """Factor from a size to the working size (may be above 1)."""
    short, long = sorted((width, height))
    if long > TALL_RATIO * short:
        return min(TALL_WIDTH / short, TALL_LENGTH / long)
    return LONG_SIDE / long


def _load(data: bytes) -> Image.Image:
    """The upright RGB image at working size."""
    image: Image.Image = Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP"))
    width, height = image.size  # from the header, nothing is decoded yet
    if width * height > MAX_PIXELS:
        raise OcrError("image too large")
    scale = min(1.0, _scale(width, height))
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    image.draft("RGB", size)  # JPEG only: decode at a reduced size right away
    if image.has_transparency_data:
        rgba = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
    image = image.convert("RGB")
    if scale < 1:
        image = image.resize(size, Image.Resampling.LANCZOS, reducing_gap=2.0)
    ImageOps.exif_transpose(image, in_place=True)
    return image


def read_image(data: bytes) -> str:
    """The text of a photo, one line per printed line. Empty if nothing was found."""
    try:
        with _lock:
            return "\n".join(_image_lines(_load(data)))[: pdf.MAX_TEXT_LENGTH]
    except OcrError:
        raise
    except Exception as exc:  # Pillow and the engine raise many types, including MemoryError
        raise OcrError(type(exc).__name__) from exc


def read_pdf(data: bytes) -> str:
    """The text of the first pages of a PDF without a text layer."""
    try:
        import pypdfium2

        pdf.check_renderable(data, MAX_PDF_PAGES, MAX_PIXELS)
        lines: list[str] = []
        length = 0
        with _lock:  # PDFium is not thread safe
            document = pypdfium2.PdfDocument(data)
            try:
                for number in range(min(len(document), MAX_PDF_PAGES)):
                    if length >= pdf.MAX_TEXT_LENGTH:
                        break
                    page = document[number]
                    width, height = page.get_size()
                    scale = min(PDF_DPI / 72, _scale(width, height))
                    found = _image_lines(page.render(scale=scale).to_pil().convert("RGB"))
                    lines += found
                    length += sum(map(len, found))
            finally:
                document.close()
        return "\n".join(lines)[: pdf.MAX_TEXT_LENGTH].replace("\x00", "")
    except OcrError:
        raise
    except Exception as exc:
        raise OcrError(type(exc).__name__) from exc
