"""Own payee logos: normalization, image processing, the guarded icon fetch and the API.

Nothing here touches the network: the fetch gets a fake resolver and a mock transport.
"""

import asyncio
import base64
import gzip
import json
import struct
import zlib
from io import BytesIO

import httpx
import pytest
from PIL import Image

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


def picture(fmt: str, size=(40, 40), color=(200, 30, 30), **options) -> bytes:
    out = BytesIO()
    Image.new("RGB", size, color).save(out, format=fmt, **options)
    return out.getvalue()


def opened(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


def png_chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def huge_png(width: int, height: int) -> bytes:
    """A tiny file that claims to be a huge image."""
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header) + png_chunk(b"IDAT", zlib.compress(b"\x00"))


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP", "GIF", "ICO"])
def test_accepted_formats_become_png(fmt):
    result = opened(images.process(picture(fmt)))
    assert (result.format, result.mode) == ("PNG", "RGBA")
    assert max(result.size) <= 40


def test_fits_into_128_pixels_without_upscaling():
    assert opened(images.process(picture("PNG", size=(600, 300)))).size == (128, 64)
    assert opened(images.process(picture("PNG", size=(20, 10)))).size == (20, 10)


def test_largest_ico_frame_is_used():
    data = picture("ICO", size=(64, 64), sizes=[(16, 16), (64, 64), (32, 32)])
    assert opened(images.process(data)).size == (64, 64)


def test_first_gif_frame_is_used():
    out = BytesIO()
    first, second = Image.new("RGB", (8, 8), (255, 0, 0)), Image.new("RGB", (8, 8), (0, 0, 255))
    first.save(out, format="GIF", save_all=True, append_images=[second])
    assert opened(images.process(out.getvalue())).getpixel((0, 0)) == (255, 0, 0, 255)


def test_exif_orientation_is_applied_and_metadata_removed():
    exif = Image.Exif()
    exif[0x0112] = 6  # rotated by 90 degrees
    exif[0x010E] = "secret description"
    result = images.process(picture("JPEG", size=(40, 20), exif=exif, comment=b"secret comment"))
    assert opened(result).size == (20, 40)
    assert b"secret" not in result
    assert not opened(result).info


@pytest.mark.parametrize(
    ("data", "key"),
    [
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "logos.svg_not_supported"),
        (b'<?xml version="1.0"?>\n<svg></svg>', "logos.svg_not_supported"),
        (b"definitely not an image", "logos.unsupported_image"),
        (b"", "logos.unsupported_image"),
        (picture("BMP"), "logos.unsupported_image"),
        (picture("PNG")[:50], "logos.unsupported_image"),
        (b"\x00" * (images.MAX_IMAGE_BYTES + 1), "logos.too_large"),
        (huge_png(5000, 10), "logos.dimensions"),
        (huge_png(50_000, 50_000), "logos.dimensions"),
    ],
)
def test_rejected_images(data, key):
    with pytest.raises(images.LogoImageError) as exc:
        images.process(data)
    assert exc.value.key == key


def test_bomb_inside_an_ico_is_rejected():
    frame = huge_png(50_000, 50_000)
    entry = struct.pack("<BBBBHHII", 16, 16, 0, 0, 1, 32, len(frame), 22)
    with pytest.raises(images.LogoImageError) as exc:
        images.process(struct.pack("<HHH", 0, 1, 1) + entry + frame)
    assert exc.value.key == "logos.dimensions"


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


ICON = picture("PNG", size=(180, 180))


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
                '<link rel="apple-touch-icon" href="/touch.png?v=2">'
                '<link rel="apple-touch-icon" sizes="512x512" href="data:image/png;base64,AAAA">'
            ),
            "https://shop.example/touch.png?v=2": icon,
        }
    )
    result = web.fetch()
    assert result.source_host == "shop.example"
    assert opened(result.png).size == (128, 128)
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


def test_base_href_and_cdn_host():
    web = Web(
        {
            "https://shop.example/": html('<base href="https://cdn.example/assets/"><link rel="icon" href="i.png">'),
            "https://cdn.example/assets/i.png": icon,
        },
        dns={"cdn.example": [OTHER_IP]},
    )
    assert web.fetch().source_host == "shop.example"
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
    assert web.fetch().source_host == "www.shop.example"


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
            "https://shop.example/favicon.ico": lambda: reply(picture("ICO", size=(32, 32))),
        }
    )
    assert opened(web.fetch().png).size == (32, 32)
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
    bomb = gzip.compress(b"\x00" * (images.MAX_IMAGE_BYTES * 4))
    web = Web(
        {
            # Only the start of a huge page is read: the link behind the limit is not seen
            "https://shop.example/": lambda: reply(b" " * fetch.MAX_HTML_BYTES + b'<link rel="icon" href="/late.png">'),
            "https://shop.example/apple-touch-icon.png": lambda: reply(ICON + b"\x00" * images.MAX_IMAGE_BYTES),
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
    assert web.fetch().source_host == "shop.example"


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

    assert [type(r) for r in asyncio.run(run())] == [fetch.NoIcon, fetch.NoIcon]


# --- API ------------------------------------------------------------------


def save(client, pattern: str, data: bytes | None = None, headers=None, **fields):
    return client.post(
        "/api/payee-logos",
        data={"pattern": pattern, **fields},
        files={"file": ("logo.png", data or picture("PNG"), "image/png")},
        headers=headers,
    )


def test_create_replace_list_and_delete(admin):
    r = save(admin, "  Bäckerei  Beispiel & Co ", source_host="Shop.Example")
    assert r.status_code == 200, r.text
    first = r.json()
    assert first["pattern"] == "baeckerei beispiel and co"
    assert first["source_host"] == "shop.example"

    second = save(admin, "baeckerei beispiel and co", picture("PNG", color=(0, 0, 255)), source_host="<x>").json()
    assert second["id"] == first["id"]
    assert second["version"] != first["version"]
    assert second["source_host"] is None
    assert admin.get("/api/payee-logos").json() == [second]

    r = admin.get(f"/api/payee-logos/{first['id']}/image?v={second['version']}")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-security-policy"] == "default-src 'none'; sandbox"
    assert r.headers["cache-control"].startswith("private")
    assert opened(r.content).getpixel((0, 0)) == (0, 0, 255, 255)

    assert admin.delete(f"/api/payee-logos/{first['id']}").status_code == 204
    assert admin.get("/api/payee-logos").json() == []
    assert admin.get(f"/api/payee-logos/{first['id']}/image").status_code == 404


@pytest.mark.parametrize(
    ("pattern", "data", "status", "message"),
    [
        ("!!", None, 400, "The name needs 2 to 200 letters or digits"),
        ("a", None, 400, "The name needs 2 to 200 letters or digits"),
        ("&" * 60, None, 400, "The name needs 2 to 200 letters or digits"),
        ("shop", b"<svg/>", 400, "SVG is not supported. Please upload PNG, JPEG, WebP, GIF or ICO."),
        ("shop", b"\x00" * (images.MAX_IMAGE_BYTES + 1), 413, "The image is larger than 2 MB"),
    ],
)
def test_rejected_uploads(admin, pattern, data, status, message):
    r = save(admin, pattern, data, headers=EN)
    assert (r.status_code, r.json()["detail"]) == (status, message)
    assert admin.get("/api/payee-logos").json() == []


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
        logo = PayeeLogo(household_id=household.id, pattern="shop", image=picture("PNG"))
        db.add(logo)
        db.commit()
        foreign = logo.id

    assert admin.get("/api/payee-logos").json() == []
    assert admin.get(f"/api/payee-logos/{foreign}/image").status_code == 404
    assert admin.delete(f"/api/payee-logos/{foreign}").status_code == 404
    own = save(admin, "shop").json()  # same pattern, own entry
    assert own["id"] != foreign
    with SessionLocal() as db:
        assert db.get(PayeeLogo, foreign).image == picture("PNG")


def test_needs_sign_in(client):
    assert client.get("/api/payee-logos").status_code == 401
    assert client.get("/api/payee-logos/1/image").status_code == 401
    assert client.post("/api/payee-logos/fetch", json={"website": "shop.example"}).status_code == 401
    assert save(client, "shop").status_code == 401
    assert client.delete("/api/payee-logos/1").status_code == 401


def test_fetch_returns_a_preview_and_stores_nothing(admin, monkeypatch):
    async def fake(website):
        return fetch.Icon(ICON, "shop.example")

    monkeypatch.setattr(fetch, "fetch_icon", fake)
    r = admin.post("/api/payee-logos/fetch", json={"website": "shop.example"})
    assert r.status_code == 200, r.text
    assert base64.b64decode(r.json()["image"]) == ICON
    assert r.json()["source_host"] == "shop.example"
    assert admin.get("/api/payee-logos").json() == []


@pytest.mark.parametrize(("error", "status"), [(fetch.NoIcon, 404), (fetch.Busy, 429)])
def test_fetch_errors(admin, monkeypatch, error, status):
    async def fail(website):
        raise error

    monkeypatch.setattr(fetch, "fetch_icon", fail)
    assert admin.post("/api/payee-logos/fetch", json={"website": "shop.example"}).status_code == status


def test_fetch_invalid_address(admin):
    r = admin.post("/api/payee-logos/fetch", json={"website": "http://192.168.1.1"}, headers=EN)
    assert r.status_code == 400
    assert r.json()["detail"].startswith("Invalid address")
