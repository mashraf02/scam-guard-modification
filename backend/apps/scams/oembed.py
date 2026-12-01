"""Metadata for submitted links, using only official oEmbed endpoints or permitted page metadata.

Platform     Method                                              Key needed
YouTube      youtube.com/oembed                                  no
TikTok       tiktok.com/oembed                                   no
X            publish.twitter.com/oembed                          no
Reddit       reddit.com/oembed                                   no
Facebook     graph.facebook.com/<v>/oembed_post|oembed_video     META_OEMBED_TOKEN (app token, "oEmbed Read")
Instagram    graph.facebook.com/<v>/instagram_oembed             META_OEMBED_TOKEN
Threads, Telegram, WhatsApp, LinkedIn: no supported method → link only, reviewed by a human.
Websites     page <meta> tags, only where robots.txt allows (webpolicy)
"""
import re
from urllib.parse import parse_qs, urlparse

import requests

from apps.collector.webpolicy import USER_AGENT, Blocked, excerpt, is_no_scrape, page_metadata, polite_get
from apps.sources.credentials import get_credential

HOSTS = {
    "facebook": ("facebook.com", "fb.com", "fb.watch"), "instagram": ("instagram.com",), "tiktok": ("tiktok.com",),
    "youtube": ("youtube.com", "youtu.be"), "x": ("x.com", "twitter.com"), "threads": ("threads.net", "threads.com"),
    "telegram": ("t.me", "telegram.me", "telegram.org"), "whatsapp": ("whatsapp.com", "wa.me"), "reddit": ("reddit.com", "redd.it"),
    "linkedin": ("linkedin.com",),
}


def detect_platform(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    for name, hosts in HOSTS.items():
        if any(host == h or host.endswith("." + h) for h in hosts):
            return name
    return "website" if host else "other"


def youtube_id(url: str) -> str:
    p = urlparse(url)
    if p.hostname and p.hostname.endswith("youtu.be"):
        return p.path.strip("/")[:20]
    if m := re.search(r"/(?:shorts|embed|live)/([\w-]{6,20})", p.path):
        return m.group(1)
    return (parse_qs(p.query).get("v") or [""])[0][:20]


def _oembed(endpoint: str, url: str, **params) -> dict:
    r = requests.get(endpoint, params={"url": url, "format": "json", **params}, timeout=12, headers={"User-Agent": USER_AGENT})
    if r.status_code in (400, 401, 403, 404):
        raise LookupError(f"oEmbed said {r.status_code}: the post may be private, deleted or not embeddable")
    r.raise_for_status()
    return r.json()


def resolve(url: str, platform: str) -> tuple[str, dict]:
    """Returns (metadata_status, metadata). Never raises."""
    try:
        if platform == "youtube":
            d = _oembed("https://www.youtube.com/oembed", url)
            vid = youtube_id(url)
            return "ok", {"title": d.get("title", ""), "author": d.get("author_name", ""), "thumbnail": d.get("thumbnail_url", ""),
                          "video_id": vid, "provider": "YouTube"}
        if platform == "tiktok":
            d = _oembed("https://www.tiktok.com/oembed", url)
            vid = d.get("embed_product_id") or (re.search(r"/video/(\d+)", url) or [None, ""])[1]
            return "ok", {"title": d.get("title", ""), "author": d.get("author_name", ""), "thumbnail": d.get("thumbnail_url", ""),
                          "embed_url": f"https://www.tiktok.com/player/v1/{vid}" if vid else "", "provider": "TikTok"}
        if platform == "x":
            d = _oembed("https://publish.twitter.com/oembed", url, omit_script="true")
            return "ok", {"title": excerpt(d.get("html", ""), 280), "author": d.get("author_name", ""), "provider": "X"}
        if platform == "reddit":
            d = _oembed("https://www.reddit.com/oembed", url)
            return "ok", {"title": d.get("title", ""), "author": d.get("author_name", ""), "provider": "Reddit"}
        if platform in ("facebook", "instagram"):
            token = get_credential("META_OEMBED_TOKEN")
            if not token:
                return "unavailable", {"note": "Facebook/Instagram post previews need a Meta app with oEmbed Read (META_OEMBED_TOKEN)."}
            ep = "instagram_oembed" if platform == "instagram" else ("oembed_video" if re.search(r"/videos?/|fb\.watch|/reel/", url) else "oembed_post")
            d = _oembed(f"https://graph.facebook.com/v21.0/{ep}", url, access_token=token, omitscript="true")
            return "ok", {"title": excerpt(d.get("html", ""), 280), "author": d.get("author_name", ""),
                          "thumbnail": d.get("thumbnail_url", ""), "provider": platform.title()}
        if platform in ("threads", "telegram", "whatsapp", "linkedin") or is_no_scrape(url):
            return "unavailable", {"note": "This platform offers no supported way to read posts. A moderator will open the link."}
        r = polite_get(url)
        if r.status_code >= 400:
            return "failed", {"note": f"The page returned HTTP {r.status_code}."}
        m = page_metadata(r.text, url)
        return "ok", {"title": m["title"], "description": m["description"], "thumbnail": m["image"], "provider": m["site_name"] or urlparse(url).hostname,
                      "final_url": r.url}
    except Blocked as exc:
        return "blocked", {"note": str(exc)}
    except (LookupError, requests.RequestException, ValueError) as exc:
        return "failed", {"note": str(exc)[:200]}
