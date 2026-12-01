from django.db.models import Count, Q
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.models import PUBLIC_STATUSES, ReviewStatus

from .models import ScamCategory, ScamIntelligence


class CategoryMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScamCategory
        fields = ["slug", "name", "icon", "color"]


class CategorySerializer(serializers.ModelSerializer):
    report_count = serializers.IntegerField(read_only=True, default=0)
    recent_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = ScamCategory
        fields = ["slug", "name", "short", "description", "icon", "color", "tactics", "warning_signs", "prevention",
                  "is_featured", "order", "report_count", "recent_count"]


class IntelligenceSerializer(serializers.ModelSerializer):
    category = CategoryMiniSerializer(read_only=True)

    class Meta:
        model = ScamIntelligence
        fields = ["id", "title", "summary", "explanation", "category", "warning_signs", "prevention", "source_type",
                  "source_refs", "source_date", "ai_generated", "ai_model", "generated_at", "review_status",
                  "published_at"]


def category_queryset():
    from datetime import timedelta

    from django.utils import timezone

    since = timezone.now() - timedelta(days=30)
    public = Q(reports__status__in=PUBLIC_STATUSES)
    return ScamCategory.objects.filter(is_active=True, merged_into__isnull=True).annotate(
        report_count=Count("reports", filter=public, distinct=True),
        recent_count=Count("reports", filter=public & Q(reports__created_at__gte=since), distinct=True),
    )


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CategorySerializer
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        qs = category_queryset()
        if self.request.query_params.get("trending") == "1":
            qs = qs.order_by("-recent_count", "-report_count", "order")
        return qs

    @action(detail=True)
    def intelligence(self, request, slug=None):
        qs = ScamIntelligence.objects.filter(category__slug=slug, review_status=ReviewStatus.APPROVED)[:10]
        return Response(IntelligenceSerializer(qs, many=True).data)


class IntelligenceViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = IntelligenceSerializer
    filterset_fields = ["source_type"]
    search_fields = ["title", "summary"]

    def get_queryset(self):
        qs = ScamIntelligence.objects.filter(review_status=ReviewStatus.APPROVED).select_related("category")
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category__slug=c)
        return qs.order_by("-published_at", "-created_at")
