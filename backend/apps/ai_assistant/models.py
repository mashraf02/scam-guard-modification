from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class AIAnalysis(TimeStampedModel):
    """Result of the Scam Analyzer. Stores a redacted excerpt only, never the full submitted message."""

    INPUT_TYPES = [("text", "Message text"), ("url", "URL"), ("email", "Email"), ("screenshot", "Screenshot")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    input_type = models.CharField(max_length=12, choices=INPUT_TYPES)
    input_excerpt = models.CharField(max_length=500)
    input_hash = models.CharField(max_length=64, db_index=True)
    result = models.JSONField(default=dict)
    risk_level = models.CharField(max_length=10)
    provider = models.CharField(max_length=30)
    model = models.CharField(max_length=80, blank=True)


class KnowledgeSource(TimeStampedModel):
    """Approved reference text CyberAid may ground answers in (besides guides, recovery and categories)."""

    title = models.CharField(max_length=200)
    url = models.URLField(blank=True)
    body = models.TextField()
    tags = models.JSONField(default=list, blank=True)
    is_approved = models.BooleanField(default=False)


class Conversation(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE)
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    title = models.CharField(max_length=120, blank=True)


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10)
    content = models.TextField()
    sources = models.JSONField(default=list, blank=True)
    grounded = models.BooleanField(default=True)
    provider = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
