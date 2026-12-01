from django.db import models

from apps.core.models import TimeStampedModel


class AwarenessArticle(TimeStampedModel):
    KINDS = [("guide", "Guide"), ("checklist", "Checklist"), ("explainer", "Explainer"), ("faq", "FAQ")]
    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=160)
    kind = models.CharField(max_length=10, choices=KINDS, default="guide", db_index=True)
    category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="guides")
    summary = models.CharField(max_length=300)
    body = models.TextField(help_text="Markdown")
    sources = models.JSONField(default=list, blank=True)
    reading_minutes = models.PositiveSmallIntegerField(default=3)
    is_published = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta(TimeStampedModel.Meta):
        ordering = ["order", "-created_at"]
