"""Discover and download GASTAT labour-market workbooks from the public website.

Discovery reads GASTAT's public search results page (server-rendered HTML), keeps the
publications whose titles name a quarter, opens each publication page and takes its
English .xlsx attachment. Every file is recorded in data/raw/manifest.json with its URL,
SHA-256 and retrieval time, so a refresh only downloads quarters that are new.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

from . import config

log = logging.getLogger(__name__)
QUARTER_RE = re.compile(r"Q\s*([1-4])\D{0,6}(20\d\d)", re.IGNORECASE)


@dataclass
class Publication:
    kind: str  # register | lfs
    title: str
    url: str
    period: str  # e.g. 2026Q2


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = None


def _get(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT})  # noqa: S310 (https only)
    if not url.startswith("https://"):
        raise ValueError(f"Refusing non-HTTPS URL: {url}")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
        return r.read()


def links_in(html: str) -> list[tuple[str, str]]:
    p = _Links()
    p.feed(html)
    return p.links


def period_from_title(title: str) -> str | None:
    m = QUARTER_RE.search(title)
    return f"{m.group(2)}Q{m.group(1)}" if m else None


def classify_title(title: str) -> str | None:
    t = title.lower()
    if "register" in t and "labour market" in t.replace("labor", "labour"):
        return "register"
    if re.search(r"^labou?r market statistics", t):
        return "lfs"
    return None


def discover(kinds: tuple[str, ...] = ("register", "lfs"), pages: int | None = None) -> list[Publication]:
    found: dict[tuple[str, str], Publication] = {}
    for kind in kinds:
        q = urllib.parse.quote(config.SEARCHES[kind])
        for page in range(1, (pages or config.SEARCH_PAGES) + 1):
            url = f"{config.GASTAT_BASE}/en/search?q={q}&sort=createDate-" + (f"&start={page}" if page > 1 else "")
            html = _get(url).decode("utf-8", "replace")
            time.sleep(config.REQUEST_DELAY_S)
            for href, text in links_in(html):
                if "/w/" not in href or classify_title(text) != kind:
                    continue
                period = period_from_title(text)
                if period and (kind, period) not in found:
                    found[(kind, period)] = Publication(kind, text, urllib.parse.urljoin(config.GASTAT_BASE, href),
                                                        period)
    return sorted(found.values(), key=lambda p: (p.kind, p.period))


def xlsx_link(pub_url: str) -> str | None:
    html = _get(pub_url).decode("utf-8", "replace")
    links = [h for h, _ in links_in(html) if "/documents/" in h and ".xlsx" in h.lower()]
    english = [h for h in links if re.search(r"(?:\bEN\b|_EN|EN\.xlsx|EN\+|-EN)", urllib.parse.unquote(h))]
    pick = (english or links or [None])[0]
    return urllib.parse.urljoin(config.GASTAT_BASE, pick) if pick else None


def load_manifest(path: Path = config.MANIFEST) -> dict:
    return json.loads(path.read_text("utf-8")) if path.exists() else {"files": {}}


def save_manifest(m: dict, path: Path = config.MANIFEST) -> None:
    path.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")


def download(pubs: list[Publication], raw_dir: Path = config.RAW, force: bool = False) -> list[Path]:
    """Download workbooks not yet in the manifest. Returns the new file paths."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    new: list[Path] = []
    for pub in pubs:
        key = f"{pub.kind}_{pub.period}"
        dest = raw_dir / f"{key}.xlsx"
        if key in manifest["files"] and dest.exists() and not force:
            continue
        try:
            url = xlsx_link(pub.url)
            time.sleep(config.REQUEST_DELAY_S)
            if not url:
                log.warning("no xlsx attachment on %s", pub.url)
                continue
            data = _get(url, timeout=180)
            time.sleep(config.REQUEST_DELAY_S)
        except OSError as exc:
            log.warning("download failed for %s: %s", key, exc)
            continue
        if not data.startswith(b"PK"):
            log.warning("%s is not an xlsx file; skipped", url)
            continue
        dest.write_bytes(data)
        manifest["files"][key] = {**asdict(pub), "file_url": url, "sha256": hashlib.sha256(data).hexdigest(),
                                  "bytes": len(data), "retrieved_utc": datetime.now(UTC).isoformat(timespec="seconds")}
        new.append(dest)
        log.info("downloaded %s (%d KB)", key, len(data) // 1024)
    save_manifest(manifest)
    return new


def download_postings(raw_dir: Path = config.RAW) -> Path:
    dest = raw_dir / f"postings_{config.POSTINGS_REVISION[:8]}.csv"
    if not dest.exists():
        url = (f"https://huggingface.co/datasets/{config.POSTINGS_REPO}/resolve/"
               f"{config.POSTINGS_REVISION}/{config.POSTINGS_FILE}")
        data = _get(url)
        dest.write_bytes(data)
        m = load_manifest()
        m.setdefault("postings", {})[dest.name] = {"url": url, "sha256": hashlib.sha256(data).hexdigest(),
                                                   "licence": "CC BY 4.0",
                                                   "retrieved_utc": datetime.now(UTC).isoformat(timespec="seconds")}
        save_manifest(m)
    return dest
