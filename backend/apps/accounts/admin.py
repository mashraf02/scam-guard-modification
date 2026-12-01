from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as Base

from .models import User


@admin.register(User)
class UserAdmin(Base):
    list_display = ["username", "email", "role", "email_verified", "is_suspended", "date_joined"]
    list_filter = ["role", "email_verified", "is_suspended", "is_staff"]
    fieldsets = Base.fieldsets + (
        ("ScamGuard", {"fields": ["role", "email_verified", "is_suspended", "display_name", "bio", "avatar", "division"]}),
    )
    actions = ["suspend", "unsuspend"]

    @admin.action(description="Suspend selected users")
    def suspend(self, request, qs):
        qs.update(is_suspended=True)

    @admin.action(description="Lift suspension")
    def unsuspend(self, request, qs):
        qs.update(is_suspended=False)
