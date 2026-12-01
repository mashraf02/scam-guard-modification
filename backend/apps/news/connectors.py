"""News source connectors. Only permitted collection methods: RSS feeds and configured publisher APIs."""
import hashlib
import os
import re
from datetime import datetime, timedelta
from datetime import timezone as dt_tz
from html import unescape
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import feedparser
import requests
from django.utils import timezone

from apps.core.models import ReviewStatus
from apps.intelligence.classify import is_scam_related

from .models import NewsArticle, NewsIngestionRun

UA = "ScamGuardBot/1.0 (+public-awareness aggregator; respects robots and publisher terms)"
TRACKING = re.compile(r"^(utm_|fbclid|gclid|ref$|ref_src)")


class NotConfigured(Exception):
    pass


def clean(text):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def canonical(url):
    p = urlparse(url)
    q = [(k, v) for k, v in parse_qsl(p.query) if not TRACKING.match(k)]
    return urlunparse((p.scheme, p.netloc.lower(), p.path.rstrip("/"), "", urlencode(q), ""))


def fingerprint(title):
    norm = re.sub(r"[^\w]+", " ", (title or "").lower()).strip()
    return hashlib.sha1(norm.encode()).hexdigest()


def _rss_items(source):
    resp = requests.get(source.rss_url, headers={"User-Agent": UA}, timeout=20)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    if feed.bozo and not feed.entries:
        raise ValueError(f"Feed could not be parsed: {feed.bozo_exception}")
    for e in feed.entries:
        tm = e.get("published_parsed") or e.get("updated_parsed")
        img = ""
        for key in ("media_content", "media_thumbnail"):
            if e.get(key):
                img = e[key][0].get("url", "")
                break
        yield {
            "title": clean(e.get("title")), "url": e.get("link", ""),
            "description": clean(e.get("summary"))[:600],
            "published_at": datetime(*tm[:6], tzinfo=dt_tz.utc) if tm else None,
            "image_url": img, "publisher": (e.get("source") or {}).get("title") or source.name,
        }


def _api_items(source):
    cfg = source.api_config or {}
    endpoint, key_env = cfg.get("endpoint"), cfg.get("key_env")
    if not endpoint:
        raise NotConfigured("Publisher API endpoint isn't configured.")
    headers = {"User-Agent": UA}
    if key_env:
        key = os.getenv(key_env)
        if not key:
            raise NotConfigured(f"Environment variable {key_env} is not set.")
        headers[cfg.get("key_header", "Authorization")] = cfg.get("key_prefix", "") + key
    data = requests.get(endpoint, headers=headers, timeout=20).json()
    for part in cfg.get("items_path", "").split("."):
        data = data.get(part, []) if part else data
    f = cfg.get("fields", {})
    for it in data:
        yield {"title": clean(it.get(f.get("title", "title"))), "url": it.get(f.get("url", "url"), ""),
               "description": clean(it.get(f.get("description", "description")))[:600],
               "published_at": None, "image_url": it.get(f.get("image", "image"), "") or "",
               "publisher": source.name}


def ingest(source) -> NewsIngestionRun:
    from apps.ai_assistant.tasks import enrich_news_task

    if not source.is_active:
        raise NotConfigured("Source is disabled.")
    if source.method == "manual":
        raise NotConfigured("This source is manual-entry only.")
    if source.method == "rss" and not source.rss_url:
        raise NotConfigured("RSS URL is missing.")
    run = NewsIngestionRun.objects.create(source=source)
    try:
        items = list(_rss_items(source) if source.method == "rss" else _api_items(source))
        run.fetched = len(items)
        recent = timezone.now() - timedelta(days=7)
        for it in items:
            if not it["url"] or not it["title"]:
                run.skipped += 1
                continue
            if source.scam_filter and not is_scam_related(f"{it['title']} {it['description']}"):
                run.skipped += 1
                continue
            canon = canonical(it["url"])
            fp = fingerprint(it["title"])
            if NewsArticle.objects.filter(url=it["url"][:800]).exists() or \
                    NewsArticle.objects.filter(canonical_url=canon[:800]).exists():
                run.duplicates += 1
                continue
            dup = NewsArticle.objects.filter(fingerprint=fp, created_at__gte=recent).first()
            auto = source.auto_publish and source.trust_level == "high" and not dup
            art = NewsArticle.objects.create(
                source=source, publisher=it["publisher"][:120], title=it["title"][:400], url=it["url"][:800],
                canonical_url=canon[:800], description=it["description"], image_url=it["image_url"][:800],
                published_at=it["published_at"], fingerprint=fp, duplicate_of=dup,
                review_status=ReviewStatus.REJECTED if dup else (ReviewStatus.APPROVED if auto else ReviewStatus.PENDING),
            )
            if dup:
                run.duplicates += 1
            else:
                run.created += 1
                enrich_news_task.delay(str(art.pk))
        run.status = "success"
        source.last_error = ""
    except NotConfigured:
        run.delete()
        raise
    except Exception as exc:
        run.status, run.error = "error", str(exc)[:2000]
        source.last_error = str(exc)[:500]
        raise
    finally:
        if run.pk:
            run.finished_at = timezone.now()
            run.save()
        source.last_run_at = timezone.now()
        source.save(update_fields=["last_run_at", "last_error"])
    return run
