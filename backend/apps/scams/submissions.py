"""Public link submissions: intake, enrichment, classification and moderator decisions (rule C)."""
import hashlib
import secrets

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.ai_assistant.analyzer import url_signals
from apps.classifier import engine
from apps.classifier.extract import extract
from apps.core.redaction import redact
from apps.intelligence.models import ScamCategory, SuspiciousURL
from apps.news.connectors import canonical, fingerprint

from .models import LinkSubmission, PublishedContent, ScamPost
from .oembed import detect_platform, resolve, youtube_id

OPEN = ("pending", "under_review")


def new_code():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        c = "LS-" + "".join(secrets.choice(alphabet) for _ in range(6))
        if not LinkSubmission.objects.filter(code=c).exists():
            return c


def ip_hash(ip: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}:{ip}".encode()).hexdigest() if ip else ""


def create(url: str, description: str, *, category=None, user=None, email="", ip="", consent=False):
    """Returns (submission, created). The same URL while still open just increases its counter."""
    canon = canonical(url)
    with transaction.atomic():
        existing = LinkSubmission.objects.select_for_update().filter(canonical_url=canon, status__in=OPEN).first()
        if existing:
            existing.submission_count += 1
            if description and description not in existing.description and len(existing.description) < 2500:
                existing.description = f"{existing.description}\n\n— Another submitter: {description}"[:3000]
            existing.save(update_fields=["submission_count", "description"])
            return existing, False
        sub = LinkSubmission.objects.create(
            code=new_code(), url=url, canonical_url=canon, platform=detect_platform(url), description=description,
            category=category, submitter=user if getattr(user, "is_authenticated", False) else None, contact_email=email,
            ip_hash=ip_hash(ip), consent=consent)
    return sub, True


def process(sub: LinkSubmission) -> LinkSubmission:
    """Fetch permitted metadata, classify (Bangla/English), score link warning signs. Never publishes."""
    status, meta = resolve(sub.url, sub.platform)
    sub.metadata_status, sub.metadata = status, meta
    title = meta.get("title", "")
    res = engine.classify(title, f"{sub.description} {meta.get('description', '')}")
    sub.relevance, sub.language = res.relevance, res.language
    sub.suggested_category = ScamCategory.objects.filter(slug=res.category).first() if res.category else None
    sub.attributes = extract(title, sub.description, sub.suggested_category, res.language, res.keyword_hits)
    sub.url_signals = url_signals(sub.url) if sub.platform == "website" else []
    if sub.status == "pending":
        sub.status = "under_review"
    sub.processed_at = timezone.now()
    sub.save()
    return sub


def approve(sub: LinkSubmission, user, *, title="", summary="", category_slug="", note=""):
    """Moderator approval → published community report with the original link. Personal data is redacted."""
    cat = ScamCategory.objects.filter(slug=category_slug).first() if category_slug else (sub.category or sub.suggested_category)
    meta = sub.metadata or {}
    title = (title or meta.get("title") or sub.description.split("\n")[0])[:300]
    summary = redact(summary or sub.description)[:1200]
    existing = ScamPost.objects.filter(original_url=sub.url[:1000]).first()
    with transaction.atomic():
        post = existing or ScamPost.objects.create(
            source_name=f"{dict(LinkSubmission.PLATFORMS).get(sub.platform, 'Link')} · reported by ScamGuard users",
            source_type="community" if sub.platform != "website" else "threat_intel", source_platform=f"submission-{sub.platform}"[:40],
            author=meta.get("author", "")[:160], original_title=title, generated_title=redact(title)[:300],
            original_description="", ai_summary=summary, summary_method="submission", original_url=sub.url[:1000],
            canonical_url=sub.canonical_url[:1000], content_fingerprint=fingerprint(title), published_at=sub.created_at,
            category=cat, language=sub.language or "en", relevance=sub.relevance, confidence=sub.relevance,
            attributes=sub.attributes, verification_status="unverified", publication_status="published",
            publish_label="community", thumbnail_url=(meta.get("thumbnail") or "")[:1000],
            video_id=meta.get("video_id") or (youtube_id(sub.url) if sub.platform == "youtube" else ""),
            embed_url=(meta.get("embed_url") or "")[:500], embeddable=True)
        if not existing:
            PublishedContent.objects.create(post=post, rule="C", label="community", published_by=user)
        if sub.platform == "website":
            u, _ = SuspiciousURL.objects.get_or_create(url=sub.url[:1500], defaults={
                "domain": (sub.url.split("/")[2] if "://" in sub.url else "")[:255], "threat_type": "scam",
                "bangladesh_related": True, "sources": ["ScamGuard users"], "note": "Reported by users, reviewed by a moderator"})
            if "ScamGuard users" not in u.sources:
                u.sources = u.sources + ["ScamGuard users"]
                u.save()
        if cat:
            from apps.classifier.models import TrainingExample

            TrainingExample.objects.create(text=f"{title}. {sub.description[:600]}", language=(sub.language or "en")[:6],
                                           category=cat, source="admin")
        sub.status, sub.post, sub.moderator, sub.moderator_note, sub.reviewed_at = "approved", post, user, note, timezone.now()
        sub.save()
    return post


def close(sub: LinkSubmission, user, status: str, note="", duplicate_of=None, not_scam=False):
    sub.status, sub.moderator, sub.moderator_note, sub.reviewed_at = status, user, note, timezone.now()
    if duplicate_of:
        sub.post = duplicate_of
    sub.save()
    if status == "rejected" and not_scam and sub.description:
        from apps.classifier.models import TrainingExample

        TrainingExample.objects.create(text=sub.description[:600], language=(sub.language or "en")[:6], category=None, source="admin")
    return sub
