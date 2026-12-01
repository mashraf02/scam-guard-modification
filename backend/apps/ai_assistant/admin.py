from django.contrib import admin

from .models import AIAnalysis, KnowledgeSource


@admin.register(KnowledgeSource)
class KnowledgeAdmin(admin.ModelAdmin):
    list_display = ["title", "url", "is_approved"]
    list_filter = ["is_approved"]


@admin.register(AIAnalysis)
class AnalysisAdmin(admin.ModelAdmin):
    list_display = ["created_at", "input_type", "risk_level", "provider"]
