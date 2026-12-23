"""Receipt photos drawn with Pillow for tests. Its default font has no umlauts, so the texts avoid them."""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

PAPER = (245, 245, 245)
TABLE = (95, 110, 120)


def receipt(rows: list[tuple[str, str]], *, tilt: float = 0, width: int = 900) -> Image.Image:
    """Names on the left, prices on the right, on a table, optionally turned by a few degrees."""
    font = ImageFont.load_default(34)
    paper = Image.new("RGB", (width, (len(rows) + 2) * 52), PAPER)
    draw = ImageDraw.Draw(paper)
    for number, (name, price) in enumerate(rows):
        y = 40 + number * 52
        draw.text((50, y), name, font=font, fill="black")
        draw.text((width - 50 - draw.textlength(price, font=font), y), price, font=font, fill="black")
    photo = Image.new("RGB", (width + 200, paper.height + 200), TABLE)
    photo.paste(paper, (100, 100))
    return photo.rotate(tilt, resample=Image.Resampling.BICUBIC, fillcolor=TABLE)


def encode(image: Image.Image, kind: str = "JPEG", **options: object) -> bytes:
    out = BytesIO()
    image.save(out, kind, **options)
    return out.getvalue()
