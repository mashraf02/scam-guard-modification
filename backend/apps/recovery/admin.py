from django.contrib import admin

from .models import RecoveryGuide, RecoveryStep


class StepInline(admin.TabularInline):
    model = RecoveryStep
    extra = 0


@admin.register(RecoveryGuide)
class GuideAdmin(admin.ModelAdmin):
    list_display = ["title", "provider", "official_url", "is_published", "order"]
    inlines = [StepInline]
