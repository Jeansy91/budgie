"""Turns untrusted image data (uploads and fetched website icons) into a small, clean PNG."""

import warnings
from io import BytesIO

from PIL import Image, ImageOps

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_SIDE = 4096
TARGET_SIDE = 128
FORMATS = ["PNG", "JPEG", "WEBP", "GIF", "ICO"]

# Pillow raises above twice this value, i.e. above MAX_SIDE², also for the images embedded in an
# ICO file, which are decoded while the file is opened (before their size can be checked here)
Image.MAX_IMAGE_PIXELS = MAX_SIDE * MAX_SIDE // 2


class LogoImageError(ValueError):
    """`key` is the message key (see app/i18n.py)."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def _looks_like_svg(data: bytes) -> bool:
    head = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    return head.startswith(b"<svg") or (head.startswith((b"<?xml", b"<!--", b"<!doctype svg")) and b"<svg" in head)


def process(data: bytes) -> bytes:
    """A PNG (RGBA, at most 128×128, without metadata) made from the given image."""
    if len(data) > MAX_IMAGE_BYTES:
        raise LogoImageError("logos.too_large")
    if _looks_like_svg(data):
        raise LogoImageError("logos.svg_not_supported")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            # Opening only reads the header (except for ICO); of animations the first frame is used
            with Image.open(BytesIO(data), formats=FORMATS) as source:
                if max(source.size) > MAX_SIDE:
                    raise LogoImageError("logos.dimensions")
                source.load()
                image = ImageOps.exif_transpose(source).convert("RGBA")
        image.thumbnail((TARGET_SIDE, TARGET_SIDE), Image.Resampling.LANCZOS)  # never upscales
        image.info = {}  # no EXIF, colour profile or text chunks in the result
        out = BytesIO()
        image.save(out, format="PNG")
    except LogoImageError:
        raise
    except Image.DecompressionBombError:
        raise LogoImageError("logos.dimensions") from None
    except Exception:  # Pillow raises many different errors for broken files
        raise LogoImageError("logos.unsupported_image") from None
    return out.getvalue()
