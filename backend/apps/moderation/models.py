from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class ModerationAction(TimeStampedModel):
    """One decision taken on one piece of content."""

    ACTIONS = [(a, a.replace("_", " ").title()) for a in
               ["approve", "verify", "reject", "dispute", "archive", "redact", "request_info", "mark_duplicate",
                "restore", "hide", "resolve_flag"]]

    target_type = models.CharField(max_length=30, db_index=True)  # report | post | comment | news | video | flag
    target_id = models.CharField(max_length=64, db_index=True)
    action = models.CharField(max_length=20, choices=ACTIONS)
    from_status = models.CharField(max_length=30, blank=True)
    to_status = models.CharField(max_length=30, blank=True)
    note = models.TextField(blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)


class AuditLog(models.Model):
    """Append-only record of admin actions, evidence access, configuration changes and publication."""

    at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=60, db_index=True)
    target_type = models.CharField(max_length=30, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    meta = models.JSONField(default=dict, blank=True)
    ip = models.CharField(max_length=45, blank=True)

    class Meta:
        ordering = ["-at"]


class ContentFlag(TimeStampedModel):
    """A user report of harmful or inaccurate content."""

    REASONS = [("harmful", "Harmful or abusive"), ("inaccurate", "Inaccurate or misleading"),
               ("private_info", "Exposes private information"), ("spam", "Spam"), ("other", "Other")]
    target_type = models.CharField(max_length=20)  # post | comment
    target_id = models.CharField(max_length=64)
    reason = models.CharField(max_length=20, choices=REASONS)
    details = models.CharField(max_length=500, blank=True)
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    resolved = models.BooleanField(default=False, db_index=True)


class TakedownRequest(TimeStampedModel):
    STATUS = [("open", "Open"), ("accepted", "Accepted"), ("declined", "Declined")]
    name = models.CharField(max_length=100)
    email = models.EmailField()
    content_url = models.URLField(max_length=500)
    reason = models.TextField(max_length=3000)
    status = models.CharField(max_length=10, choices=STATUS, default="open")
    response_note = models.TextField(blank=True)
