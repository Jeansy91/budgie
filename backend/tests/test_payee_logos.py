"""Own payee logos: normalization, image checks, the guarded icon fetch and the API.

Nothing here touches the network: the fetch gets a fake resolver and a mock transport.
"""

import asyncio
import base64
import gzip
import json
import struct
import time
import zlib

import httpx
import pytest

from app.db import SessionLocal
from app.logos import fetch, images
from app.logos.normalize import normalize
from app.models import Household, PayeeLogo, User
from app.security import hash_password

from .conftest import DATA

EN = {"Accept-Language": "en"}
PUBLIC_IP = "93.184.216.34"
OTHER_IP = "203.0.114.7"

CASES = json.loads((DATA / "normalize_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("name", "expected"), CASES)
def test_normalize_like_the_frontend(name, expected):
    assert normalize(name) == expected


# --- Images ---------------------------------------------------------------


SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def header(width=4, height=4, depth=8, colour=2, compression=0, filtering=0, interlace=0) -> bytes:
    fields = (width, height, depth, colour, compression, filtering, interlace)
    return png_chunk(b"IHDR", struct.pack(">IIBBBBB", *fields))


def pixels(width=4, height=4, color=(200, 30, 30)) -> bytes:
    return (b"\x00" + bytes(color) * width) * height


def idat(raw: bytes) -> bytes:
    return png_chunk(b"IDAT", zlib.compress(raw))


END = png_chunk(b"IEND", b"")


def picture(width=4, height=4, color=(200, 30, 30), extra: bytes = b"") -> bytes:
    return SIGNATURE + header(width, height) + extra + idat(pixels(width, height, color)) + END


# --- Images ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "media_type"),
    [
        (picture(), "image/png"),
        (b"\xff\xd8\xff\xe0rest", "image/jpeg"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"),
        (b"GIF89a...", "image/gif"),
        (b"\x00\x00\x01\x00\x01\x00", "image/x-icon"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "image/svg+xml"),
        (b'\xef\xbb\xbf<?xml version="1.0"?>\n<!-- a --> <!DOCTYPE svg [<!ENTITY a "b">]>\n<SVG\n>', "image/svg+xml"),
    ],
)
def test_sniff(data, media_type):
    assert images.sniff(data) == media_type


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"<!DOCTYPE html><html><svg></svg></html>",
        b"<!-- page --><html><body><svg/></body></html>",
        b"<?xml version='1.0'?><rss/>",
        b"<!-- never closed <svg>",
        b"<svgfoo>",
        b"Not found",
        b"BM\x00\x00",
    ],
)
def test_sniff_rejects_everything_else(data):
    with pytest.raises(images.LogoImageError):
        images.sniff(data)


def test_clean_png_keeps_the_image_and_drops_metadata():
    extra = png_chunk(b"tEXt", b"Comment\x00secret") + png_chunk(b"eXIf", b"secret")
    assert images.clean_png(picture(extra=extra)) == picture()
    assert images.clean_png(picture(256, 256)) == picture(256, 256)


def test_clean_png_accepts_a_palette_image():
    data = SIGNATURE + header(colour=3) + png_chunk(b"PLTE", b"\x01\x02\x03") + png_chunk(b"tRNS", b"\x80")
    data += idat(pixels(color=(0,))) + END
    assert images.clean_png(data) == data


RAW = pixels()
BODY = header() + idat(RAW)


@pytest.mark.parametrize(
    "data",
    [
        b"definitely not an image",
        b"<svg/>",
        SIGNATURE,
        picture()[:-1],
        picture() + b"<script>",
        picture() + picture(),
        SIGNATURE + BODY,  # no IEND
        SIGNATURE + header() + END,  # no IDAT
        SIGNATURE + idat(RAW) + header() + END,  # IHDR not first
        SIGNATURE + header() + BODY + END,  # two headers
        SIGNATURE + BODY + png_chunk(b"IEND", b"x"),
        SIGNATURE + header() + idat(RAW)[:-1] + b"\x00" + END,  # wrong CRC
        SIGNATURE + header() + struct.pack(">I", 2**31) + b"IDAT" + END,  # wrong length
        picture(257, 4),
        picture(4, 257),
        SIGNATURE + header(width=0) + idat(b"\x00" * 4) + END,
        SIGNATURE + header(depth=4) + idat(RAW) + END,
        SIGNATURE + header(colour=5) + idat(RAW) + END,
        SIGNATURE + header(interlace=1) + idat(RAW) + END,
        SIGNATURE + header(colour=3) + idat(pixels(color=(0,))) + END,  # no palette
        SIGNATURE + header() + png_chunk(b"ABCD", b"") + idat(RAW) + END,  # unknown critical chunk
        SIGNATURE + header() + idat(RAW) + png_chunk(b"teXt", b"") + idat(b"") + END,
        SIGNATURE + header() + png_chunk(b"IDAT", b"garbage") + END,
        SIGNATURE + header() + idat(RAW[:-1]) + END,
        SIGNATURE + header() + idat(RAW + b"\x00" * 10_000_000) + END,  # bomb
        SIGNATURE + header() + idat(b"\x05" + RAW[1:]) + END,  # unknown filter
    ],
)
def test_clean_png_is_strict(data):
    with pytest.raises(images.LogoImageError) as exc:
        images.clean_png(data)
    assert exc.value.key == "logos.not_png"


def test_clean_png_size_limit():
    with pytest.raises(images.LogoImageError) as exc:
        images.clean_png(picture(extra=png_chunk(b"tEXt", b"x" * images.MAX_PNG_BYTES)))
    assert exc.value.key == "logos.too_large"


# --- Fetching ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "host", "path"),
    [
        ("example.com", "example.com", "/"),
        ("  WWW.Example.COM.  ", "www.example.com", "/"),
        ("https://example.com:443/shop?x=1#top", "example.com", "/shop?x=1"),
        ("bäcker.example", "xn--bcker-gra.example", "/"),
    ],
)
def test_parse_website(value, host, path):
    assert fetch.parse_website(value) == fetch.Target(host, path)


@pytest.mark.parametrize(
    "value",
    [
        "http://example.com",
        "ftp://example.com",
        "file:///etc/passwd",
        "https://user:secret@example.com",
        "https://@example.com",
        "example.com:8443",
        "https://example.com:80",
        "https://example.com:x",
        "localhost",
        "router",
        "127.0.0.1",
        "127.1",
        "0x7f.0x0.0x0.0x1",
        "https://[::1]/",
        "https://[2606:4700::1111]/",
        "exa mple.com",
        "example.com\\@evil.example",
        "%31.example",
        "a" * 64 + ".com",
        "example.com/" + "a" * 2000,
        "",
    ],
)
def test_invalid_websites(value):
    with pytest.raises(fetch.InvalidAddress):
        fetch.parse_website(value)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.5",
        "172.16.1.1",
        "192.168.178.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",  # noqa: S104
        "224.0.0.1",
        "240.0.0.1",
        "::1",
        "::",
        "fe80::1",
        "fe80::1%eth0",
        "fec0::1",
        "fd00::1",
        "ff02::1",
        "::ffff:192.168.1.1",
        "::ffff:127.0.0.1",
        "::192.168.1.1",
        "64:ff9b::192.168.1.1",
        "64:ff9b:1::1",
        "2002:c0a8:101::1",
        "2001:0:4136:e378:8000:63bf:3fff:fdd2",
    ],
)
def test_private_addresses(address):
    assert not fetch.is_public(address)


@pytest.mark.parametrize("address", [PUBLIC_IP, "2606:4700::1111", "64:ff9b::93.184.216.34"])
def test_public_addresses(address):
    assert fetch.is_public(address)


class Body(httpx.AsyncByteStream):
    def __init__(self, data: bytes):
        self.data = data

    async def __aiter__(self):
        for start in range(0, len(self.data), 1000):
            yield self.data[start : start + 1000]


def reply(data: bytes = b"", status: int = 200, **headers) -> httpx.Response:
    return httpx.Response(status, headers={k.replace("_", "-"): v for k, v in headers.items()}, stream=Body(data))


def redirect(location: str) -> httpx.Response:
    return reply(status=302, location=location)


class Web:
    """A fake internet: `pages` maps URLs to responses, `dns` maps names to addresses."""

    def __init__(self, pages: dict, dns: dict | None = None):
        self.pages = pages
        self.dns = dns or {}
        self.requests: list[httpx.Request] = []

    async def resolve(self, host: str) -> list[str]:
        answer = self.dns.get(host, [PUBLIC_IP])
        if not answer:
            raise OSError("unknown host")
        return answer

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = f"https://{request.headers['host']}{request.url.raw_path.decode()}"
        response = self.pages.get(url)
        return response() if response else reply(status=404)

    def urls(self) -> list[str]:
        return [f"{r.headers['host']}{r.url.raw_path.decode()}" for r in self.requests]

    def fetch(self, website: str = "shop.example") -> fetch.Icon:
        return asyncio.run(fetch.fetch_icon(website, resolver=self.resolve, transport=httpx.MockTransport(self.handle)))


ICON = picture(256, 256)
SVG = b"<svg xmlns='http://www.w3.org/2000/svg'/>"
ICO = b"\x00\x00\x01\x00\x01\x00rest"


def html(head: str):
    return lambda: reply(f"<html><head>{head}</head></html>".encode())


def icon():
    return reply(ICON)


def test_fetches_the_best_icon_from_the_checked_address():
    web = Web(
        {
            "https://shop.example/": html(
                '<link rel="shortcut icon" href="/small.ico" sizes="16x16">'
                '<link rel="icon" type="image/svg+xml" href="/logo.svg">'
                '<link rel="icon" href="/big.png" sizes="192x192">'
                '<link rel="apple-touch-icon" href="/touch.png?v=2">'
                '<link rel="apple-touch-icon" sizes="512x512" href="data:image/png;base64,AAAA">'
            ),
            "https://shop.example/touch.png?v=2": icon,
        }
    )
    result = web.fetch()
    assert result.source_host == "shop.example"
    assert (result.data, result.media_type) == (ICON, "image/png")
    assert web.urls() == ["shop.example/", "shop.example/touch.png?v=2"]
    for request in web.requests:
        assert request.url.host == PUBLIC_IP
        assert request.headers["host"] == "shop.example"
        assert request.extensions["sni_hostname"] == "shop.example"
        assert request.headers["user-agent"] == "Budgie"
        assert request.headers["accept-encoding"] == "identity"
        assert "cookie" not in request.headers


def test_resolves_again_for_every_request_and_uses_that_address():
    """DNS rebinding: a later private answer is rejected, not connected to."""
    answers = iter([[PUBLIC_IP], ["192.168.1.1"], ["192.168.1.1"], ["192.168.1.1"]])
    web = Web({"https://shop.example/": html('<link rel="icon" href="/a.png">'), "https://shop.example/a.png": icon})

    async def rebinding(host):
        return next(answers)

    web.resolve = rebinding
    with pytest.raises(fetch.NoIcon):
        web.fetch()
    assert [r.url.host for r in web.requests] == [PUBLIC_IP]


def test_ranks_svg_after_large_icons_and_before_small_ones():
    page = fetch.Target("shop.example")
    links = (
        b'<link rel="icon" href="/small.png" sizes="32x32"><link rel="icon" href="/logo.svg">'
        b'<link rel="icon" href="/big.png" sizes="96x96"><link rel="apple-touch-icon" href="/touch.png">'
    )
    names = [url.rsplit("/", 1)[1] for url in fetch.icon_urls(links, page)]
    assert names == ["touch.png", "big.png", "logo.svg", "small.png"]


def test_small_apple_icons_do_not_beat_larger_icons():
    page = fetch.Target("shop.example")
    links = (
        b'<link rel="icon" href="/favicon.png" sizes="32x32">'
        b'<link rel="apple-touch-icon" href="/touch57.png" sizes="57x57"><link rel="icon" href="/logo.svg">'
        b'<link rel="icon" href="/big.png" sizes="192x192">'
        b'<link rel="apple-touch-icon" href="/touch120.png" sizes="120x120">'
    )
    names = [url.rsplit("/", 1)[1] for url in fetch.icon_urls(links, page)]
    assert names == ["touch120.png", "big.png", "logo.svg", "touch57.png", "favicon.png"]


def test_skips_error_pages_and_returns_svg():
    web = Web(
        {
            "https://shop.example/": html('<link rel="apple-touch-icon" href="/a.png"><link rel="icon" href="/i.svg">'),
            "https://shop.example/a.png": lambda: reply(b"<html>not found</html>"),
            "https://shop.example/i.svg": lambda: reply(SVG),
        }
    )
    result = web.fetch()
    assert (result.data, result.media_type) == (SVG, "image/svg+xml")


def test_base_href_and_cdn_host():
    web = Web(
        {
            "https://shop.example/": html('<base href="https://cdn.example/assets/"><link rel="icon" href="i.png">'),
            "https://cdn.example/assets/i.png": icon,
        },
        dns={"cdn.example": [OTHER_IP]},
    )
    result = web.fetch()
    assert result.source_host == "shop.example"
    assert web.requests[-1].url.host == OTHER_IP
    assert web.requests[-1].headers["host"] == "cdn.example"


def test_follows_redirects_and_reports_the_final_host():
    web = Web(
        {
            "https://shop.example/": lambda: redirect("https://www.shop.example/de/"),
            "https://www.shop.example/de/": html('<link rel="icon" href="i.png">'),
            "https://www.shop.example/de/i.png": icon,
        }
    )
    result = web.fetch()
    assert result.source_host == "www.shop.example"


@pytest.mark.parametrize(
    ("location", "answer"),
    [
        ("https://internal.example/", ["10.0.0.1"]),
        ("https://internal.example/", [PUBLIC_IP, "192.168.1.1"]),
        ("https://internal.example/", ["::ffff:10.0.0.1"]),
        ("http://internal.example/", [PUBLIC_IP]),
        ("https://internal.example:8443/", [PUBLIC_IP]),
        ("https://192.168.1.1/", [PUBLIC_IP]),
    ],
)
def test_redirects_to_forbidden_places_are_not_followed(location, answer):
    web = Web({"https://shop.example/": lambda: redirect(location)}, dns={"internal.example": answer})
    with pytest.raises(fetch.NoIcon):
        web.fetch()
    assert {r.headers["host"] for r in web.requests} == {"shop.example"}


@pytest.mark.parametrize("answer", [["10.0.0.1"], [PUBLIC_IP, "127.0.0.1"], ["::1"], []])
def test_any_private_or_unknown_address_blocks_the_host(answer):
    web = Web({}, dns={"shop.example": answer})
    with pytest.raises(fetch.NoIcon):
        web.fetch()
    assert web.requests == []


def test_private_icon_url_is_not_requested():
    web = Web(
        {"https://shop.example/": html('<link rel="icon" href="https://nas.example/i.png">')},
        dns={"nas.example": ["192.168.1.2"]},
    )
    with pytest.raises(fetch.NoIcon):
        web.fetch()
    assert all(r.headers["host"] == "shop.example" for r in web.requests)


def test_falls_back_to_well_known_paths_when_the_page_fails():
    web = Web(
        {
            "https://shop.example/": lambda: reply(status=403),
            "https://shop.example/favicon.ico": lambda: reply(ICO),
        }
    )
    result = web.fetch()
    assert result.media_type == "image/x-icon"
    assert web.urls() == ["shop.example/", "shop.example/apple-touch-icon.png", "shop.example/favicon.ico"]


def test_tries_only_a_few_candidates():
    links = "".join(f'<link rel="icon" href="/{n}.png">' for n in range(20))
    web = Web({"https://shop.example/": html(links)})
    with pytest.raises(fetch.NoIcon):
        web.fetch()
    assert len(web.requests) == 1 + fetch.MAX_CANDIDATES


def test_stops_after_too_many_redirects():
    web = Web(
        {
            f"https://shop.example{path}": lambda: redirect("/loop")
            for path in ["/", "/loop", "/apple-touch-icon.png", "/favicon.ico"]
        }
    )
    with pytest.raises(fetch.NoIcon):
        web.fetch()
    assert len(web.requests) == 3 * (fetch.MAX_REDIRECTS + 1)


def test_size_limits():
    bomb = gzip.compress(b"\x00" * (fetch.MAX_ICON_BYTES * 4))
    web = Web(
        {
            # Only the start of a huge page is read: the link behind the limit is not seen
            "https://shop.example/": lambda: reply(b" " * fetch.MAX_HTML_BYTES + b'<link rel="icon" href="/late.png">'),
            "https://shop.example/apple-touch-icon.png": lambda: reply(ICON + b"\x00" * fetch.MAX_ICON_BYTES),
            "https://shop.example/favicon.ico": lambda: reply(bomb, content_encoding="gzip"),
        }
    )
    with pytest.raises(fetch.NoIcon):
        web.fetch()
    assert "shop.example/late.png" not in web.urls()


def test_compressed_answers_are_still_read():
    web = Web(
        {"https://shop.example/apple-touch-icon.png": lambda: reply(gzip.compress(ICON), content_encoding="gzip")}
    )
    result = web.fetch()
    assert result.source_host == "shop.example"


def test_total_deadline(monkeypatch):
    monkeypatch.setattr(fetch, "TOTAL_TIMEOUT", 0.05)

    async def slow(host):
        await asyncio.sleep(1)
        return [PUBLIC_IP]

    web = Web({})
    web.resolve = slow
    with pytest.raises(fetch.NoIcon):
        web.fetch()


def test_only_two_fetches_at_a_time():
    async def run():
        release = asyncio.Event()

        async def waiting(host):
            await release.wait()
            raise OSError

        tasks = [asyncio.create_task(fetch.fetch_icon("shop.example", resolver=waiting)) for _ in range(2)]
        await asyncio.sleep(0)
        with pytest.raises(fetch.Busy):
            await fetch.fetch_icon("shop.example", resolver=waiting)
        release.set()
        return await asyncio.gather(*tasks, return_exceptions=True)

    results = asyncio.run(run())
    assert [type(r) for r in results] == [fetch.NoIcon, fetch.NoIcon]


@pytest.mark.parametrize("status", [401, 403, 429])
def test_refused_page_and_fallbacks_are_blocked(status):
    web = Web(
        {
            f"https://shop.example{path}": lambda: reply(status=status)
            for path in ["/", "/apple-touch-icon.png", "/favicon.ico"]
        }
    )
    with pytest.raises(fetch.Blocked):
        web.fetch()


@pytest.mark.parametrize(
    "pages",
    [
        # refused page, no well-known icons
        {"https://shop.example/": lambda: reply(status=403)},
        # page failed otherwise, well-known paths refused
        {
            "https://shop.example/": lambda: reply(status=500),
            "https://shop.example/apple-touch-icon.png": lambda: reply(status=403),
            "https://shop.example/favicon.ico": lambda: reply(status=429),
        },
        # refused behind a redirect
        {
            "https://shop.example/": lambda: redirect("/denied"),
            "https://shop.example/denied": lambda: reply(status=403),
        },
    ],
)
def test_blocked_by_page_or_without_page_by_all_fallbacks(pages):
    with pytest.raises(fetch.Blocked):
        Web(pages).fetch()


@pytest.mark.parametrize(
    "pages",
    [
        {},  # 404 for everything
        {"https://shop.example/": html("")},
        {"https://shop.example/favicon.ico": lambda: reply(status=403)},  # only one of the fallbacks refused
        {"https://shop.example/": lambda: reply(status=500)},
        # a readable page: refused well-known paths are only missing files
        {
            "https://shop.example/": html(""),
            "https://shop.example/apple-touch-icon.png": lambda: reply(status=403),
            "https://shop.example/favicon.ico": lambda: reply(status=403),
        },
    ],
)
def test_missing_icons_are_not_blocked(pages):
    with pytest.raises(fetch.NoIcon) as exc:
        Web(pages).fetch()
    assert exc.type is fetch.NoIcon


@pytest.mark.parametrize("location", [None, "https://internal.example/"])
def test_private_addresses_are_never_blocked(location):
    pages = {"https://internal.example/": lambda: reply(status=403)}
    dns = {"internal.example": ["10.0.0.1"]}
    if location:
        pages["https://shop.example/"] = lambda: redirect(location)
    else:
        dns["shop.example"] = ["10.0.0.1"]
    web = Web(pages, dns)
    with pytest.raises(fetch.NoIcon) as exc:
        web.fetch()
    assert exc.type is fetch.NoIcon
    assert "internal.example" not in {r.headers["host"] for r in web.requests}


def delayed(web: Web, delays: dict[str, float]) -> Web:
    """Makes the answers for these paths take that many seconds."""
    answer = web.handle

    async def handle(request):
        await asyncio.sleep(delays.get(request.url.path, 0))
        return answer(request)

    web.handle = handle
    return web


def both_fallbacks(apple=icon) -> Web:
    return Web(
        {"https://shop.example/apple-touch-icon.png": apple, "https://shop.example/favicon.ico": lambda: reply(ICO)}
    )


@pytest.mark.parametrize("delay", [0, 0.05])
def test_apple_icon_wins_over_an_earlier_favicon(delay):
    web = delayed(both_fallbacks(), {"/apple-touch-icon.png": delay})
    assert web.fetch().media_type == "image/png"


def test_does_not_wait_for_the_favicon():
    web = delayed(both_fallbacks(), {"/favicon.ico": 60})
    assert web.fetch().media_type == "image/png"


@pytest.mark.parametrize("apple", [icon, lambda: reply(status=404)])
def test_favicon_after_a_grace_period_for_the_apple_icon(monkeypatch, apple):
    monkeypatch.setattr(fetch, "FALLBACK_GRACE", 0.05)
    # Both limits stay far longer than the test may take: only the grace period ends the wait
    monkeypatch.setattr(fetch, "ICON_TIMEOUT", 60)
    monkeypatch.setattr(fetch, "TOTAL_TIMEOUT", 60)
    web = delayed(both_fallbacks(apple), {"/apple-touch-icon.png": 30})
    started = time.monotonic()
    assert web.fetch().media_type == "image/x-icon"
    assert time.monotonic() - started < 5


def test_no_grace_period_without_an_icon(monkeypatch):
    monkeypatch.setattr(fetch, "FALLBACK_GRACE", 0.01)
    web = delayed(Web({"https://shop.example/apple-touch-icon.png": icon}), {"/apple-touch-icon.png": 0.1})
    assert web.fetch().media_type == "image/png"


def test_total_deadline_returns_an_arrived_favicon(monkeypatch):
    monkeypatch.setattr(fetch, "TOTAL_TIMEOUT", 0.1)
    web = delayed(both_fallbacks(), {"/apple-touch-icon.png": 60})
    assert web.fetch().media_type == "image/x-icon"


# --- API ------------------------------------------------------------------


def save(client, pattern: str, data: bytes | None = None, headers=None, **fields):
    return client.post(
        "/api/payee-logos",
        data={"pattern": pattern, **fields},
        files={"file": ("logo.png", picture() if data is None else data, "image/png")},
        headers=headers,
    )


def test_create_replace_list_and_delete(admin):
    r = save(admin, "  Bäckerei  Beispiel & Co ", source_host="Shop.Example")
    assert r.status_code == 200, r.text
    first = r.json()
    assert first["pattern"] == "baeckerei beispiel and co"
    assert first["source_host"] == "shop.example"

    second = save(admin, "baeckerei beispiel and co", picture(color=(0, 0, 255)), source_host="<x>").json()
    assert second["id"] == first["id"]
    assert second["version"] != first["version"]
    assert second["source_host"] is None
    response = admin.get("/api/payee-logos")
    assert response.json() == [second]

    r = admin.get(f"/api/payee-logos/{first['id']}/image?v={second['version']}")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-security-policy"] == "default-src 'none'; sandbox"
    assert r.headers["cache-control"].startswith("private")
    assert r.content == picture(color=(0, 0, 255))

    response = admin.delete(f"/api/payee-logos/{first['id']}")
    assert response.status_code == 204
    response = admin.get("/api/payee-logos")
    assert response.json() == []
    response = admin.get(f"/api/payee-logos/{first['id']}/image")
    assert response.status_code == 404


@pytest.mark.parametrize(
    ("pattern", "data", "status", "message"),
    [
        ("!!", None, 400, "The name needs 2 to 200 letters or digits"),
        ("a", None, 400, "The name needs 2 to 200 letters or digits"),
        ("&" * 60, None, 400, "The name needs 2 to 200 letters or digits"),
        ("shop", b"<svg/>", 400, "A PNG of at most 256 × 256 pixels is expected"),
        ("shop", picture(300, 300), 400, "A PNG of at most 256 × 256 pixels is expected"),
        ("shop", b"\x00" * (images.MAX_PNG_BYTES + 1), 413, "The image is larger than 300 KB"),
    ],
)
def test_rejected_uploads(admin, pattern, data, status, message):
    r = save(admin, pattern, data, headers=EN)
    assert (r.status_code, r.json()["detail"]) == (status, message)
    response = admin.get("/api/payee-logos")
    assert response.json() == []


def test_other_households_see_nothing(admin):
    with SessionLocal() as db:
        household = Household(name="Nachbarn")
        db.add(household)
        db.flush()
        db.add(
            User(
                household_id=household.id,
                username="kim",
                display_name="Kim",
                password_hash=hash_password("geheim123"),
            )
        )
        logo = PayeeLogo(household_id=household.id, pattern="shop", image=picture())
        db.add(logo)
        db.commit()
        foreign = logo.id

    response = admin.get("/api/payee-logos")
    assert response.json() == []
    response = admin.get(f"/api/payee-logos/{foreign}/image")
    assert response.status_code == 404
    response = admin.delete(f"/api/payee-logos/{foreign}")
    assert response.status_code == 404
    own = save(admin, "shop").json()  # same pattern, own entry
    assert own["id"] != foreign
    with SessionLocal() as db:
        stored = db.get(PayeeLogo, foreign)
        assert stored.image == picture()


def test_needs_sign_in(client):
    response = client.get("/api/payee-logos")
    assert response.status_code == 401
    response = client.get("/api/payee-logos/1/image")
    assert response.status_code == 401
    response = client.post("/api/payee-logos/fetch", json={"website": "shop.example"})
    assert response.status_code == 401
    response = save(client, "shop")
    assert response.status_code == 401
    response = client.delete("/api/payee-logos/1")
    assert response.status_code == 401


def test_fetch_returns_a_preview_and_stores_nothing(admin, monkeypatch):
    async def fake(website):
        return fetch.Icon(SVG, "image/svg+xml", "shop.example")

    monkeypatch.setattr(fetch, "fetch_icon", fake)
    r = admin.post("/api/payee-logos/fetch", json={"website": "shop.example"})
    assert r.status_code == 200, r.text
    assert base64.b64decode(r.json()["image"]) == SVG
    assert r.json()["media_type"] == "image/svg+xml"
    assert r.json()["source_host"] == "shop.example"
    response = admin.get("/api/payee-logos")
    assert response.json() == []


@pytest.mark.parametrize(("error", "status"), [(fetch.NoIcon, 404), (fetch.Busy, 429)])
def test_fetch_errors(admin, monkeypatch, error, status):
    async def fail(website):
        raise error

    monkeypatch.setattr(fetch, "fetch_icon", fail)
    response = admin.post("/api/payee-logos/fetch", json={"website": "shop.example"})
    assert response.status_code == status


@pytest.mark.parametrize(
    ("language", "message"),
    [
        ("de", "Diese Website erlaubt keinen automatischen Abruf. Du kannst stattdessen ein Bild hochladen."),
        ("en", "This website does not allow automatic access. You can upload an image instead."),
    ],
)
def test_fetch_blocked(admin, monkeypatch, language, message):
    async def fail(website):
        raise fetch.Blocked

    monkeypatch.setattr(fetch, "fetch_icon", fail)
    r = admin.post("/api/payee-logos/fetch", json={"website": "shop.example"}, headers={"Accept-Language": language})
    assert (r.status_code, r.json()["detail"]) == (404, message)


def test_fetch_invalid_address(admin):
    r = admin.post("/api/payee-logos/fetch", json={"website": "http://192.168.1.1"}, headers=EN)
    assert r.status_code == 400
    assert r.json()["detail"].startswith("Invalid address")
