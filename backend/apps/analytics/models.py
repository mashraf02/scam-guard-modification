from django.db import models


class DailySnapshot(models.Model):
    """Frozen copy of the day's headline metrics, kept for historical comparison and audits."""

    date = models.DateField(unique=True)
    metrics = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]
