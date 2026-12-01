from rest_framework import serializers, viewsets

from apps.core.models import ReviewStatus
from apps.intelligence.views import CategoryMiniSerializer

from .models import VideoItem


class VideoSerializer(serializers.ModelSerializer):
    category = CategoryMiniSerializer(read_only=True)
    url = serializers.CharField(read_only=True)

    class Meta:
        model = VideoItem
        fields = ["id", "video_id", "title", "channel_title", "description", "thumbnail", "published_at", "url",
                  "embeddable", "available", "category", "ai_summary", "warning_signs", "ai_model"]


class VideoViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = VideoSerializer
    search_fields = ["title", "channel_title", "ai_summary"]

    def get_queryset(self):
        qs = VideoItem.objects.filter(review_status=ReviewStatus.APPROVED).select_related("category")
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category__slug=c)
        return qs
