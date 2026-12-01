from django.db import models


class AutomationJob(models.Model):
    KINDS = [
        ("news_source", "News source ingestion"),
        ("youtube_channel", "YouTube channel discovery"),
        ("video_availability", "Video availability check"),
        ("ai_enrichment", "AI enrichment of pending items"),
        ("daily_snapshot", "Daily statistics snapshot"),
    ]
    key = models.CharField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=20, choices=KINDS)
    target_id = models.CharField(max_length=64, blank=True)
    enabled = models.BooleanField(default=True)
    interval_minutes = models.PositiveIntegerField(default=60)
    last_run_at = models.DateTimeField(null=True, blank=True)
    next_run_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_status = models.CharField(max_length=12, default="never")
    last_error = models.CharField(max_length=500, blank=True)
    consecutive_failures = models.PositiveSmallIntegerField(default=0)
    max_retries = models.PositiveSmallIntegerField(default=3)
    meta = models.JSONField(default=dict, blank=True, help_text="Quota usage and connector details")

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return self.name


class JobExecution(models.Model):
    job = models.ForeignKey(AutomationJob, on_delete=models.CASCADE, related_name="executions")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, default="running")
    attempt = models.PositiveSmallIntegerField(default=1)
    items = models.PositiveIntegerField(default=0)
    message = models.TextField(blank=True)
    triggered_by = models.CharField(max_length=20, default="schedule")

    class Meta:
        ordering = ["-started_at"]


class SocialSource(models.Model):
    """Registry of social sources. Collection only happens through an authorised API connector."""

    PLATFORMS = [("facebook_page", "Facebook Page (Meta Graph API)"), ("instagram", "Instagram (Meta API)"),
                 ("tiktok", "TikTok"), ("other", "Other")]
    platform = models.CharField(max_length=20, choices=PLATFORMS)
    name = models.CharField(max_length=120)
    url = models.URLField(max_length=500)
    note = models.CharField(max_length=300, blank=True)

    @property
    def status(self):
        return "not_configured"
