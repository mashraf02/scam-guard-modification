from django.db import models


class MonitoringTask(models.Model):
    """One collection run of one connector: the collection log."""

    STATUS = [("running", "Running"), ("success", "Success"), ("partial", "Partial"), ("failed", "Failed"),
              ("pending_configuration", "Pending configuration"), ("rate_limited", "Rate limited")]
    connector = models.ForeignKey("sources.SourceConnector", on_delete=models.CASCADE, related_name="tasks")
    started_at = models.DateTimeField(auto_now_add=True, db_index=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=24, choices=STATUS, default="running", db_index=True)
    attempt = models.PositiveSmallIntegerField(default=1)
    triggered_by = models.CharField(max_length=40, default="schedule")
    fetched = models.PositiveIntegerField(default=0)
    irrelevant = models.PositiveIntegerField(default=0)
    duplicates = models.PositiveIntegerField(default=0)
    created = models.PositiveIntegerField(default=0)
    published = models.PositiveIntegerField(default=0)
    held = models.PositiveIntegerField(default=0)
    requests = models.PositiveIntegerField(default=0)
    failed_requests = models.PositiveIntegerField(default=0)
    message = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]
