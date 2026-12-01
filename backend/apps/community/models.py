from django.conf import settings
from django.db import models

from apps.core.models import ContentStatus, TimeStampedModel
from apps.reports.models import private_storage


class Post(TimeStampedModel):
    KINDS = [("post", "Community post"), ("story", "Victim story")]
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="posts")
    kind = models.CharField(max_length=8, choices=KINDS, default="post", db_index=True)
    category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="posts")
    title = models.CharField(max_length=160, blank=True)
    body = models.TextField(max_length=6000)
    external_url = models.URLField(max_length=500, blank=True)
    youtube_id = models.CharField(max_length=20, blank=True)
    is_anonymous = models.BooleanField(default=False)
    sensitive = models.BooleanField(default=False, help_text="Show a content warning before the story")
    status = models.CharField(max_length=20, choices=ContentStatus.choices, default=ContentStatus.UNDER_REVIEW,
                              db_index=True)
    linked_report = models.ForeignKey("reports.ScamReport", null=True, blank=True, on_delete=models.SET_NULL)
    pii_flags = models.JSONField(default=list, blank=True)
    helpful_count = models.PositiveIntegerField(default=0)
    comment_count = models.PositiveIntegerField(default=0)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta(TimeStampedModel.Meta):
        indexes = [models.Index(fields=["status", "kind", "-published_at"])]


class PostMedia(TimeStampedModel):
    """Uploads stay in private storage until the post is approved, then a public copy is made."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="media")
    file = models.FileField(upload_to="post_media/%Y/%m/", storage=private_storage)
    public_file = models.FileField(upload_to="posts/%Y/%m/", blank=True)
    kind = models.CharField(max_length=10)
    mime = models.CharField(max_length=60)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    scan_status = models.CharField(max_length=10, default="pending")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order"]


class Comment(TimeStampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="replies")
    body = models.CharField(max_length=1500)
    is_hidden = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]


class Reaction(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    kind = models.CharField(max_length=10, default="helpful")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "user", "kind"], name="one_reaction_per_kind")]


class SavedPost(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="saves")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_posts")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "user"], name="one_save_per_post")]
        ordering = ["-created_at"]
