"""Downloads a publisher's file to this computer. Only addresses in the catalogue, only when the student asks, one copy."""
from __future__ import annotations

import http.client
import ssl
import urllib.error
import urllib.request
from typing import Any, Callable
from urllib.parse import urlsplit

from smudge.jobs import JobError

LIMIT = 60_000_000
AGENT = "Mozilla/5.0 (compatible; practice-test-download)"


class _SameHost(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts: tuple[str, ...]):
        self.hosts = hosts

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        u = urlsplit(newurl)
        if u.scheme != "https" or u.hostname not in self.hosts:
            raise urllib.error.HTTPError(newurl, code, "moved to another site", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(url: str, hosts: tuple[str, ...], publisher: str, step: Callable[[int, int | None], None] = lambda done, total: None) -> bytes:
    u = urlsplit(url)
    if u.scheme != "https" or u.hostname not in hosts:
        raise JobError("That address is not one we fetch from.")
    by_hand = f"Open it in your browser, save it, then choose the file here: {url}"
    try:
        with urllib.request.build_opener(_SameHost(hosts)).open(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"}), timeout=30) as r:
            size = r.headers.get("Content-Length")
            total = int(size) if size and size.isdigit() else None
            out = bytearray()
            while chunk := r.read(262_144):
                out += chunk
                if len(out) > LIMIT:
                    raise JobError(f"The file from {publisher} is much larger than a test.", by_hand)
                step(len(out), total)
    except urllib.error.HTTPError as e:
        raise JobError(f"{publisher} answered {e.code}, so the file did not come.", by_hand) from e
    except (urllib.error.URLError, ssl.SSLError, http.client.HTTPException, TimeoutError, OSError) as e:
        raise JobError(f"Could not reach {publisher}.", f"Check your connection and try again. Or: {by_hand[0].lower()}{by_hand[1:]}") from e
    if total is not None and len(out) != total:
        raise JobError(f"The download from {publisher} stopped early.", "Try again.")
    if out[:4] not in (b"%PDF", b"PK\x03\x04"):
        raise JobError(f"{publisher} sent a web page, not the file.", by_hand)
    return bytes(out)
