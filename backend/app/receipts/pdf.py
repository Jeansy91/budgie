"""Text extraction from uploaded PDFs, which are untrusted input."""

from __future__ import annotations

import logging
from io import BytesIO
from typing import Any

from pypdf import PageObject, PasswordType, PdfReader
from pypdf.generic import ContentStream, DictionaryObject, IndirectObject, StreamObject

log = logging.getLogger(__name__)

MAX_PAGES = 20
MAX_TEXT_LENGTH = 100_000
# Decompressed drawing instructions of all read pages. Real receipts need a few kilobytes per page.
MAX_CONTENT_BYTES = 5_000_000
# Form XObjects nested in each other
MAX_FORM_DEPTH = 5
# Form calls (`Do`) in the whole document up to which the plain extraction is tried
MAX_FORM_CALLS = 100


class UnreadablePdf(Exception):
    """Broken, password protected or implausibly large."""


def _form_bytes(resources: object, seen: set[object], budget: int, depth: int = 0) -> int:
    """Decompressed size of the form XObjects reachable from the resources, each counted once.

    Raises UnreadablePdf as soon as the budget is exceeded or forms are nested too deeply.
    """
    if isinstance(resources, IndirectObject):
        resources = resources.get_object()
    if not isinstance(resources, DictionaryObject) or "/XObject" not in resources:
        return 0
    xobjects = resources["/XObject"].get_object()
    if not isinstance(xobjects, DictionaryObject):
        return 0
    size = 0
    for reference in xobjects.values():
        key = (reference.idnum, reference.generation) if isinstance(reference, IndirectObject) else id(reference)
        if key in seen:
            continue
        seen.add(key)
        xobject = reference.get_object()
        if xobject.get("/Subtype") != "/Form":
            continue  # images are never decompressed
        if depth >= MAX_FORM_DEPTH:
            raise UnreadablePdf("forms nested too deeply")
        size += len(xobject.get_data())
        if size <= budget:
            size += _form_bytes(xobject.get("/Resources"), seen, budget - size, depth + 1)
        if size > budget:
            raise UnreadablePdf("content too large")
    return size


def _content_bytes(page: PageObject, seen: set[object], budget: int) -> int:
    """Decompressed size of the page's drawing instructions and its forms."""
    contents = page.get_contents()
    size = 0 if contents is None else len(contents.get_data())
    if size > budget:
        raise UnreadablePdf("content too large")
    return size + _form_bytes(page.get("/Resources"), seen, budget - size)


def _few_form_calls(reader: PdfReader, pages: list[PageObject]) -> bool:
    """Whether the forms are called rarely enough to extract their text.

    The plain extraction reads a form again for every call, so nested calls are followed and
    both the number of calls and the bytes read through them are limited.
    """
    calls = size = 0

    def walk(content: ContentStream, resources: object) -> bool:
        nonlocal calls, size
        if isinstance(resources, IndirectObject):
            resources = resources.get_object()
        if not isinstance(resources, DictionaryObject) or "/XObject" not in resources:
            return True
        xobjects = resources["/XObject"].get_object()
        if not isinstance(xobjects, DictionaryObject):
            return True
        for operands, operator in content.operations:
            if operator != b"Do" or not operands or operands[0] not in xobjects:
                continue
            form = xobjects[operands[0]]
            if not isinstance(form, StreamObject) or form.get("/Subtype") != "/Form":
                continue
            calls += 1
            size += len(form.get_data())
            if calls > MAX_FORM_CALLS or size > MAX_CONTENT_BYTES:
                return False
            if not walk(ContentStream(form, reader), form.get("/Resources")):
                return False
        return True

    for page in pages:
        contents = page.get_contents()
        if contents is not None and not walk(contents, page.get("/Resources")):
            return False
    return True


def _page_texts(pages: list[PageObject], **options: Any) -> list[str]:
    """The text of each page, together at most MAX_TEXT_LENGTH characters."""
    parts: list[str] = []
    length = 0
    for page in pages:
        if length >= MAX_TEXT_LENGTH:
            break
        if page.get_contents() is None:
            continue
        parts.append((page.extract_text(**options) or "")[: MAX_TEXT_LENGTH - length])
        length += len(parts[-1])
    return parts


def _image_pixels(resources: object, seen: set[object], depth: int = 0) -> int:
    """Pixels of the images reachable from the resources, as announced; none is decompressed."""
    if isinstance(resources, IndirectObject):
        resources = resources.get_object()
    if not isinstance(resources, DictionaryObject) or "/XObject" not in resources:
        return 0
    xobjects = resources["/XObject"].get_object()
    if not isinstance(xobjects, DictionaryObject):
        return 0
    pixels = 0
    for reference in xobjects.values():
        key = (reference.idnum, reference.generation) if isinstance(reference, IndirectObject) else id(reference)
        if key in seen:
            continue
        seen.add(key)
        xobject = reference.get_object()
        if xobject.get("/Subtype") == "/Image":
            pixels += abs(int(xobject.get("/Width", 0)) * int(xobject.get("/Height", 0)))
        elif xobject.get("/Subtype") == "/Form" and depth < MAX_FORM_DEPTH:
            pixels += _image_pixels(xobject.get("/Resources"), seen, depth + 1)
    return pixels


def check_renderable(data: bytes, pages: int, max_pixels: int) -> None:
    """Raises UnreadablePdf if rendering the first pages could take far too much time or memory.

    Meant for files `extract_text` has accepted, which already limits their drawing instructions.
    """
    reader = PdfReader(BytesIO(data))
    first = [page for _, page in zip(range(pages), reader.pages, strict=False)]
    seen: set[object] = set()
    if sum(_image_pixels(page.get("/Resources"), seen) for page in first) > max_pixels:
        raise UnreadablePdf("images too large")
    if not _few_form_calls(reader, first):
        raise UnreadablePdf("too many form calls")


def extract_text(data: bytes) -> str:
    """The text layer of the first pages, one line per printed line. Empty for scans."""
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted and reader.decrypt("") == PasswordType.NOT_DECRYPTED:
            raise UnreadablePdf("password protected")
        pages: list[PageObject] = []
        content_size = 0
        seen_forms: set[object] = set()
        for number, page in enumerate(reader.pages):
            if number >= MAX_PAGES:
                break
            # Checked before the extraction, whose cost grows with these bytes
            content_size += _content_bytes(page, seen_forms, MAX_CONTENT_BYTES - content_size)
            pages.append(page)
        # Layout mode joins columns placed separately, e.g. article names and prices on eBons
        parts = _page_texts(pages, extraction_mode="layout", layout_mode_space_vertically=False)
        # It skips form XObjects, though: the plain mode reads them
        if not "".join(parts).strip() and _few_form_calls(reader, pages):
            parts = _page_texts(pages)
    except UnreadablePdf:
        raise
    except Exception as exc:  # pypdf raises many types on malformed files, including RecursionError
        log.info("Uploaded PDF could not be read: %s", type(exc).__name__)
        raise UnreadablePdf("malformed") from exc
    # PostgreSQL cannot store NUL characters
    return "\n".join(parts).replace("\x00", "")
