from django.contrib import admin

from .models import NewsArticle, NewsIngestionRun, NewsSource

admin.site.register(NewsSource)
admin.site.register(NewsIngestionRun)


@admin.register(NewsArticle)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["title", "publisher", "review_status", "is_scam_related", "published_at"]
    list_filter = ["review_status", "is_scam_related", "source"]
