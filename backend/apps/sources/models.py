"""Where ScamGuard collects from, how, and how healthy each connection is."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class SourcePlatform(models.Model):
    KINDS = [
        ("news", "Newspaper / news portal"), ("tv", "TV news website"), ("social", "Social media"),
        ("video", "Video platform"), ("messaging", "Messaging platform"), ("search", "Search / aggregator"),
        ("community", "Community / forum"), ("threat_intel", "Cybersecurity threat intelligence"),
        ("government", "Government / official"),
    ]
    key = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=15, choices=KINDS, db_index=True)
    website = models.URLField(blank=True)
    access_notes = models.TextField(blank=True, help_text="What access is required and how to get it")
    docs_url = models.URLField(blank=True)

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return self.name


class SourceConnector(models.Model):
    """One configured collection job (e.g. 'Prothom Alo via Google News', 'YouTube · Talash channel')."""

    TRUST = [
        ("official", "Official / government warning"),
        ("established", "Established news source"),
        ("community", "Community / social source"),
        ("unverified", "Unverified source"),
    ]
    STATUS = [
        ("active", "Active"), ("pending_configuration", "Pending configuration"), ("error", "Error"),
        ("disabled", "Disabled"), ("unavailable", "No supported access method"),
    ]
    platform = models.ForeignKey(SourcePlatform, on_delete=models.CASCADE, related_name="connectors")
    name = models.CharField(max_length=120)
    connector_type = models.CharField(max_length=30, db_index=True, help_text="Key in apps.collector.registry")
    config = models.JSONField(default=dict, blank=True, help_text="Feed URL, query, channel ids… Never secrets.")
    enabled = models.BooleanField(default=True)
    trust_tier = models.CharField(max_length=12, choices=TRUST, default="unverified")
    interval_minutes = models.PositiveIntegerField(default=60)
    status = models.CharField(max_length=24, choices=STATUS, default="active", db_index=True)
    status_detail = models.CharField(max_length=500, blank=True)
    last_run_at = models.DateTimeField(null=True, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    next_run_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_error = models.CharField(max_length=800, blank=True)
    consecutive_failures = models.PositiveSmallIntegerField(default=0)
    max_retries = models.PositiveSmallIntegerField(default=3)
    total_collected = models.PositiveIntegerField(default=0)
    total_published = models.PositiveIntegerField(default=0)
    total_failed_requests = models.PositiveIntegerField(default=0)
    quota = models.JSONField(default=dict, blank=True, help_text='{"date": "...", "used": 0, "limit": 10000, "unit": "units"}')
    alert_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["platform__kind", "name"]
        indexes = [models.Index(fields=["enabled", "next_run_at"])]

    def __str__(self):
        return self.name

    def quota_left(self, limit: int) -> int:
        today = timezone.localdate().isoformat()
        used = self.quota.get("used", 0) if self.quota.get("date") == today else 0
        return max(0, limit - used)

    def add_quota(self, used: int, limit: int | None = None, unit="requests"):
        today = timezone.localdate().isoformat()
        q = self.quota if self.quota.get("date") == today else {"date": today, "used": 0}
        q["used"] = q.get("used", 0) + used
        q["unit"] = unit
        if limit:
            q["limit"] = limit
        self.quota = q


class Credential(models.Model):
    """API secrets entered from the admin, encrypted at rest. Environment variables always take precedence."""

    name = models.CharField(max_length=60, unique=True, help_text="Same name as the environment variable")
    encrypted_value = models.BinaryField()
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
