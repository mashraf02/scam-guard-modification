from django.contrib import admin

from .models import ScamCategory, ScamIntelligence


@admin.register(ScamCategory)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["order", "name", "slug", "is_active", "is_featured", "merged_into"]
    list_editable = ["is_active", "is_featured"]
    list_display_links = ["name"]
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name", "keywords"]


@admin.register(ScamIntelligence)
class IntelligenceAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "source_type", "ai_generated", "review_status", "published_at"]
    list_filter = ["review_status", "source_type", "ai_generated", "category"]
