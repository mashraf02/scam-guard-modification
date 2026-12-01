import secrets

from django.conf import settings
from django.core.files.storage import storages
from django.db import models
from django.utils import timezone

from apps.core.models import Channel, ContentStatus, TimeStampedModel


def private_storage():
    return storages["private"]


def _report_code():
    return "R-" + secrets.token_hex(4).upper()


class Incident(TimeStampedModel):
    """A distinct real-world incident. Several submissions may describe the same incident."""

    code = models.CharField(max_length=16, unique=True, editable=False)
    title = models.CharField(max_length=200)
    category = models.ForeignKey("intelligence.ScamCategory", on_delete=models.PROTECT, related_name="incidents")
    status = models.CharField(max_length=20, choices=ContentStatus.choices, default=ContentStatus.COMMUNITY_REPORTED,
                              db_index=True)
    summary = models.TextField(blank=True, help_text="Moderator-written public summary (no personal data)")
    confirmed_loss = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True,
                                         help_text="Only when independently confirmed")
    first_seen = models.DateField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.code:
            year = timezone.now().year
            n = Incident.objects.filter(code__startswith=f"SG-{year}-").count() + 1
            self.code = f"SG-{year}-{n:05d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.code} {self.title}"


class ScamReport(TimeStampedModel):
    code = models.CharField(max_length=12, unique=True, default=_report_code, editable=False)
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="scam_reports")
    guest_email = models.EmailField(blank=True, help_text="Private. Only for status updates to guest reporters.")
    category = models.ForeignKey("intelligence.ScamCategory", on_delete=models.PROTECT, related_name="reports")
    title = models.CharField(max_length=160)
    description = models.TextField(max_length=8000)
    incident_date = models.DateField(null=True, blank=True)
    division = models.CharField(max_length=30, blank=True, db_index=True)
    district = models.CharField(max_length=40, blank=True)
    location_note = models.CharField(max_length=120, blank=True, help_text="Approximate only")
    channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.OTHER, db_index=True)
    amount_lost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                      help_text="Self-reported")
    indicator = models.CharField(max_length=300, blank=True,
                                 help_text="Suspicious URL / phone / account. Private by default.")
    display_anonymous = models.BooleanField(default=True)
    consent_publish = models.BooleanField(default=False, help_text="Reporter agreed to a public, redacted story")
    consent_processing = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=ContentStatus.choices, default=ContentStatus.SUBMITTED,
                              db_index=True)
    incident = models.ForeignKey(Incident, null=True, blank=True, on_delete=models.SET_NULL, related_name="reports")
    pii_flags = models.JSONField(default=list, blank=True)
    public_summary = models.TextField(blank=True, help_text="Redacted text shown publicly")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta(TimeStampedModel.Meta):
        indexes = [models.Index(fields=["status", "-created_at"]), models.Index(fields=["category", "status"])]


class Evidence(TimeStampedModel):
    report = models.ForeignKey(ScamReport, on_delete=models.CASCADE, related_name="evidence")
    file = models.FileField(upload_to="evidence/%Y/%m/", storage=private_storage)
    original_name = models.CharField(max_length=200)
    kind = models.CharField(max_length=10)
    mime = models.CharField(max_length=60)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64, db_index=True)
    scan_status = models.CharField(max_length=10, default="pending")


class ReportStatusHistory(models.Model):
    report = models.ForeignKey(ScamReport, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    note = models.CharField(max_length=500, blank=True, help_text="Shown to the reporter")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["at"]
