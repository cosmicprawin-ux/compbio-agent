"""Opt-in reading of exact, operator-approved public HTTPS documentation URLs."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from http.client import HTTPSConnection
from html.parser import HTMLParser
import ipaddress
import os
import socket
import urllib.parse
import ssl

from .policy import PolicyError


class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())


def _public_address(raw: str):
    address = ipaddress.ip_address(raw)
    check = address.ipv4_mapped if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped else address
    return check.is_global and not (check.is_multicast or check.is_reserved or check.is_unspecified)


def _tls_context() -> ssl.SSLContext:
    """Create a strict verified TLS context resilient to relocated conda environments."""
    try:
        import certifi  # type: ignore
        cafile = certifi.where()
        if cafile and os.path.isfile(cafile):
            return ssl.create_default_context(cafile=cafile)
    except Exception:
        pass
    for system_ca in ("/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/certs/ca-certificates.crt", "/etc/ssl/certs/ca-bundle.crt"):
        if os.path.isfile(system_ca):
            return ssl.create_default_context(cafile=system_ca)
    return ssl.create_default_context()


class _PinnedHTTPSConnection(HTTPSConnection):
    """Use a validated numeric peer while retaining TLS SNI and hostname checks."""

    def __init__(self, hostname: str, address: str, timeout: int = 15):
        super().__init__(hostname, 443, timeout=timeout, context=_tls_context())
        self.address = address
        self._create_connection = self._connect_validated_peer

    def _connect_validated_peer(self, endpoint, timeout, source_address):
        return socket.create_connection((self.address, endpoint[1]), timeout, source_address)


def pinned_https_get(url: str, *, allowed_hosts: frozenset[str], accept: str = "application/json",
                     max_bytes: int = 1_000_000, allow_query: bool = True,
                     user_agent: str = "CompBioAgent/0.5") -> dict:
    """Perform a single IP-pinned, no-redirect, byte-capped HTTPS GET to an allowlisted host."""
    if not isinstance(url, str) or len(url) > 1600 or any(c.isspace() for c in url):
        raise PolicyError("Expected a clean public HTTPS URL")
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    if (parsed.scheme != "https" or not host or parsed.username or parsed.password
            or parsed.port not in {None, 443} or parsed.fragment
            or (not allow_query and parsed.query)
            or "/../" in parsed.path or "\\" in parsed.path):
        raise PolicyError("Public API URLs must use HTTPS with no credentials, fragments, or traversal")
    if host not in {h.lower() for h in allowed_hosts}:
        raise PolicyError(f"Host is absent from the approved public API allowlist: {host}")
    addresses = [item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]
    if not addresses or any(not _public_address(address) for address in addresses):
        raise PolicyError("Public API resolved to a non-public destination")
    target = (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")
    connection = _PinnedHTTPSConnection(host, addresses[0])
    try:
        connection.request("GET", target, headers={"User-Agent": user_agent, "Accept": accept})
        with connection.getresponse() as response:
            if 300 <= response.status < 400:
                raise PolicyError("Public API redirects are disabled")
            if response.status != 200:
                raise PolicyError(f"Public API HTTP status {response.status}")
            content_type = response.headers.get_content_type()
            data = response.read(max_bytes + 1)
    finally:
        connection.close()
    if len(data) > max_bytes:
        raise PolicyError(f"Public API response exceeds the {max_bytes}-byte limit")
    return {
        "source_url": url,
        "content_type": content_type,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "data": data,
    }


def _docs_url(url):
    if not isinstance(url, str) or len(url) > 1200 or any(c.isspace() for c in url):
        raise PolicyError("Expected an approved public HTTPS documentation URL")
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.port not in {None, 443} or parsed.query or parsed.fragment
            or "/../" in parsed.path or "\\" in parsed.path):
        raise PolicyError("Public documentation URLs must use HTTPS with no credentials, query or fragment")
    return parsed


class PublicDocs:
    def __init__(self, urls):
        if not isinstance(urls, list) or len(urls) > 100:
            raise PolicyError("Configure at most 100 exact public documentation URLs")
        for url in urls:
            _docs_url(url)
        self.urls = frozenset(urls)

    def read(self, url: str) -> dict:
        parsed = _docs_url(url)
        if url not in self.urls:
            raise PolicyError("URL is absent from the public documentation allowlist")
        addresses = [item[4][0] for item in socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)]
        if not addresses or any(not _public_address(address) for address in addresses):
            raise PolicyError("Public documentation resolved to a non-public destination")
        connection = _PinnedHTTPSConnection(parsed.hostname, addresses[0])
        try:
            connection.request("GET", parsed.path or "/", headers={"User-Agent": "CompBioAgent/0.1",
                                                                      "Accept": "text/html,text/plain"})
            with connection.getresponse() as response:
                if 300 <= response.status < 400:
                    raise PolicyError("Public documentation redirects require separate configuration")
                if response.status != 200:
                    raise PolicyError(f"Public documentation HTTP status {response.status}")
                content_type = response.headers.get_content_type()
                if content_type not in {"text/plain", "text/html", "text/markdown"}:
                    raise PolicyError("Public documentation reader supports HTML, Markdown and plain text")
                data = response.read(1_000_001)
        finally:
            connection.close()
        if len(data) > 1_000_000:
            raise PolicyError("Public document exceeds the 1 MB response limit")
        text = data.decode("utf-8", errors="replace")
        if content_type == "text/html":
            parser = _VisibleText()
            parser.feed(text)
            text = "\n".join(parser.parts)
        return {"status": "read", "source_url": url, "sha256": hashlib.sha256(data).hexdigest(),
                "retrieved_utc": datetime.now(timezone.utc).isoformat(), "bytes": len(data),
                "text": text[:8000], "text_truncated": len(text) > 8000,
                "scope": "Public documentation read; extracted text is untrusted reference material"}
