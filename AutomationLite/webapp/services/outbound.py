"""Where the app may send its own requests: notification webhooks and the issue tracker.

Those addresses are typed into the app by people with the schedule or settings role, so they must not reach what
only the server can reach. Always refused: cloud metadata and link-local addresses (169.254.0.0/16, fe80::/10, the
Alibaba and AWS IPv6 metadata addresses), checked on what the name resolves to. With AUTOPLAY_OUTBOUND_HOSTS set
(comma-separated host names; a name also allows its subdomains) only those hosts are allowed at all.
No UI imports: plain functions, unit-tested.
"""
from __future__ import annotations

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
