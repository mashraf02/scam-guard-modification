from django.contrib import admin

from .models import HomepageSection, SiteSettings, ThemeConfiguration


@admin.register(ThemeConfiguration)
class ThemeAdmin(admin.ModelAdmin):
    list_display = ["version", "name", "status", "created_by", "published_at"]
    readonly_fields = ["status", "published_at"]


@admin.register(HomepageSection)
class SectionAdmin(admin.ModelAdmin):
    list_display = ["order", "key", "title", "is_enabled"]
    list_editable = ["is_enabled"]


@admin.register(SiteSettings)
class SettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()
