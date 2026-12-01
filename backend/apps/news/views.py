from django.db.models import Q
from rest_framework import serializers, viewsets

from apps.core.models import ReviewStatus
from apps.intelligence.views import CategoryMiniSerializer

from .models import NewsArticle


class NewsSerializer(serializers.ModelSerializer):
    category = CategoryMiniSerializer(read_only=True)
    ai_label = serializers.SerializerMethodField()

    class Meta:
        model = NewsArticle
        fields = ["id", "publisher", "title", "url", "description", "image_url", "published_at", "category",
                  "ai_summary", "warning_signs", "prevention", "ai_model", "ai_generated_at", "ai_label"]

    def get_ai_label(self, o):
        return "AI summary of the publisher's excerpt" if o.ai_summary else None


class NewsViewSet(viewsets.ReadOnlyModelViewSet):
    """Approved, scam-related, source-attributed summaries. Full articles stay on the publisher's site."""

    serializer_class = NewsSerializer
    search_fields = ["title", "ai_summary", "publisher"]

    def get_queryset(self):
        qs = NewsArticle.objects.filter(review_status=ReviewStatus.APPROVED, duplicate_of__isnull=True,
                                        is_scam_related=True).select_related("category")
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category__slug=c)
        return qs
