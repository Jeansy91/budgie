"""Fetches the icon of a website, only when a user asks for it.

The address comes from a user and the server sits in a home network, so this is
written against server-side request forgery:

- only `https` on port 443, host names only (no IP literals, no credentials);
- for every request, including every redirect and every icon URL named by the page,
  the name is resolved, *all* addresses must be public, and the connection goes to
  exactly the checked address (Host header and TLS server name keep the host name),
  so a second DNS answer cannot redirect it (DNS rebinding);
- TLS certificates are verified, proxy settings of the environment are ignored;
- bounded in time, size, redirects, number of candidates and parallel fetches;
- the errors do not tell why a host could not be reached: only "blocked" is told apart,
  and it needs an HTTP status (401, 403, 429) from a host that passed the address check.
"""

import asyncio
import ipaddress
import re
import socket
import zlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx
import idna

from .images import LogoImageError, sniff

USER_AGENT = "Budgie"
TOTAL_TIMEOUT = 10.0
PAGE_TIMEOUT = 6.0
ICON_TIMEOUT = 4.0
# How long a preferred well-known path may still take once another one has delivered an icon
FALLBACK_GRACE = 1.0
MAX_HTML_BYTES = 512 * 1024
MAX_ICON_BYTES = 1024 * 1024
# Icons from this size on are large enough for a sharp logo
LARGE_ICON = 96
MAX_REDIRECTS = 5
MAX_CANDIDATES = 5
MAX_ADDRESSES = 3
MAX_PARALLEL = 2
MAX_URL_LENGTH = 2000
# The website answers, but refuses automatic access (bot protection, rate limit); not worked around
REFUSED_STATUSES = (401, 403, 429)
FALLBACK_PATHS = ("/apple-touch-icon.png", "/favicon.ico")

_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_GLOBAL_UNICAST = ipaddress.ip_network("2000::/3")
_LABEL = re.compile(r"[a-z0-9_-]{1,63}")
_FAILURES = (httpx.HTTPError, httpx.InvalidURL, OSError, TimeoutError, ValueError, zlib.error)

Resolver = Callable[[str], Awaitable[list[str]]]


class InvalidAddress(ValueError):
    """The text is not an acceptable website address."""


class NoIcon(Exception):
    """No icon could be fetched, whatever the reason."""


class Blocked(NoIcon):
    """No icon could be fetched and the website refused the access."""


class _Refused(ValueError):
    """The final answer of a public host was one of REFUSED_STATUSES."""


class Busy(Exception):
    """Too many fetches are running."""


@dataclass(frozen=True)
class Target:
    host: str
    path: str = "/"  # including the query

    @property
    def url(self) -> str:
        return f"https://{self.host}{self.path}"


@dataclass(frozen=True)
class Icon:
    data: bytes  # as the website sent it, never decoded here
    media_type: str
    source_host: str


def check_host(host: str) -> str:
    """The ASCII form of a host name with at least one dot; IP addresses are rejected."""
    host = host.lower().removesuffix(".")
    if not host.isascii():
        try:
            host = idna.encode(host, uts46=True).decode("ascii").removesuffix(".")
        except UnicodeError:
            raise InvalidAddress from None
    labels = host.split(".")
    if len(host) > 253 or len(labels) < 2 or not all(_LABEL.fullmatch(label) for label in labels):
        raise InvalidAddress
    # A numeric last label means an IPv4 address in one of its many spellings ("127.1", "0x7f.0x1")
    if labels[-1].isdigit() or labels[-1].startswith("0x"):
        raise InvalidAddress
    return host


def parse_url(url: str) -> Target:
    """An absolute https URL as a target; everything else raises InvalidAddress."""
    if len(url) > MAX_URL_LENGTH or "\\" in url or any(c.isspace() or not c.isprintable() for c in url):
        raise InvalidAddress
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise InvalidAddress from None
    if parts.scheme != "https" or "@" in parts.netloc or port not in (None, 443):
        raise InvalidAddress
    path = parts.path or "/"
    if parts.query:
        path += f"?{parts.query}"
    return Target(check_host(parts.hostname or ""), path)


def parse_website(value: str) -> Target:
    """What a user typed: "example.com" or an https URL."""
    value = value.strip()
    return parse_url(value if "://" in value else f"https://{value}")


def is_public(address: str) -> bool:
    """Whether an address is globally routable and not a wrapper around a private one."""
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address):
        if ip in _NAT64:  # used by IPv6-only networks to reach IPv4 hosts
            return is_public(str(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)))
        # Excludes IPv4-mapped and -compatible, local and multicast addresses;
        # 6to4 and Teredo lie inside this range but are not "global"
        if ip not in _GLOBAL_UNICAST:
            return False
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


async def resolve(host: str) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(str(info[4][0]) for info in infos))


class _IconLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.base: str | None = None
        # (rank, size in pixels, href): large apple touch icons, large raster icons, SVG, small apple
        # touch icons, other icons
        self.links: list[tuple[int, int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: (value or "").strip() for name, value in attrs}
        href = values.get("href", "")
        if not href:
            return
        if tag == "base" and self.base is None:
            self.base = href
        if tag != "link":
            return
        rel = values.get("rel", "").lower().split()
        apple = "apple-touch-icon" in rel or "apple-touch-icon-precomposed" in rel
        if not apple and "icon" not in rel:
            return
        sizes = [int(n) for n in re.findall(r"\b(\d{1,5})x\d{1,5}\b", values.get("sizes", "").lower())]
        # An apple touch icon without sizes is usually 180 pixels
        size = max(sizes, default=180 if apple else 0)
        svg = "svg" in values.get("type", "").lower() or href.split("?")[0].lower().endswith(".svg")
        if apple:
            rank = 0 if size >= LARGE_ICON else 3
        elif svg:
            rank = 2
        else:
            rank = 1 if size >= LARGE_ICON else 4
        self.links.append((rank, size, href))


def icon_urls(html: bytes, page: Target) -> list[str]:
    """The icons a page names, best first: large apple touch icons (or without a size), large raster
    icons, SVG, small apple touch icons, the rest; each group by size.
    """
    parser = _IconLinks()
    parser.feed(html.decode("utf-8", errors="replace"))
    base = urljoin(page.url, parser.base) if parser.base else page.url
    ranked = sorted(parser.links, key=lambda link: (link[0], -link[1]))
    urls = (urljoin(base, href) for _, _, href in ranked)
    # Drops "data:" icons and the like, so they do not use up candidate slots
    return list(dict.fromkeys(url for url in urls if url.startswith("https://")))


async def _read(response: httpx.Response, limit: int, truncate: bool) -> bytes:
    """At most `limit` bytes of the body, also counted after decompression."""
    encoding = response.headers.get("content-encoding", "identity").strip().lower()
    if encoding in ("gzip", "x-gzip", "deflate"):  # sent although "identity" was asked for
        decompressor = zlib.decompressobj(wbits=47)
    elif encoding in ("identity", ""):
        decompressor = None
    else:
        raise ValueError("unsupported content encoding")
    body = bytearray()
    received = 0
    async for chunk in response.aiter_raw(64 * 1024):
        received += len(chunk)
        if decompressor:
            chunk = decompressor.decompress(chunk, limit + 1 - len(body))
        body += chunk
        if len(body) > limit or received > limit:
            if truncate:
                return bytes(body[:limit])
            raise ValueError("response too large")
    return bytes(body)


class _Fetcher:
    def __init__(self, resolver: Resolver, transport: httpx.AsyncBaseTransport | None):
        self.resolver = resolver
        self.transport = transport
        self.last_host = ""  # last host that passed the address check
        self.refused: set[str] = set()  # icon URLs the website refused
        self.spare: Icon | None = None  # an icon that arrived while a preferred one is still pending

    async def _addresses(self, host: str) -> list[str]:
        addresses = await self.resolver(host)
        if not addresses or not all(is_public(a) for a in addresses):
            raise ValueError("address not allowed")
        # IPv4 first: containers often have no IPv6 route
        return sorted(addresses, key=lambda a: ":" in a)[:MAX_ADDRESSES]

    async def _request(self, target: Target, limit: int, truncate: bool) -> tuple[int, str | None, bytes]:
        """One request without following redirects: status, Location header, body."""
        addresses = await self._addresses(target.host)
        self.last_host = target.host
        for number, address in enumerate(addresses, start=1):
            url = httpx.URL(f"https://placeholder.invalid{target.path}").copy_with(host=address)
            # A new client per request: no connection reuse across host names and no cookies
            async with httpx.AsyncClient(
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(5.0, connect=3.0),
            ) as client:
                request = client.build_request(
                    "GET",
                    url,
                    headers={"Host": target.host, "User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
                    extensions={"sni_hostname": target.host},
                )
                try:
                    response = await client.send(request, stream=True)
                except (httpx.ConnectError, httpx.ConnectTimeout):
                    if number == len(addresses):
                        raise
                    continue
                try:
                    location = response.headers.get("location")
                    body = await _read(response, limit, truncate) if response.status_code == 200 else b""
                    return response.status_code, location, body
                finally:
                    await response.aclose()
        raise ValueError("no address")

    async def get(self, target: Target, limit: int, truncate: bool = False) -> tuple[Target, bytes]:
        for _ in range(MAX_REDIRECTS + 1):
            status, location, body = await self._request(target, limit, truncate)
            if status == 200:
                return target, body
            if status not in (301, 302, 303, 307, 308) or not location:
                break
            target = parse_url(urljoin(target.url, location))
        if status in REFUSED_STATUSES:
            raise _Refused
        raise ValueError("not available")

    async def _icon_at(self, url: str, source_host: str) -> Icon | None:
        try:
            async with asyncio.timeout(ICON_TIMEOUT):
                _, data = await self.get(parse_url(url), MAX_ICON_BYTES)
            return Icon(data, sniff(data), source_host)  # skips error pages sent with status 200
        except _Refused:
            self.refused.add(url)
        except (*_FAILURES, LogoImageError):
            pass
        return None

    async def _first_of(self, urls: list[str], source_host: str) -> Icon | None:
        """Requests all URLs at once; the icon of the first URL in the list that has one.

        Once any of them has delivered an icon, the preferred ones get FALLBACK_GRACE to answer.
        """

        async def request(url: str) -> Icon | None:
            icon = await self._icon_at(url, source_host)
            if icon:
                self.spare = icon  # used if the total deadline hits while a preferred one is pending
            return icon

        tasks = [asyncio.create_task(request(url)) for url in urls]
        try:
            pending = set(tasks)
            while pending:
                grace = FALLBACK_GRACE if self.spare else None
                done, pending = await asyncio.wait(pending, timeout=grace, return_when=asyncio.FIRST_COMPLETED)
                if not done:
                    break
                for task in tasks:  # done as soon as nothing preferred is pending
                    if not task.done():
                        break
                    if icon := task.result():
                        return icon
            return self.spare
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def icon(self, start: Target) -> Icon:
        page: Target | None = None
        page_refused = False
        urls: list[str] = []
        try:
            async with asyncio.timeout(PAGE_TIMEOUT):
                page, html = await self.get(start, MAX_HTML_BYTES, truncate=True)
                urls = icon_urls(html, page)
        except _Refused:
            page_refused = True  # the well-known paths may still work
        except _FAILURES:
            pass  # bot protection and the like: the well-known paths may still work
        host = page.host if page else self.last_host or start.host
        fallbacks = [Target(host, path).url for path in FALLBACK_PATHS]
        # The icons named by the page one after the other, then the well-known paths together
        named = urls[: MAX_CANDIDATES - len(fallbacks)]
        for url in named:
            if icon := await self._icon_at(url, host):
                return icon
        if icon := await self._first_of([url for url in fallbacks if url not in named], host):
            return icon
        # A readable page shows that access is allowed: 403 then often just means a missing file
        if page_refused or (page is None and self.refused.issuperset(fallbacks)):
            raise Blocked
        raise NoIcon


class _Limiter:
    """Admits at most MAX_PARALLEL fetches at a time; a further one is refused, not queued."""

    def __init__(self) -> None:
        self.running = 0

    def __enter__(self) -> None:
        if self.running >= MAX_PARALLEL:
            raise Busy
        self.running += 1

    def __exit__(self, *_: object) -> None:
        self.running -= 1


_limiter = _Limiter()


async def fetch_icon(
    website: str, *, resolver: Resolver = resolve, transport: httpx.AsyncBaseTransport | None = None
) -> Icon:
    """The icon file of a website; raises InvalidAddress, NoIcon (or its subclass Blocked) or Busy."""
    start = parse_website(website)
    with _limiter:
        fetcher = _Fetcher(resolver, transport)
        try:
            async with asyncio.timeout(TOTAL_TIMEOUT):
                return await fetcher.icon(start)
        except TimeoutError:
            if fetcher.spare:
                return fetcher.spare
            raise NoIcon from None
