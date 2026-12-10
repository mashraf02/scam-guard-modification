"""Public feed of collected scam intelligence + moderator review of AI decisions."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, F, Max, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.classifier.data.taxonomy import GROUPS
from apps.classifier.models import TrainingExample
from apps.core.permissions import IsModerator
from apps.intelligence.models import ScamCategory, SuspiciousURL
from apps.intelligence.views import CategoryMiniSerializer
from apps.moderation.services import audit

from .models import AdminReview, DuplicateRecord, PublishedContent, ScamPost

SECTIONS = {
    "alerts": Q(),
    "news": Q(source_type__in=["news", "tv", "search", "government"]) & Q(video_id=""),
    "social": Q(source_type__in=["social", "messaging", "community"]),
    "videos": ~Q(video_id=""),
    "official": Q(source_type="government"),
    **{k: Q(category__slug__in=v) for k, v in GROUPS.items() if k != "social"},  # "social" = social-media sources
}


class DuplicateSerializer(serializers.ModelSerializer):
    class Meta:
        model = DuplicateRecord
        fields = ["duplicate_url", "duplicate_title", "source_name", "method", "similarity"]


class FeedSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source="generated_title")
    summary = serializers.CharField(source="ai_summary")
    url = serializers.CharField(source="original_url")
    category = CategoryMiniSerializer(read_only=True)
    label = serializers.CharField(source="publish_label")
    also_reported_by = serializers.SerializerMethodField()

    class Meta:
        model = ScamPost
        fields = ["id", "title", "original_title", "summary", "summary_method", "url", "source_name", "source_type",
                  "source_platform", "author", "published_at", "collected_at", "category", "language", "relevance",
                  "confidence", "label", "verification_status", "attributes", "tags", "thumbnail_url", "video_id",
                  "embeddable", "embed_url", "is_demo", "also_reported_by", "evidence_refs"]

    def get_also_reported_by(self, obj) -> list[str]:
        return sorted({d.source_name for d in obj.duplicates.all() if d.source_name and d.source_name != obj.source_name})[:6]


class FeedViewSet(viewsets.ReadOnlyModelViewSet):
    """Published items only. Every item carries its original source link."""

    serializer_class = FeedSerializer
    permission_classes = [AllowAny]

    @extend_schema(parameters=[OpenApiParameter(n, str) for n in
                               ["section", "category", "source_type", "platform", "language", "label", "q", "verified"]])
    def list(self, request, *a, **kw):
        return super().list(request, *a, **kw)

    def get_queryset(self):
        qs = (ScamPost.objects.filter(publication_status="published").select_related("category")
              .prefetch_related("duplicates"))
        p = self.request.query_params
        if (s := p.get("section")) in SECTIONS:
            qs = qs.filter(SECTIONS[s])
        if c := p.get("category"):
            qs = qs.filter(category__slug=c)
        if t := p.get("source_type"):
            qs = qs.filter(source_type__in=t.split(","))
        if pl := p.get("platform"):
            qs = qs.filter(source_platform=pl)
        if lang := p.get("language"):
            qs = qs.filter(language__startswith=lang)
        if lab := p.get("label"):
            qs = qs.filter(publish_label=lab)
        if p.get("verified") == "1":
            qs = qs.filter(verification_status="verified")
        if q := p.get("q", "").strip():
            qs = qs.filter(Q(generated_title__icontains=q) | Q(ai_summary__icontains=q) | Q(source_name__icontains=q))
        return qs.order_by("-published_at", "-collected_at")


def _mini(posts):
    return FeedSerializer(posts, many=True).data


@extend_schema(responses=inline_serializer("FeedHome", {"blocks": serializers.DictField()}))
@api_view(["GET"])
@permission_classes([AllowAny])
def feed_home(request):
    """All homepage blocks in one request. Only real collected data; empty lists when nothing was collected yet."""
    from apps.awareness.models import AwarenessArticle
    from apps.reports.models import ScamReport

    pub = ScamPost.objects.filter(publication_status="published").select_related("category").prefetch_related("duplicates")
    # Newest story first, by the article's own date (a backfilled old article never outranks today's news).
    newest = pub.order_by(F("published_at").desc(nulls_last=True), "-collected_at")
    week = timezone.now() - timedelta(days=7)
    trending = (pub.filter(collected_at__gte=week, category__isnull=False).values("category__slug", "category__name",
                "category__icon", "category__color").annotate(n=Count("id")).order_by("-n")[:8])
    # One card per source name (a source can appear under several source types).
    by_source = list(pub.values("source_name").annotate(n=Count("id"), source_type=Max("source_type")).order_by("-n")[:8])
    for s in by_source:
        s["latest"] = _mini(newest.filter(source_name=s["source_name"])[:2])
    reported = (ScamReport.objects.exclude(status__in=["rejected", "archived"]).values("category__slug", "category__name")
                .annotate(n=Count("id")).order_by("-n")[:6])
    urls = SuspiciousURL.objects.filter(is_published=True, bangladesh_related=True).order_by("-first_seen")[:8]
    return Response({
        "counts": {"published": pub.count(), "last_24h": pub.filter(collected_at__gte=timezone.now() - timedelta(days=1)).count(),
                   "sources": pub.values("source_name").distinct().count(),
                   "suspicious_urls": SuspiciousURL.objects.filter(is_published=True, bangladesh_related=True).count()},
        "latest": _mini(newest[:9]),
        "ai_detected": _mini(newest.filter(publish_label="ai_detected")[:6]),
        "official": _mini(newest.filter(source_type="government")[:4]),
        "news": _mini(newest.filter(SECTIONS["news"])[:6]),
        "videos": _mini(newest.exclude(video_id="").filter(embeddable=True)[:6]),
        "social": _mini(newest.filter(SECTIONS["social"])[:6]),
        "trending_categories": [{"slug": t["category__slug"], "name": t["category__name"], "icon": t["category__icon"],
                                 "color": t["category__color"], "count": t["n"]} for t in trending],
        "by_source": by_source,
        "most_reported": [{"slug": r["category__slug"], "name": r["category__name"], "count": r["n"]} for r in reported],
        "suspicious_urls": [{"defanged": u.defanged, "domain": u.domain, "threat_type": u.threat_type,
                             "target_brand": u.target_brand, "first_seen": u.first_seen, "sources": u.sources} for u in urls],
        "awareness": list(AwarenessArticle.objects.filter(is_published=True).order_by("-is_featured", "-created_at")
                          .values("slug", "title", "summary", "kind")[:4]),
    })


@extend_schema(responses=inline_serializer("FeedStats", {"by_category": serializers.ListField()}))
@api_view(["GET"])
@permission_classes([AllowAny])
def feed_stats(request):
    """Aggregates of collected items (counts only, computed from stored records)."""
    from django.db.models.functions import TruncDate

    pub = ScamPost.objects.filter(publication_status="published")
    since = timezone.now() - timedelta(days=int(request.query_params.get("days", 30)))
    recent = pub.filter(collected_at__gte=since)
    return Response({
        "total": pub.count(), "window_days": (timezone.now() - since).days,
        "by_category": list(recent.filter(category__isnull=False).values("category__slug", "category__name", "category__color")
                            .annotate(n=Count("id")).order_by("-n")),
        "by_source_type": list(recent.values("source_type").annotate(n=Count("id")).order_by("-n")),
        "by_language": list(recent.values("language").annotate(n=Count("id")).order_by("-n")),
        "by_label": list(recent.values("publish_label").annotate(n=Count("id"))),
        "per_day": [{"date": r["d"].isoformat(), "n": r["n"]} for r in
                    recent.annotate(d=TruncDate("collected_at")).values("d").annotate(n=Count("id")).order_by("d")],
        "top_sources": list(recent.values("source_name").annotate(n=Count("id")).order_by("-n")[:10]),
    })


# ---------------- Moderator review
class ReviewSerializer(FeedSerializer):
    publication_status = serializers.CharField(read_only=True)
    original_description = serializers.CharField(read_only=True)
    connector_name = serializers.CharField(source="connector.name", default="", read_only=True)
    trust_tier = serializers.CharField(source="connector.trust_tier", default="", read_only=True)
    top_categories = serializers.SerializerMethodField()

    class Meta(FeedSerializer.Meta):
        fields = FeedSerializer.Meta.fields + ["publication_status", "original_description", "connector_name",
                                               "trust_tier", "top_categories", "canonical_url"]

    def get_top_categories(self, obj) -> list:
        c = obj.classifications.order_by("-created_at").first()
        return c.top_categories if c else []


class ReviewActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=[a for a, _ in AdminReview.ACTIONS])
    category = serializers.SlugField(required=False)
    summary = serializers.CharField(required=False, allow_blank=True, max_length=1200)
    title = serializers.CharField(required=False, max_length=300)
    evidence = serializers.ListField(child=serializers.CharField(max_length=500), required=False)
    duplicate_of = serializers.UUIDField(required=False)
    not_scam = serializers.BooleanField(required=False, default=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=1000)


def _snap(p):
    return {"publication_status": p.publication_status, "label": p.publish_label, "verification": p.verification_status,
            "category": p.category.slug if p.category else None, "summary": p.ai_summary, "title": p.generated_title}


def _publish(p, rule, label, user):
    p.publication_status, p.publish_label = "published", label
    PublishedContent.objects.update_or_create(post=p, defaults={"rule": rule, "label": label, "published_by": user,
                                                                 "unpublished_at": None})


def _unpublish(p, status):
    p.publication_status = status
    PublishedContent.objects.filter(post=p).update(unpublished_at=timezone.now())


class ReviewViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Held items, AI-detected items and everything else, for moderators. Corrections feed the classifier."""

    serializer_class = ReviewSerializer
    permission_classes = [IsModerator]

    def get_queryset(self):
        qs = ScamPost.objects.select_related("category", "connector").prefetch_related("duplicates", "classifications")
        p = self.request.query_params
        st = p.get("status", "held") if self.action == "list" else "all"
        if st == "ai_detected":
            qs = qs.filter(publish_label="ai_detected", verification_status="under_review", publication_status="published")
        elif st != "all":
            qs = qs.filter(publication_status=st)
        if c := p.get("connector"):
            qs = qs.filter(connector_id=c)
        if q := p.get("q"):
            qs = qs.filter(Q(generated_title__icontains=q) | Q(original_url__icontains=q))
        return qs.order_by("-collected_at")

    @extend_schema(request=ReviewActionSerializer, responses=ReviewSerializer)
    @action(detail=True, methods=["post"])
    def act(self, request, pk=None):
        p = self.get_object()
        s = ReviewActionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d, user, a = s.validated_data, request.user, s.validated_data["action"]
        before = _snap(p)
        with transaction.atomic():
            if a == "approve":
                _publish(p, "manual", "verified" if p.verification_status == "verified" else (p.publish_label or "source"), user)
                if p.verification_status == "under_review":
                    p.verification_status = "unverified"
            elif a in ("reject", "remove"):
                _unpublish(p, "rejected" if a == "reject" else "removed")
                if a == "reject" and d.get("not_scam"):
                    TrainingExample.objects.create(text=f"{p.original_title}. {p.original_description[:600]}",
                                                   language=p.language[:6], category=None, source="admin")
            elif a == "restore":
                _publish(p, "manual", p.publish_label or "source", user)
            elif a == "recategorize":
                cat = get_object_or_404(ScamCategory, slug=d.get("category"))
                p.category = cat
                TrainingExample.objects.create(text=f"{p.original_title}. {p.original_description[:600]}",
                                               language=p.language[:6], category=cat, source="admin")
                p.classifications.update(reviewed=True, corrected_category=cat)
            elif a == "edit_summary":
                if "summary" in d:
                    p.ai_summary, p.summary_method = d["summary"].strip(), "edited"
                if d.get("title"):
                    p.generated_title = d["title"].strip()
            elif a == "verify":
                if not d.get("evidence"):
                    raise serializers.ValidationError({"evidence": "Verification needs at least one evidence reference."})
                p.evidence_refs = list(dict.fromkeys(p.evidence_refs + d["evidence"]))
                p.verification_status = "verified"
                _publish(p, "D", "verified", user)
            elif a == "dispute":
                p.verification_status = "disputed"
            elif a == "mark_duplicate":
                kept = get_object_or_404(ScamPost, pk=d.get("duplicate_of"))
                if kept.pk == p.pk:
                    raise serializers.ValidationError({"duplicate_of": "An item can't duplicate itself."})
                DuplicateRecord.objects.create(kept=kept, duplicate_url=p.original_url, duplicate_title=p.original_title[:500],
                                               source_name=p.source_name, method="manual")
                _unpublish(p, "removed")
            p.save()
            AdminReview.objects.create(post=p, reviewer=user, action=a, before=before, after=_snap(p), note=d.get("note", ""))
            audit(user, f"scampost.{a}", p, request)
        return Response(ReviewSerializer(p).data)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        p = self.get_object()
        return Response([{"action": r.action, "reviewer": getattr(r.reviewer, "username", None), "note": r.note,
                          "before": r.before, "after": r.after, "at": r.created_at} for r in p.reviews.all()[:50]])
