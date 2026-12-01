from django.contrib import admin

from .models import Incident, ReportStatusHistory, ScamReport


class HistoryInline(admin.TabularInline):
    model = ReportStatusHistory
    extra = 0
    readonly_fields = ["from_status", "to_status", "note", "actor", "at"]


@admin.register(ScamReport)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "category", "status", "channel", "division", "created_at"]
    list_filter = ["status", "category", "channel"]
    search_fields = ["code", "title"]
    readonly_fields = ["code", "reporter", "guest_email", "indicator"]
    inlines = [HistoryInline]
    # Evidence files are deliberately not exposed here; use the Control Room, which audit-logs access.


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "category", "status", "confirmed_loss"]
    list_filter = ["status", "category"]
