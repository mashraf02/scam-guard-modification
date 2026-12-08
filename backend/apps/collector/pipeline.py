"""fetch → extract → detect language → drop irrelevant → de-duplicate → classify → save → publish (rules A/B) → log."""
import logging
import re
from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.classifier import engine
from apps.classifier.extract import clean_title, extract, extractive_summary
from apps.classifier.models import AIClassification
from apps.intelligence.models import ScamCategory, SuspiciousURL, ThreatIntelligence
from apps.news.connectors import canonical, fingerprint
from apps.scams.models import DuplicateRecord, PublishedContent, PublishingPolicy, ScamPost
from apps.sources.models import SourceConnector

from .connectors import ConnectorError, NotConfigured, RateLimited, RawItem, RawURL, Unavailable, get_connector_class
from .connectors.apis import bd_related
from .models import MonitoringTask

log = logging.getLogger("scamguard.collector")
TRUSTED = {"official", "established"}
MAX_BACKOFF = timedelta(hours=24)


def policy() -> PublishingPolicy:
    return PublishingPolicy.objects.get_or_create(pk=1)[0]


def _shingles(text: str) -> set:
    t = re.sub(r"\W+", " ", text.lower()).strip()
    return {t[i:i + 4] for i in range(max(1, len(t) - 3))}


def find_duplicate(raw: RawItem, canon: str, fp: str):
    """Return (post, method, similarity) if this item is already stored, else None."""
    if p := ScamPost.objects.filter(original_url=raw.url).first():
        return p, "url", 1.0
    if raw.video_id and (p := ScamPost.objects.filter(video_id=raw.video_id).first()):
        return p, "url", 1.0
    if p := ScamPost.objects.filter(canonical_url=canon).first():
        return p, "canonical", 1.0
    if p := ScamPost.objects.filter(content_fingerprint=fp).first():
        return p, "fingerprint", 1.0
    mine = _shingles(raw.title)
    if len(mine) < 8:
        return None
    since = timezone.now() - timedelta(days=4)
    for p in ScamPost.objects.filter(collected_at__gte=since).only("id", "original_title")[:800]:
        other = _shingles(p.original_title)
        sim = len(mine & other) / max(1, len(mine | other))
        if sim >= 0.72:
            return p, "similar", round(sim, 3)
    return None


def _categories():
    key = "sg:catmap"
    m = cache.get(key)
    if m is None:
        m = {c.slug: c.pk for c in ScamCategory.objects.filter(is_active=True)}
        cache.set(key, m, 300)
    return m


def decide(connector: SourceConnector, relevance: float, country: str, pol: PublishingPolicy, signals=(), confirmed=False):
    """Publishing rules. Returns (publication_status, label, rule, verification_status).

    A scam-intent signal is required as well as the relevance score: the local model rates general news highly,
    so trust tier + score alone used to publish politics, sport and entertainment.
    """
    if not pol.auto_publish_enabled:
        return "held", "", None, "unverified"
    if pol.bangladesh_only and country != "Bangladesh" and not connector.config.get("bangladesh_source"):
        return "held", "", None, "unverified"
    if not (signals or confirmed):
        return "held", "", None, "unverified"
    if connector.trust_tier in TRUSTED and relevance >= pol.min_relevance_trusted:
        return "published", "source", "A", "unverified"          # Rule A
    if relevance >= pol.min_relevance_ai:
        return "published", "ai_detected", "B", "under_review"    # Rule B
    return "held", "", None, "unverified"


def process_item(connector: SourceConnector, raw: RawItem, task: MonitoringTask, pol: PublishingPolicy, use_llm=False):
    raw.title = clean_title(raw.title)
    if not raw.url or not raw.title or not raw.url.startswith("http"):
        return
    task.fetched += 1
    canon, fp = canonical(raw.url), fingerprint(raw.title)
    dup = find_duplicate(raw, canon, fp)
    if dup:
        kept, method, sim = dup
        task.duplicates += 1
        if kept.original_url != raw.url and not DuplicateRecord.objects.filter(kept=kept, duplicate_url=raw.url).exists():
            DuplicateRecord.objects.create(kept=kept, duplicate_url=raw.url[:1000], duplicate_title=raw.title[:500],
                                           source_name=raw.author[:160] or connector.name, method=method, similarity=sim)
        return

    res = engine.classify(raw.title, raw.description)
    if res.relevance < pol.min_relevance_store:
        task.irrelevant += 1
        return

    summary, method = extractive_summary(raw.title, raw.description), "extractive"
    category_slug, confidence = res.category, res.confidence
    # Explicit scam intent in the text itself; the LLM (when configured) can confirm it instead.
    signals = engine.fraud_signal(f"{raw.title} {raw.description}")
    confirmed = False
    if use_llm and res.relevance < 0.9:
        from apps.classifier.llm import refine

        if (r := refine(raw.title, raw.description, list(_categories()))) is not None:
            if not r.get("is_scam_related"):
                task.irrelevant += 1
                return
            confirmed = True
            if r.get("category"):
                category_slug, confidence = r["category"], max(confidence, r["confidence"])
            if r.get("summary"):
                summary, method = r["summary"].strip(), f"llm:{r['model']}"
    cat_id = _categories().get(category_slug)
    cat = ScamCategory.objects.filter(pk=cat_id).first() if cat_id else None
    attrs = extract(raw.title, raw.description, cat, res.language, res.keyword_hits)
    status, label, rule, verification = decide(connector, res.relevance, attrs["country"], pol, signals, confirmed)

    try:
        with transaction.atomic():
            post = ScamPost.objects.create(
                connector=connector, source_name=(raw.author or connector.name)[:160],
                source_type=connector.platform.kind if connector.platform.kind in dict(ScamPost.SOURCE_TYPES) else "news",
                source_platform=connector.platform.key[:40], author=raw.author[:160],
                original_title=raw.title[:500], generated_title=raw.title[:300], original_description=raw.description,
                ai_summary=summary, summary_method=method if summary else "", original_url=raw.url[:1000],
                canonical_url=canon[:1000], content_fingerprint=fp, published_at=raw.published_at or timezone.now(),
                category=cat, language=res.language, relevance=res.relevance, confidence=confidence, attributes=attrs,
                tags=attrs["keywords"], verification_status=verification, publication_status=status, publish_label=label,
                thumbnail_url=(raw.thumbnail or "")[:1000], video_id=raw.video_id, embeddable=raw.embeddable,
            )
            AIClassification.objects.create(
                post=post, model_name=res.model_name, model_version=res.model_version, language=res.language,
                is_scam_related=res.is_scam_related, relevance=res.relevance, category=cat, confidence=confidence,
                top_categories=res.top, attributes=attrs)
            if status == "published":
                PublishedContent.objects.create(post=post, rule=rule, label=label)
    except IntegrityError:
        task.duplicates += 1
        return
    task.created += 1
    if status == "published":
        task.published += 1
    else:
        task.held += 1


def ingest_url(connector: SourceConnector, raw: RawURL, task: MonitoringTask):
    task.fetched += 1
    is_bd, brand = bd_related(raw.url)
    if connector.config.get("bangladesh_only", True) and not is_bd:
        task.irrelevant += 1
        return
    host = (urlparse(raw.url).hostname or "")[:255]
    feed = raw.extra.get("feed", connector.name)
    obj, created = SuspiciousURL.objects.get_or_create(url=raw.url[:1500], defaults={
        "domain": host, "threat_type": raw.threat_type, "target_brand": raw.target_brand or brand,
        "bangladesh_related": is_bd, "sources": [feed], "is_online": raw.is_online})
    if created:
        task.created += 1
        task.published += 1
    else:
        task.duplicates += 1
        if feed not in obj.sources:
            obj.sources = obj.sources + [feed]
        if raw.is_online is not None:
            obj.is_online = raw.is_online
        obj.save()
    if created or not ThreatIntelligence.objects.filter(suspicious_url=obj, source=feed).exists():
        ThreatIntelligence.objects.create(indicator=raw.url[:1500], indicator_type="url", source=feed,
                                          threat_type=raw.threat_type, raw=raw.extra, suspicious_url=obj)


def _alert_admins(connector: SourceConnector, message: str):
    from apps.notifications.models import notify

    from django.db.models import Q

    for u in get_user_model().objects.filter(Q(is_staff=True) | Q(role="admin"), is_active=True):
        notify(u, "connector_down", f"Connector stopped: {connector.name}", message[:400], "/control/sources")
    log.error("Connector %s stopped working: %s", connector.name, message)


def run_connector(connector_id: int, triggered_by="schedule") -> MonitoringTask | None:
    """Run one connector. Safe to call concurrently: a cache lock stops overlapping runs of the same connector."""
    lock = f"sg:connector-lock:{connector_id}"
    if not cache.add(lock, 1, timeout=60 * 30):
        log.info("Connector %s already running, skipped", connector_id)
        return None
    try:
        return _run(SourceConnector.objects.select_related("platform").get(pk=connector_id), triggered_by)
    finally:
        cache.delete(lock)


def _run(c: SourceConnector, triggered_by: str) -> MonitoringTask:
    now = timezone.now()
    task = MonitoringTask.objects.create(connector=c, triggered_by=triggered_by, attempt=c.consecutive_failures + 1)
    c.last_run_at = now
    impl = None
    try:
        impl = get_connector_class(c.connector_type)(c)
        impl.check_ready()
        pol = policy()
        use_llm = settings.AI_PROVIDER in ("anthropic", "ollama") and c.config.get("llm_refine", True)
        limit = int(c.config.get("max_items", 150))
        for i, item in enumerate(impl.fetch() or []):
            if i >= limit:
                break
            if isinstance(item, RawURL):
                ingest_url(c, item, task)
            else:
                process_item(c, item, task, pol, use_llm=use_llm)
        task.status = "partial" if impl.failed else "success"
        c.status, c.status_detail, c.last_error = "active", "", ""
        c.consecutive_failures, c.alert_sent, c.last_success_at = 0, False, timezone.now()
        c.next_run_at = now + timedelta(minutes=c.interval_minutes)
    except Unavailable as exc:
        task.status, task.message = "pending_configuration", str(exc)
        c.status, c.status_detail, c.next_run_at = "unavailable", str(exc)[:500], now + timedelta(days=7)
    except NotConfigured as exc:
        task.status, task.message = "pending_configuration", str(exc)
        # Re-check every interval: a key added to .env is picked up on the next run, no manual step needed.
        c.status, c.status_detail = "pending_configuration", str(exc)[:500]
        c.next_run_at = now + timedelta(minutes=max(60, c.interval_minutes))
    except RateLimited as exc:
        task.status, task.message = "rate_limited", f"{exc} – retry in {exc.retry_after}s"
        c.next_run_at = now + timedelta(seconds=max(60, exc.retry_after))
    except Exception as exc:  # ConnectorError or anything unexpected: isolate, back off, never crash the worker
        msg = str(exc) if isinstance(exc, ConnectorError) else f"{type(exc).__name__}: {exc}"
        log.exception("Connector %s failed", c.name) if not isinstance(exc, ConnectorError) else log.warning(msg)
        task.status, task.message = "failed", msg[:2000]
        c.consecutive_failures += 1
        c.last_error = msg[:800]
        backoff = min(timedelta(minutes=c.interval_minutes) * (2 ** min(c.consecutive_failures, 6)), MAX_BACKOFF)
        c.next_run_at = now + (timedelta(minutes=2 * c.consecutive_failures) if c.consecutive_failures <= c.max_retries else backoff)
        if c.consecutive_failures >= settings.CONNECTOR_ALERT_AFTER_FAILURES:
            c.status, c.status_detail = "error", msg[:500]
            if not c.alert_sent:
                _alert_admins(c, msg)
                c.alert_sent = True
    finally:
        if impl is not None:
            task.requests, task.failed_requests = impl.requests, impl.failed
            c.total_failed_requests += impl.failed
            if impl.quota_used:
                c.add_quota(impl.quota_used, impl.daily_limit, impl.quota_unit)
        c.total_collected += task.created
        c.total_published += task.published
        task.finished_at = timezone.now()
        task.save()
        c.save()
    return task


def due_connectors():
    now = timezone.now()
    from django.db.models import Q

    return SourceConnector.objects.filter(enabled=True).exclude(status="disabled").filter(
        Q(next_run_at__isnull=True) | Q(next_run_at__lte=now)).values_list("id", flat=True)
