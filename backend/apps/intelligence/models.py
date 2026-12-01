from django.db import models

from apps.core.models import ReviewStatus, TimeStampedModel


class ScamCategory(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    short = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=40, default="shield-alert", help_text="Lucide icon name")
    color = models.CharField(max_length=7, default="#69D6B0")
    tactics = models.JSONField(default=list, blank=True, help_text="How the pattern usually works")
    warning_signs = models.JSONField(default=list, blank=True)
    prevention = models.JSONField(default=list, blank=True)
    keywords = models.JSONField(default=list, blank=True, help_text="Bangla/English terms used for classification")
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False)
    merged_into = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL,
                                    help_text="Set when this category was merged into another")

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "scam categories"

    def __str__(self):
        return self.name


class ScamIntelligence(TimeStampedModel):
    """A reviewed, source-attributed explanation of a scam pattern seen in the wild."""

    SOURCE_TYPES = [("news", "News article"), ("video", "YouTube video"), ("community", "Community reports"),
                    ("official", "Official notice"), ("editorial", "ScamGuard editorial")]
    title = models.CharField(max_length=200)
    summary = models.TextField()
    explanation = models.TextField(blank=True)
    category = models.ForeignKey(ScamCategory, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="intelligence")
    warning_signs = models.JSONField(default=list, blank=True)
    prevention = models.JSONField(default=list, blank=True)
    source_type = models.CharField(max_length=12, choices=SOURCE_TYPES, default="editorial")
    source_refs = models.JSONField(default=list, blank=True, help_text='[{"title", "url", "publisher", "date"}]')
    source_date = models.DateField(null=True, blank=True)
    news_article = models.ForeignKey("news.NewsArticle", null=True, blank=True, on_delete=models.SET_NULL)
    video = models.ForeignKey("video.VideoItem", null=True, blank=True, on_delete=models.SET_NULL)
    ai_generated = models.BooleanField(default=False)
    ai_model = models.CharField(max_length=80, blank=True)
    generated_at = models.DateTimeField(null=True, blank=True)
    review_status = models.CharField(max_length=10, choices=ReviewStatus.choices, default=ReviewStatus.PENDING,
                                     db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)


class SuspiciousURL(models.Model):
    """A URL or domain reported as phishing/malware/scam by a threat feed, a news item or a moderator."""

    THREATS = [("phishing", "Phishing"), ("malware", "Malware"), ("scam", "Scam / fraud site"), ("unknown", "Unknown")]
    url = models.URLField(max_length=1500, unique=True)
    domain = models.CharField(max_length=255, db_index=True)
    threat_type = models.CharField(max_length=10, choices=THREATS, default="unknown", db_index=True)
    target_brand = models.CharField(max_length=60, blank=True, db_index=True)
    bangladesh_related = models.BooleanField(default=False, db_index=True)
    sources = models.JSONField(default=list, help_text="Feeds that listed this URL")
    first_seen = models.DateTimeField(auto_now_add=True, db_index=True)
    last_seen = models.DateTimeField(auto_now=True)
    is_online = models.BooleanField(null=True)
    is_published = models.BooleanField(default=True)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-first_seen"]

    @property
    def defanged(self):
        return self.url.replace("http", "hxxp", 1).replace(".", "[.]")


class ThreatIntelligence(models.Model):
    """Raw indicator observations from threat feeds, kept for provenance."""

    indicator = models.CharField(max_length=1500, db_index=True)
    indicator_type = models.CharField(max_length=10, default="url")
    source = models.CharField(max_length=60, db_index=True)
    threat_type = models.CharField(max_length=20, blank=True)
    raw = models.JSONField(default=dict, blank=True)
    suspicious_url = models.ForeignKey(SuspiciousURL, null=True, blank=True, on_delete=models.CASCADE,
                                       related_name="observations")
    observed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-observed_at"]
