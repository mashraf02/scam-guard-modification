from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers as _s
from django.db.models import Q
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.awareness.models import AwarenessArticle
from apps.community.models import Post
from apps.core.models import PUBLIC_STATUSES, ReviewStatus
from apps.core.redaction import redact
from apps.intelligence.models import ScamCategory, ScamIntelligence
from apps.news.models import NewsArticle
from apps.recovery.models import RecoveryGuide
from apps.video.models import VideoItem


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def search(request):
    q = request.query_params.get("q", "").strip()[:100]
    if len(q) < 2:
        return Response({"query": q, "results": {}})

    def hit(qs, fields):
        cond = Q()
        for f in fields:
            cond |= Q(**{f"{f}__icontains": q})
        return qs.filter(cond)[:6]

    cats = ScamCategory.objects.filter(is_active=True)
    cat_hits = [c for c in cats if q.lower() in (c.name + c.short + " ".join(c.keywords)).lower()][:6]
    return Response({"query": q, "results": {
        "categories": [{"title": c.name, "subtitle": c.short, "url": f"/scams/{c.slug}"} for c in cat_hits],
        "intelligence": [{"title": i.title, "subtitle": i.summary[:140], "url": f"/intelligence/{i.pk}"}
                         for i in hit(ScamIntelligence.objects.filter(review_status=ReviewStatus.APPROVED), ["title", "summary"])],
        "guides": [{"title": a.title, "subtitle": a.summary, "url": f"/awareness/{a.slug}"}
                   for a in hit(AwarenessArticle.objects.filter(is_published=True), ["title", "summary", "body"])],
        "recovery": [{"title": g.title, "subtitle": g.summary, "url": f"/recovery/{g.slug}"}
                     for g in hit(RecoveryGuide.objects.filter(is_published=True), ["title", "summary"])],
        "posts": [{"title": redact(p.title) or redact(p.body)[:80], "subtitle": redact(p.body)[:140],
                   "url": f"/community/{p.pk}"} for p in hit(Post.objects.filter(status__in=PUBLIC_STATUSES), ["title", "body"])],
        "news": [{"title": n.title, "subtitle": n.publisher, "url": n.url, "external": True}
                 for n in hit(NewsArticle.objects.filter(review_status=ReviewStatus.APPROVED, is_scam_related=True), ["title", "ai_summary"])],
        "videos": [{"title": v.title, "subtitle": v.channel_title, "url": f"/videos?v={v.video_id}"}
                   for v in hit(VideoItem.objects.filter(review_status=ReviewStatus.APPROVED), ["title", "channel_title"])],
    }})
