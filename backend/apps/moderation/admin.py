from django.contrib import admin

from .models import AuditLog, ContentFlag, ModerationAction, TakedownRequest


@admin.register(AuditLog)
class AuditAdmin(admin.ModelAdmin):
    list_display = ["at", "actor", "action", "target_type", "target_id", "ip"]
    list_filter = ["action"]

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(ModerationAction)
admin.site.register(ContentFlag)
admin.site.register(TakedownRequest)
