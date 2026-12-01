from django.db import models


class RecoveryGuide(models.Model):
    PROVIDERS = [("facebook", "Facebook"), ("instagram", "Instagram"), ("gmail", "Gmail / Google"),
                 ("mfs", "bKash / Nagad / Rocket"), ("impersonation", "Impersonation"), ("threats", "Threats / extortion")]
    slug = models.SlugField(unique=True)
    provider = models.CharField(max_length=20, choices=PROVIDERS)
    title = models.CharField(max_length=120)
    summary = models.CharField(max_length=300)
    situations = models.JSONField(default=list, blank=True,
                                  help_text='Problem choices, e.g. [{"key": "pw_changed", "label": "Password was changed"}]')
    official_url = models.URLField(help_text="Provider's own recovery page")
    official_label = models.CharField(max_length=80, default="Open official recovery")
    icon = models.CharField(max_length=40, default="life-buoy")
    order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.title


class RecoveryStep(models.Model):
    PHASES = [("immediate", "Right now"), ("recover", "Recover"), ("after", "After recovery")]
    guide = models.ForeignKey(RecoveryGuide, on_delete=models.CASCADE, related_name="steps")
    phase = models.CharField(max_length=10, choices=PHASES)
    situations = models.JSONField(default=list, blank=True, help_text="Empty = applies to every situation")
    text = models.CharField(max_length=300)
    detail = models.CharField(max_length=500, blank=True)
    link = models.URLField(blank=True)
    link_label = models.CharField(max_length=60, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["phase", "order"]
