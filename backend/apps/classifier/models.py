from django.db import models


class AIClassification(models.Model):
    """Every classification decision, so admins can audit and correct the model."""

    post = models.ForeignKey("scams.ScamPost", on_delete=models.CASCADE, related_name="classifications")
    model_name = models.CharField(max_length=80)
    model_version = models.CharField(max_length=40)
    language = models.CharField(max_length=8)
    is_scam_related = models.BooleanField()
    relevance = models.FloatField()
    category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.SET_NULL)
    confidence = models.FloatField()
    top_categories = models.JSONField(default=list, help_text='[{"slug", "p"}]')
    attributes = models.JSONField(default=dict)
    reviewed = models.BooleanField(default=False)
    corrected_category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True,
                                           on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class TrainingExample(models.Model):
    """Labelled text for (re)training. Seed examples ship with the code; admin corrections are added here."""

    SOURCES = [("seed", "Seed corpus"), ("admin", "Admin correction")]
    text = models.TextField()
    language = models.CharField(max_length=8)
    category = models.ForeignKey("intelligence.ScamCategory", null=True, blank=True, on_delete=models.CASCADE,
                                 help_text="Empty = not scam-related")
    source = models.CharField(max_length=6, choices=SOURCES, default="admin")
    created_at = models.DateTimeField(auto_now_add=True)
