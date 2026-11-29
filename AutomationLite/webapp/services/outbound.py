"""Where the app may send its own requests: notification webhooks and the issue tracker.

Those addresses are typed into the app by people with the schedule or settings role, so they must not reach what
only the server can reach. Always refused: cloud metadata and link-local addresses (169.254.0.0/16, fe80::/10, the
Alibaba and AWS IPv6 metadata addresses), checked on what the name resolves to. With AUTOPLAY_OUTBOUND_HOSTS set
(comma-separated host names; a name also allows its subdomains) only those hosts are allowed at all.
No UI imports: plain functions, unit-tested.
"""
from __future__ import annotations

import asyncio
import functools
import ipaddress
import os
import socket
from urllib.parse import urlsplit

METADATA_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "169.254.0.0/16",      # link-local: the metadata service of AWS, Azure, GCP and others
    "fe80::/10",           # IPv6 link-local
    "fd00:ec2::254/128",   # AWS metadata over IPv6
    "100.100.100.200/32",  # Alibaba Cloud metadata
))


def _metadata_address(text: str) -> bool:
    try:
        address = ipaddress.ip_address(str(text).split("%", 1)[0])
    except ValueError:
        return False
    return any(address in network for network in METADATA_NETWORKS)


@functools.lru_cache(maxsize=1024)
def is_metadata_host(host: str) -> bool:
    """Is this host - an address, or a name resolved here - a cloud metadata or link-local address?"""
    host = str(host or "").strip().strip("[]").lower()
    if not host:
        return False
    if _metadata_address(host):
        return True
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        return False  # a name that does not resolve: the browser can't reach it either
    return any(_metadata_address(info[4][0]) for info in infos)


def blocked_page(url: str) -> bool:
    return is_metadata_host(urlsplit(str(url or "")).hostname or "")


# The app's own browsers (the Studio, the page scan, the locator check) open addresses people type. A page, a frame
# or a redirect that leads to the cloud metadata service is refused, so a picture or a page title of it can't come
# back to whoever typed the address. Pages of the sites under test are untouched.

def guard_context(context) -> None:
    """Refuse metadata pages in a sync Playwright browser context (navigations, frames, redirects)."""
    def handle(route):
        if route.request.resource_type == "document" and blocked_page(route.request.url):
            route.abort("blockedbyclient")
        else:
            route.continue_()
    context.route("**/*", handle)


async def guard_context_async(context) -> None:
    """The same for an async Playwright browser context."""
    async def handle(route):
        blocked = route.request.resource_type == "document" and await asyncio.to_thread(blocked_page,
                                                                                        route.request.url)
        await (route.abort("blockedbyclient") if blocked else route.continue_())
    await context.route("**/*", handle)


def page_shows_blocked(page) -> bool:
    """Did the page (or one of its frames) end up on a metadata address - through a redirect, which no route sees?
    Checked before a picture, a title or a scan of the page goes back to whoever typed the address."""
    return any(blocked_page(frame.url) for frame in page.frames)


async def page_shows_blocked_async(page) -> bool:
    return await asyncio.to_thread(lambda urls: any(blocked_page(u) for u in urls), [f.url for f in page.frames])


BLOCKED_MESSAGE = "That address is the cloud metadata service (or link-local): it can't be opened here."


class OutboundError(ValueError):
    """The address may not be called; the message says why (never the full URL, which can hold a credential)."""


def allowed_hosts(environ=os.environ) -> list[str]:
    return [h.strip().lower().lstrip(".") for h in str(environ.get("AUTOPLAY_OUTBOUND_HOSTS", "")).split(",")
            if h.strip()]


def check(url: str, environ=os.environ, resolve=socket.getaddrinfo) -> None:
    """Raise OutboundError when the app must not send a request to `url`."""
    parts = urlsplit(str(url or ""))
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host:
        raise OutboundError("the address is not a full http(s) URL")
    allowed = allowed_hosts(environ)
    if allowed and not any(host == a or host.endswith("." + a) for a in allowed):
        raise OutboundError(f"{host} is not one of the hosts in AUTOPLAY_OUTBOUND_HOSTS")
    try:
        infos = resolve(host, parts.port or (443 if parts.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OSError):
        return  # the request itself reports a name that does not resolve
    for info in infos:
        try:
            address = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        except ValueError:
            continue
        if any(address in network for network in METADATA_NETWORKS):
            raise OutboundError(f"{host} is a cloud metadata or link-local address")
