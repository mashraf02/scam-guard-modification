from django.contrib import admin

from .models import AwarenessArticle


@admin.register(AwarenessArticle)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["title", "kind", "category", "is_published", "is_featured", "order"]
    list_filter = ["kind", "is_published"]
    prepopulated_fields = {"slug": ("title",)}
