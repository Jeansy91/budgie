"""Checks on untrusted image data. The server never decodes images.

The browser turns an upload or a fetched icon into a small PNG (see
`frontend/src/lib/payees/logoImage.ts`). The server only looks at signatures, to skip fetch
candidates that are not images, and validates the structure of the PNG it stores.
"""

import struct
import zlib

# Above what a 256×256 RGBA image without any compression needs
MAX_PNG_BYTES = 300 * 1024
MAX_SIDE = 256

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_KEPT_CHUNKS = (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND")
# colour type: (channels, allowed bit depths)
_COLOUR_TYPES = {0: (1, (1, 2, 4, 8, 16)), 2: (3, (8, 16)), 3: (1, (1, 2, 4, 8)), 4: (2, (8, 16)), 6: (4, (8, 16))}


class LogoImageError(ValueError):
    """`key` is the message key (see app/i18n.py)."""

    def __init__(self, key: str = "logos.not_png"):
        super().__init__(key)
        self.key = key


def _is_svg(data: bytes) -> bool:
    """Whether the first element is <svg>, after the XML declaration, comments and a doctype."""
    at = 3 if data.startswith(b"\xef\xbb\xbf") else 0
    while True:
        while data[at : at + 1].isspace():
            at += 1
        head = data[at : at + 9].lower()
        if head.startswith(b"<?"):
            end = b"?>"
        elif head.startswith(b"<!--"):
            end = b"-->"
        elif head == b"<!doctype":
            close = data.find(b">", at)
            subset = data.find(b"[", at, max(close, at))
            end = b"]>" if subset >= 0 else b">"
        else:
            return head[:4] == b"<svg" and (head[4:5].isspace() or head[4:5] in (b">", b"/"))
        found = data.find(end, at + 2)
        if found < 0:
            return False
        at = found + len(end)


def sniff(data: bytes) -> str:
    """The media type by signature; raises LogoImageError for anything else."""
    if data.startswith(_PNG_SIGNATURE):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"\x00\x00\x01\x00"):
        return "image/x-icon"
    if _is_svg(data):
        return "image/svg+xml"
    raise LogoImageError


def _chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    """All chunks up to IEND, which must end the file; lengths and CRCs are checked."""
    if not data.startswith(_PNG_SIGNATURE):
        raise LogoImageError
    chunks: list[tuple[bytes, bytes]] = []
    at = len(_PNG_SIGNATURE)
    while not chunks or chunks[-1][0] != b"IEND":
        if at + 12 > len(data):
            raise LogoImageError
        length = int.from_bytes(data[at : at + 4])
        end = at + 12 + length
        if end > len(data):
            raise LogoImageError
        kind, body = data[at + 4 : at + 8], data[at + 8 : end - 4]
        if zlib.crc32(kind + body) != int.from_bytes(data[end - 4 : end]):
            raise LogoImageError
        chunks.append((kind, body))
        at = end
    if at != len(data):
        raise LogoImageError
    return chunks


def _check_pixels(header: bytes, compressed: bytes) -> None:
    """The image data decompresses to exactly the size the header promises."""
    width, height, depth, colour, compression, filtering, interlace = struct.unpack(">IIBBBBB", header)
    channels, depths = _COLOUR_TYPES.get(colour, (0, ()))
    if not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE) or depth not in depths:
        raise LogoImageError
    if compression or filtering or interlace:  # browsers do not write interlaced PNGs
        raise LogoImageError
    line = 1 + (width * channels * depth + 7) // 8
    decompressor = zlib.decompressobj()
    try:
        pixels = decompressor.decompress(compressed, line * height + 1)
    except zlib.error:
        raise LogoImageError from None
    if len(pixels) != line * height or not decompressor.eof or decompressor.unused_data:
        raise LogoImageError
    if max(pixels[::line]) > 4:  # filter type of each line
        raise LogoImageError


def clean_png(data: bytes) -> bytes:
    """The given PNG (at most 256×256) without metadata; anything invalid raises LogoImageError."""
    if len(data) > MAX_PNG_BYTES:
        raise LogoImageError("logos.too_large")
    chunks = _chunks(data)
    kinds = [kind for kind, _ in chunks]
    if kinds[0] != b"IHDR" or len(chunks[0][1]) != 13 or b"IDAT" not in kinds or chunks[-1][1]:
        raise LogoImageError
    # Unknown critical chunks (upper case first letter) change how the image has to be read
    if any(kind not in _KEPT_CHUNKS and not kind[:1].islower() for kind in kinds):
        raise LogoImageError
    if any(kinds.count(kind) > 1 for kind in (b"IHDR", b"PLTE", b"tRNS")):
        raise LogoImageError
    first = kinds.index(b"IDAT")
    if any(kind != b"IDAT" for kind in kinds[first : first + kinds.count(b"IDAT")]):
        raise LogoImageError  # IDAT chunks must be consecutive
    if any(kind in (b"PLTE", b"tRNS") for kind in kinds[first:]):
        raise LogoImageError
    palette = dict(chunks).get(b"PLTE")
    if palette is not None and not (0 < len(palette) <= 768 and len(palette) % 3 == 0):
        raise LogoImageError
    if chunks[0][1][9] == 3 and palette is None:
        raise LogoImageError
    _check_pixels(chunks[0][1], b"".join(body for kind, body in chunks if kind == b"IDAT"))
    out = bytearray(_PNG_SIGNATURE)
    for kind, body in chunks:
        if kind in _KEPT_CHUNKS:
            out += len(body).to_bytes(4) + kind + body + zlib.crc32(kind + body).to_bytes(4)
    return bytes(out)
