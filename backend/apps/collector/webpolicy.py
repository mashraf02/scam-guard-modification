"""Compliance layer for every direct web request ScamGuard makes outside an official API.

* robots.txt is fetched once per host (cached 12 h) and obeyed, including Crawl-delay.
* Requests to one host are spaced out (Crawl-delay, or MIN_DELAY seconds) across all workers via the cache.
* Some platforms forbid automated collection in their terms or sit behind logins: they are NEVER fetched here.
  Only their official oEmbed / API endpoints are used, elsewhere.
* Only metadata is kept from pages (title, description, dates, image): never full article text.
"""
import logging
import re
import time
from html import unescape
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from django.core.cache import cache

log = logging.getLogger("scamguard.webpolicy")
USER_AGENT = "ScamGuardBot/1.0 (+public-interest scam awareness; respects robots.txt and rate limits)"
BOT_NAME = "ScamGuardBot"
MIN_DELAY = 5.0          # seconds between requests to one host when robots.txt sets nothing
MAX_EXCERPT = 400        # characters of publisher-provided description we keep
MAX_BYTES = 2_000_000    # never download more than this from one page

# Login-walled or terms-restricted platforms. We only use their official endpoints (oEmbed / API).
NO_SCRAPE = {
    "facebook.com", "fb.com", "fb.watch", "instagram.com", "threads.net", "tiktok.com", "x.com", "twitter.com",
    "linkedin.com", "quora.com", "whatsapp.com", "telegram.org", "t.me", "messenger.com", "snapchat.com",
    "pinterest.com", "youtube.com", "youtu.be", "google.com", "bing.com",
}


class Blocked(Exception):
    """The request is not allowed (robots.txt, platform terms or a disallowed scheme)."""


def registrable(host: str) -> str:
    parts = (host or "").lower().strip(".").split(".")
    return ".".join(parts[-3:]) if len(parts) >= 3 and parts[-2] in ("com", "co", "org", "net", "gov", "ac", "edu") and len(parts[-1]) == 2 \
        else ".".join(parts[-2:])


def is_no_scrape(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in NO_SCRAPE)


def _robots(base: str) -> tuple[RobotFileParser, float]:
    key = f"sg:robots:{base}"
    cached = cache.get(key)
    if cached is not None:
        lines, delay = cached
    else:
        lines, delay = [], None
        try:
            r = requests.get(f"{base}/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=10)
            if r.status_code in (401, 403):
                lines = ["User-agent: *", "Disallow: /"]          # access denied → treat as disallow all
            elif r.ok:
                lines = r.text.splitlines()
        except requests.RequestException:
            lines = []                                             # unreachable robots.txt → allowed (RFC 9309)
        rp = RobotFileParser()
        rp.parse(lines)
        delay = rp.crawl_delay(BOT_NAME) or rp.crawl_delay("*")
        cache.set(key, (lines, delay), 12 * 3600)
    rp = RobotFileParser()
    rp.parse(lines)
    return rp, float(delay or MIN_DELAY)


def sitemaps_from_robots(url: str) -> list[str]:
    p = urlparse(url)
    rp, _ = _robots(f"{p.scheme}://{p.netloc}")
    return list(rp.site_maps() or [])


def check_allowed(url: str):
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise Blocked("Only http(s) URLs are fetched.")
    if is_no_scrape(url):
        raise Blocked(f"{p.hostname} is never scraped (platform terms / login wall). Use its official API or oEmbed.")
    rp, delay = _robots(f"{p.scheme}://{p.netloc}")
    if not rp.can_fetch(BOT_NAME, url):
        raise Blocked(f"robots.txt disallows {p.path or '/'} on {p.hostname}")
    return delay


def _wait_turn(host: str, delay: float):
    """Space requests to one host across all workers. Waits at most 30 s, otherwise skips (never hammers)."""
    key = f"sg:host-next:{host}"
    for _ in range(30):
        now = time.time()
        nxt = cache.get(key) or 0
        if now >= nxt and cache.add(f"{key}:lock", 1, timeout=max(1, int(delay))):
            cache.set(key, now + delay, int(delay) + 60)
            return
        time.sleep(min(1.0, max(0.1, nxt - now)))
    raise Blocked(f"Rate limit for {host}: try again on the next run.")


def polite_get(url: str, *, timeout=20, accept="text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"):
    """GET a public page with robots.txt + rate limiting. Raises Blocked or requests exceptions."""
    delay = check_allowed(url)
    _wait_turn((urlparse(url).hostname or "").lower(), delay)
    r = requests.get(url, headers={"User-Agent": USER_AGENT, "Accept": accept, "Accept-Language": "bn,en;q=0.8"},
                     timeout=timeout, stream=True, allow_redirects=True)
    if r.url != url and is_no_scrape(r.url):
        r.close()
        raise Blocked("Redirected to a platform that is never scraped.")
    body = b""
    for chunk in r.iter_content(65536):
        body += chunk
        if len(body) > MAX_BYTES:
            break
    r._content = body
    return r


# ---------------- metadata extraction (no full text)
META = re.compile(r'<meta\s+[^>]*?(?:property|name|itemprop)\s*=\s*["\']([^"\']+)["\'][^>]*?content\s*=\s*["\']([^"\']*)["\']', re.I | re.S)
META_REV = re.compile(r'<meta\s+[^>]*?content\s*=\s*["\']([^"\']*)["\'][^>]*?(?:property|name|itemprop)\s*=\s*["\']([^"\']+)["\']', re.I | re.S)
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
CANON = re.compile(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)["\']', re.I)


def excerpt(text: str, n=MAX_EXCERPT) -> str:
    t = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + "…"


def page_metadata(html: str, url: str) -> dict:
    head = html[:200_000]
    m = {k.lower(): unescape(v.strip()) for k, v in META.findall(head)}
    m.update({k.lower(): unescape(v.strip()) for v, k in META_REV.findall(head) if k.lower() not in m})
    t = TITLE.search(head)
    c = CANON.search(head)
    return {
        "title": excerpt(m.get("og:title") or m.get("twitter:title") or (t.group(1) if t else ""), 300),
        "description": excerpt(m.get("og:description") or m.get("description") or m.get("twitter:description") or ""),
        "image": urljoin(url, m.get("og:image") or m.get("twitter:image") or "") if (m.get("og:image") or m.get("twitter:image")) else "",
        "published": m.get("article:published_time") or m.get("datepublished") or m.get("pubdate") or "",
        "site_name": m.get("og:site_name", ""),
        "canonical": urljoin(url, c.group(1)) if c else "",
        "lang": (re.search(r'<html[^>]+lang=["\']([a-zA-Z-]+)', head) or [None, ""])[1],
    }
