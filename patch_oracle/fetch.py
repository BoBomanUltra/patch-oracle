"""EXTRACT: download every patch notes page, politely, and keep a local copy."""

import re
import time

import httpx

from patch_oracle import config

BASE = "https://playvalorant.com"
LISTING = f"{BASE}/en-us/news/tags/patch-notes/"
ARTICLE = re.compile(r"/en-us/news/[a-z-]+/(valorant-patch-notes-[a-z0-9-]+)")
HEADERS = {"User-Agent": "patch-oracle (student project)"}


def make_client():
    return httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True)


def find_articles(listing_html):
    """Return {slug: url} for every patch notes link on the listing page."""
    return {m.group(1): BASE + m.group(0) for m in ARTICLE.finditer(listing_html)}


def get_with_retry(client, url, tries=3, wait=1.0):
    """Retry network problems and server errors (5xx). A 4xx is our fault, so stop."""
    for attempt in range(1, tries + 1):
        try:
            response = client.get(url)
            if response.status_code < 500:
                response.raise_for_status()
                return response.text
            error = f"status {response.status_code}"
        except httpx.TransportError as exc:
            error = str(exc)
        if attempt < tries:
            time.sleep(wait * 2 ** (attempt - 1))
    raise RuntimeError(f"gave up on {url}: {error}")


def fetch_all(client, delay=0.3, refresh=False):
    """Download pages we don't have yet. Returns {url: html} and a list of failures."""
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    articles = find_articles(get_with_retry(client, LISTING))
    if not articles:
        raise RuntimeError("no patch notes found on the listing page; the site may have changed")

    pages, failed = {}, []
    for slug, url in articles.items():
        saved = config.RAW_DIR / f"{slug}.html"
        if saved.exists() and not refresh:
            pages[url] = saved.read_text(encoding="utf-8")
            continue
        try:
            html = get_with_retry(client, url)
        except (RuntimeError, httpx.HTTPStatusError) as exc:
            failed.append(f"{slug}: {exc}")
            continue
        saved.write_text(html, encoding="utf-8")
        pages[url] = html
        time.sleep(delay)
    return pages, failed
