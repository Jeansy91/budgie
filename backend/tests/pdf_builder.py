"""Tiny hand-written PDFs for tests (Helvetica, WinAnsi), so no binary fixtures are needed."""

from __future__ import annotations


def _escape(text: str) -> bytes:
    return text.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def document(*contents: bytes) -> bytes:
    """A PDF with one page per content stream."""
    pages = len(contents)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(pages)).encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, pages),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for i, content in enumerate(contents):
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 800] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (5 + 2 * i)
        )
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content))
    return assemble(objects)


def assemble(objects: list[bytes]) -> bytes:
    """The file for the numbered objects; object 1 is the catalog."""
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


def page(lines: list[str]) -> bytes:
    """One Tj per line."""
    content = b"BT /F1 9 Tf 20 780 Td"
    for line in lines:
        content += b" (%s) Tj 0 -12 Td" % _escape(line)
    return content + b" ET"


def text_pdf(lines: list[str]) -> bytes:
    return document(page(lines))


def columns_pdf(rows: list[tuple[str, str]]) -> bytes:
    """Names on the left, prices placed separately on the right, as eBons do: first all names, then all prices."""
    content = b""
    for x, column in ((20, 0), (220, 1)):
        content += b"BT /F1 9 Tf %d 780 Td" % x
        for row in rows:
            content += b" (%s) Tj 0 -12 Td" % _escape(row[column])
        content += b" ET "
    return document(content)
