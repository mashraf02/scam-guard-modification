"""Source-grounded enrichment of collected news and videos.

The model only sees the publisher's title and excerpt. If that isn't enough to explain the scam, it must say so,
and we store no summary rather than an invented one.
"""
from django.utils import timezone

from apps.core.models import ReviewStatus
from apps.intelligence.classify import classify, is_scam_related
from apps.intelligence.models import ScamCategory, ScamIntelligence

from .providers import AIUnavailable, get_provider

SYSTEM = (
    "You classify and summarise source material about scams in Bangladesh for a public-awareness site. "
    "Use ONLY the title and excerpt provided. Do not add facts, names, numbers or places that are not in them. "
    "Do not name or accuse individuals. If the excerpt is too thin to explain how the scam works, set "
    "insufficient_evidence to true and leave summary empty."
)


def _prompt(title, text, cats):
    return (
        f"Categories: {', '.join(cats)}\n\nTITLE: {title}\nEXCERPT: {text[:1500]}\n\n"
        'Return {"is_scam_related": bool, "category": "<slug or empty>", "insufficient_evidence": bool, '
        '"summary": "<= 70 words, English", "warning_signs": ["..."], "prevention": ["..."]}'
    )


def enrich(title: str, text: str) -> dict:
    cats = list(ScamCategory.objects.filter(is_active=True))
    slugs = [c.slug for c in cats]
    base = {
        "is_scam_related": is_scam_related(f"{title} {text}"),
        "category": classify(f"{title} {text}", cats),
        "summary": "", "warning_signs": [], "prevention": [], "model": "", "ai": False,
    }
    provider = get_provider()
    if not provider.available:
        return base
    try:
        data = provider.complete_json(SYSTEM, _prompt(title, text, slugs))
    except AIUnavailable:
        return base
    cat = next((c for c in cats if c.slug == data.get("category")), base["category"])
    insufficient = bool(data.get("insufficient_evidence"))
    return {
        "is_scam_related": bool(data.get("is_scam_related", base["is_scam_related"])),
        "category": cat,
        "summary": "" if insufficient else str(data.get("summary", ""))[:900],
        "warning_signs": [] if insufficient else [str(x)[:160] for x in (data.get("warning_signs") or [])[:5]],
        "prevention": [] if insufficient else [str(x)[:160] for x in (data.get("prevention") or [])[:5]],
        "model": provider.model, "ai": True,
    }


def _intel_from(obj, kind, result, ref):
    if not (result["ai"] and result["summary"] and result["is_scam_related"]):
        return
    if ScamIntelligence.objects.filter(**{kind: obj}).exists():
        return
    ScamIntelligence.objects.create(
        title=obj.title[:200], summary=result["summary"], category=result["category"],
        warning_signs=result["warning_signs"], prevention=result["prevention"],
        source_type="news" if kind == "news_article" else "video", source_refs=[ref],
        source_date=obj.published_at.date() if obj.published_at else None, ai_generated=True,
        ai_model=result["model"], generated_at=timezone.now(), review_status=ReviewStatus.PENDING, **{kind: obj},
    )


def enrich_news(article):
    r = enrich(article.title, article.description)
    article.is_scam_related = r["is_scam_related"]
    article.category = r["category"]
    article.ai_summary, article.warning_signs, article.prevention = r["summary"], r["warning_signs"], r["prevention"]
    if r["ai"]:
        article.ai_model, article.ai_generated_at = r["model"], timezone.now()
    article.save()
    _intel_from(article, "news_article", r, {"title": article.title, "url": article.url,
                                             "publisher": article.publisher,
                                             "date": article.published_at.date().isoformat() if article.published_at else None})


def enrich_video(video):
    r = enrich(video.title, video.description)
    video.is_scam_related = r["is_scam_related"]
    video.category = r["category"]
    video.ai_summary, video.warning_signs = r["summary"], r["warning_signs"]
    if r["ai"]:
        video.ai_model = r["model"]
    video.save()
    _intel_from(video, "video", r, {"title": video.title, "url": video.url, "publisher": video.channel_title,
                                    "date": video.published_at.date().isoformat() if video.published_at else None})
