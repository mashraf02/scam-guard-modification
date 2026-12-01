from django.db import models

from apps.core.models import ReviewStatus, TimeStampedModel


class YouTubeChannel(models.Model):
    channel_id = models.CharField(max_length=40, unique=True, help_text="UC… channel ID")
    title = models.CharField(max_length=120, blank=True)
    handle = models.CharField(max_length=80, blank=True)
    scam_filter = models.BooleanField(default=True, help_text="Keep only scam-related uploads")
    auto_publish = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    scan_minutes = models.PositiveIntegerField(default=360)
    last_run_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=500, blank=True)

    def __str__(self):
        return self.title or self.channel_id


class VideoItem(TimeStampedModel):
    channel = models.ForeignKey(YouTubeChannel, null=True, blank=True, on_delete=models.SET_NULL, related_name="videos")
    video_id = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=300)
    channel_title = models.CharField(max_length=160, blank=True)
    description = models.TextField(blank=True)
    thumbnail = models.URLField(max_length=500, blank=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    embeddable = models.BooleanField(default=True)
    available = models.BooleanField(default=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    is_scam_related = models.BooleanField(default=False)
    category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="videos")
    ai_summary = models.TextField(blank=True)
    warning_signs = models.JSONField(default=list, blank=True)
    ai_model = models.CharField(max_length=80, blank=True)
    review_status = models.CharField(max_length=10, choices=ReviewStatus.choices, default=ReviewStatus.PENDING,
                                     db_index=True)

    class Meta(TimeStampedModel.Meta):
        ordering = ["-published_at"]

    @property
    def url(self):
        return f"https://www.youtube.com/watch?v={self.video_id}"
