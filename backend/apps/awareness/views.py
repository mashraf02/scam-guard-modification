from rest_framework import serializers, viewsets

from apps.intelligence.views import CategoryMiniSerializer

from .models import AwarenessArticle


class ArticleListSerializer(serializers.ModelSerializer):
    category = CategoryMiniSerializer(read_only=True)

    class Meta:
        model = AwarenessArticle
        fields = ["slug", "title", "kind", "category", "summary", "reading_minutes", "is_featured", "updated_at"]


class ArticleSerializer(ArticleListSerializer):
    class Meta(ArticleListSerializer.Meta):
        fields = ArticleListSerializer.Meta.fields + ["body", "sources"]


class AwarenessViewSet(viewsets.ReadOnlyModelViewSet):
    lookup_field = "slug"
    filterset_fields = ["kind", "is_featured"]
    search_fields = ["title", "summary", "body"]

    def get_queryset(self):
        qs = AwarenessArticle.objects.filter(is_published=True).select_related("category")
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category__slug=c)
        return qs

    def get_serializer_class(self):
        return ArticleSerializer if self.action == "retrieve" else ArticleListSerializer
