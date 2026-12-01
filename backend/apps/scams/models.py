"""Collected scam intelligence records and the automatic publishing trail."""
import uuid

from django.conf import settings
from django.db import models


class ScamKeyword(models.Model):
    """Admin-managed terms. Used as classifier features and for tagging, never as the only signal."""

    category = models.ForeignKey("intelligence.ScamCategory", on_delete=models.CASCADE, related_name="keyword_set")
    term = models.CharField(max_length=80)
    language = models.CharField(max_length=6, choices=[("bn", "Bangla"), ("en", "English"), ("any", "Any")], default="any")
    weight = models.FloatField(default=1.0)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["category", "term"], name="unique_keyword_per_category")]
        ordering = ["category", "term"]

    def __str__(self):
        return self.term


class ScamPost(models.Model):
    """One collected item from any source, after language detection, classification and de-duplication."""

    SOURCE_TYPES = [
        ("news", "News"), ("tv", "TV news"), ("social", "Social media"), ("video", "Video"),
        ("messaging", "Messaging"), ("search", "Search aggregator"), ("community", "Community"),
        ("threat_intel", "Threat intelligence"), ("government", "Official / government"),
    ]
    VERIFICATION = [("unverified", "Unverified"), ("under_review", "Under review"), ("verified", "Verified"),
                    ("disputed", "Disputed"), ("rejected", "Rejected")]
    PUBLICATION = [("pending", "Pending review"), ("published", "Published"), ("held", "Held for review"),
                   ("rejected", "Rejected"), ("removed", "Removed")]
    LABELS = [("source", "Reported by source"), ("ai_detected", "AI detected"), ("verified", "Verified"),
              ("community", "Community report, reviewed")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    connector = models.ForeignKey("sources.SourceConnector", null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="posts")
    source_name = models.CharField(max_length=160)
    source_type = models.CharField(max_length=15, choices=SOURCE_TYPES, db_index=True)
    source_platform = models.CharField(max_length=40, db_index=True)
    author = models.CharField(max_length=160, blank=True, help_text="Channel / page / publisher as given by the source")

    original_title = models.CharField(max_length=500)
    generated_title = models.CharField(max_length=300)
    original_description = models.TextField(blank=True)
    ai_summary = models.TextField(blank=True)
    summary_method = models.CharField(max_length=20, blank=True, help_text="extractive | llm:<model> | edited")

    original_url = models.URLField(max_length=1000, unique=True)
    canonical_url = models.URLField(max_length=1000, db_index=True)
    content_fingerprint = models.CharField(max_length=40, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    collected_at = models.DateTimeField(auto_now_add=True, db_index=True)

    category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="scam_posts")
    language = models.CharField(max_length=8, db_index=True)
    relevance = models.FloatField(default=0, help_text="Probability the item is about a scam or fraud")
    confidence = models.FloatField(default=0, db_index=True, help_text="Category confidence")
    attributes = models.JSONField(default=dict, blank=True,
                                  help_text="platform, target_audience, method, financial_risk, warning_signs, country, keywords")
    tags = models.JSONField(default=list, blank=True)
    evidence_refs = models.JSONField(default=list, blank=True)

    verification_status = models.CharField(max_length=15, choices=VERIFICATION, default="unverified", db_index=True)
    publication_status = models.CharField(max_length=10, choices=PUBLICATION, default="pending", db_index=True)
    publish_label = models.CharField(max_length=12, choices=LABELS, blank=True)

    thumbnail_url = models.URLField(max_length=1000, blank=True)
    video_id = models.CharField(max_length=20, blank=True, db_index=True)
    embeddable = models.BooleanField(default=True)
    embed_url = models.URLField(max_length=500, blank=True, help_text="Official player URL (e.g. TikTok player) when allowed")
    is_demo = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-published_at", "-collected_at"]
        indexes = [
            models.Index(fields=["publication_status", "-published_at"]),
            models.Index(fields=["category", "publication_status"]),
            models.Index(fields=["source_type", "publication_status"]),
        ]

    def __str__(self):
        return self.generated_title


class ScamNews(ScamPost):
    """Proxy for news and TV items (blueprint model name)."""

    class Meta:
        proxy = True
        verbose_name_plural = "scam news"


class DuplicateRecord(models.Model):
    METHODS = [("url", "Same URL"), ("canonical", "Same canonical URL"), ("fingerprint", "Same title fingerprint"),
               ("similar", "Near-duplicate text"), ("manual", "Marked by admin")]
    kept = models.ForeignKey(ScamPost, on_delete=models.CASCADE, related_name="duplicates")
    duplicate_url = models.URLField(max_length=1000)
    duplicate_title = models.CharField(max_length=500, blank=True)
    source_name = models.CharField(max_length=160, blank=True)
    method = models.CharField(max_length=12, choices=METHODS)
    similarity = models.FloatField(default=1.0)
    detected_at = models.DateTimeField(auto_now_add=True)


class AdminReview(models.Model):
    ACTIONS = [(a, a.replace("_", " ").capitalize()) for a in
               ["approve", "reject", "recategorize", "edit_summary", "verify", "dispute", "mark_duplicate", "remove", "restore"]]
    post = models.ForeignKey(ScamPost, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=15, choices=ACTIONS)
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class PublishedContent(models.Model):
    RULES = [("A", "Official / established source"), ("B", "AI-detected, labelled"), ("C", "User submission approved by moderator"),
             ("D", "Verified with evidence"),
             ("manual", "Approved by moderator")]
    post = models.OneToOneField(ScamPost, on_delete=models.CASCADE, related_name="publication")
    rule = models.CharField(max_length=6, choices=RULES)
    label = models.CharField(max_length=12)
    published_at = models.DateTimeField(auto_now_add=True, db_index=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     help_text="Empty = published automatically")
    unpublished_at = models.DateTimeField(null=True, blank=True)


class PublishingPolicy(models.Model):
    """Thresholds for automatic publishing. Singleton, editable from the Control Room."""

    auto_publish_enabled = models.BooleanField(default=True)
    min_relevance_trusted = models.FloatField(default=0.55, help_text="Rule A: official/established sources")
    min_relevance_ai = models.FloatField(default=0.75, help_text="Rule B: community/unverified sources")
    min_relevance_store = models.FloatField(default=0.35, help_text="Below this, items are discarded as irrelevant")
    bangladesh_only = models.BooleanField(default=True, help_text="Hold items that don't appear related to Bangladesh")
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *a, **kw):
        self.pk = 1
        super().save(*a, **kw)

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]


class LinkSubmission(models.Model):
    """A social-media post or website a member of the public reports. Always reviewed by a moderator before
    anything is published (rule C). Metadata comes only from official oEmbed endpoints or permitted page metadata."""

    PLATFORMS = [("facebook", "Facebook"), ("instagram", "Instagram"), ("tiktok", "TikTok"), ("youtube", "YouTube"),
                 ("x", "X (Twitter)"), ("threads", "Threads"), ("telegram", "Telegram"), ("whatsapp", "WhatsApp"),
                 ("reddit", "Reddit"), ("linkedin", "LinkedIn"), ("website", "Website"), ("other", "Other")]
    STATUS = [("pending", "Received"), ("under_review", "Under review"), ("approved", "Approved"),
              ("rejected", "Rejected"), ("duplicate", "Duplicate"), ("spam", "Spam")]
    META_STATUS = [("pending", "Pending"), ("ok", "Fetched"), ("unavailable", "Not available without platform access"),
                   ("blocked", "Not allowed (robots.txt)"), ("failed", "Failed")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=12, unique=True, help_text="Tracking code shown to the submitter")
    url = models.URLField(max_length=1000)
    canonical_url = models.URLField(max_length=1000, db_index=True)
    platform = models.CharField(max_length=10, choices=PLATFORMS, db_index=True)
    description = models.TextField(max_length=3000, help_text="What the submitter says happened (private until reviewed)")
    category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    suggested_category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    relevance = models.FloatField(default=0)
    language = models.CharField(max_length=8, blank=True)
    attributes = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True, help_text="title, author, thumbnail, embed info from oEmbed")
    metadata_status = models.CharField(max_length=12, choices=META_STATUS, default="pending")
    url_signals = models.JSONField(default=list, blank=True)
    submitter = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    contact_email = models.EmailField(blank=True, help_text="Private. Only for follow-up questions.")
    ip_hash = models.CharField(max_length=64, blank=True)
    consent = models.BooleanField(default=False)
    status = models.CharField(max_length=13, choices=STATUS, default="pending", db_index=True)
    submission_count = models.PositiveIntegerField(default=1, help_text="How many people submitted this URL")
    moderator = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    moderator_note = models.TextField(blank=True)
    post = models.ForeignKey(ScamPost, null=True, blank=True, on_delete=models.SET_NULL, related_name="submissions")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"])]

    def __str__(self):
        return f"{self.code} {self.platform}"
