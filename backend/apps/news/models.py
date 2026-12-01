from django.db import models

from apps.core.models import ReviewStatus, TimeStampedModel


class NewsSource(models.Model):
    METHODS = [("rss", "RSS feed"), ("api", "Publisher API"), ("manual", "Manual entry only")]
    TRUST = [("high", "High"), ("medium", "Medium"), ("low", "Low")]
    name = models.CharField(max_length=100)
    website = models.URLField(blank=True)
    rss_url = models.URLField(max_length=600, blank=True)
    method = models.CharField(max_length=10, choices=METHODS, default="rss")
    api_config = models.JSONField(default=dict, blank=True,
                                  help_text='Non-secret settings only. Secrets are read from env, e.g. {"key_env": "X_API_KEY"}')
    permission_note = models.CharField(max_length=300, blank=True, help_text="How reuse permission was confirmed")
    trust_level = models.CharField(max_length=10, choices=TRUST, default="medium")
    scam_filter = models.BooleanField(default=True, help_text="Keep only items that look scam-related")
    auto_publish = models.BooleanField(default=False, help_text="Skip manual review (high-trust sources only)")
    is_active = models.BooleanField(default=True)
    scan_minutes = models.PositiveIntegerField(default=60)
    last_run_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=500, blank=True)

    def __str__(self):
        return self.name


class NewsArticle(TimeStampedModel):
    source = models.ForeignKey(NewsSource, null=True, on_delete=models.SET_NULL, related_name="articles")
    publisher = models.CharField(max_length=120, blank=True)
    title = models.CharField(max_length=400)
    url = models.URLField(max_length=800, unique=True)
    canonical_url = models.URLField(max_length=800, blank=True, db_index=True)
    description = models.TextField(blank=True, help_text="Publisher-provided excerpt only")
    image_url = models.URLField(max_length=800, blank=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    fingerprint = models.CharField(max_length=40, db_index=True)
    is_scam_related = models.BooleanField(default=False)
    category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="news")
    ai_summary = models.TextField(blank=True)
    warning_signs = models.JSONField(default=list, blank=True)
    prevention = models.JSONField(default=list, blank=True)
    ai_model = models.CharField(max_length=80, blank=True)
    ai_generated_at = models.DateTimeField(null=True, blank=True)
    review_status = models.CharField(max_length=10, choices=ReviewStatus.choices, default=ReviewStatus.PENDING,
                                     db_index=True)
    duplicate_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)

    class Meta(TimeStampedModel.Meta):
        ordering = ["-published_at", "-created_at"]


class NewsIngestionRun(models.Model):
    source = models.ForeignKey(NewsSource, on_delete=models.CASCADE, related_name="runs")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, default="running")
    fetched = models.PositiveIntegerField(default=0)
    created = models.PositiveIntegerField(default=0)
    duplicates = models.PositiveIntegerField(default=0)
    skipped = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]
