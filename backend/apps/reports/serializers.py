from rest_framework import serializers

from apps.core.models import DIVISIONS
from apps.core.redaction import detect, redact
from apps.core.uploads import scan_field, validate_upload
from apps.intelligence.models import ScamCategory
from apps.intelligence.views import CategoryMiniSerializer

from .models import Evidence, ReportStatusHistory, ScamReport

MAX_EVIDENCE = 5


class EvidenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Evidence
        fields = ["id", "original_name", "kind", "size", "scan_status", "created_at"]


class HistorySerializer(serializers.ModelSerializer):
    to_label = serializers.SerializerMethodField()

    class Meta:
        model = ReportStatusHistory
        fields = ["to_status", "to_label", "note", "at"]

    def get_to_label(self, o):
        return dict(ScamReport._meta.get_field("status").choices).get(o.to_status, o.to_status)


class ReportCreateSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(slug_field="slug", queryset=ScamCategory.objects.filter(is_active=True))
    uploads = serializers.ListField(child=serializers.FileField(), write_only=True, required=False,
                                    max_length=MAX_EVIDENCE)
    website = serializers.CharField(write_only=True, required=False, allow_blank=True,
                                    help_text="Honeypot. Must stay empty.")
    consent_processing = serializers.BooleanField()

    class Meta:
        model = ScamReport
        fields = ["id", "code", "category", "title", "description", "incident_date", "division", "district",
                  "location_note", "channel", "amount_lost", "indicator", "display_anonymous", "consent_publish",
                  "consent_processing", "guest_email", "uploads", "website", "status"]
        read_only_fields = ["id", "code", "status"]

    def validate_website(self, v):
        if v:
            raise serializers.ValidationError("Invalid submission.")
        return v

    def validate_consent_processing(self, v):
        if not v:
            raise serializers.ValidationError("Please confirm you agree to how ScamGuard processes this report.")
        return v

    def validate_division(self, v):
        if v and v not in DIVISIONS:
            raise serializers.ValidationError("Unknown division.")
        return v

    def validate_amount_lost(self, v):
        if v is not None and v < 0:
            raise serializers.ValidationError("Amount can't be negative.")
        return v

    def validate_uploads(self, files):
        self._checked = [(f, validate_upload(f, ("image", "video", "document"))) for f in files]
        return files

    def create(self, data):
        # HTML forms omit unchecked booleans; privacy defaults must win when the field is absent.
        if "display_anonymous" not in self.initial_data:
            data["display_anonymous"] = True
        data.pop("website", None)
        data.pop("uploads", None)
        user = self.context["request"].user
        report = ScamReport.objects.create(
            reporter=user if user.is_authenticated else None,
            pii_flags=detect(data["description"] + " " + data["title"]),
            public_summary=redact(data["description"])[:1200],
            **data,
        )
        for f, meta in getattr(self, "_checked", []):
            ev = Evidence.objects.create(report=report, file=f, original_name=f.name[:200], kind=meta.kind,
                                         mime=meta.mime, size=meta.size, sha256=meta.sha256)
            ev.scan_status = scan_field(ev.file)
            ev.save(update_fields=["scan_status"])
        ReportStatusHistory.objects.create(report=report, from_status="", to_status=report.status, note="Report received.")
        return report


class ReportPrivateSerializer(serializers.ModelSerializer):
    """Full view for the reporter and moderators only."""

    category = CategoryMiniSerializer(read_only=True)
    evidence = EvidenceSerializer(many=True, read_only=True)
    history = HistorySerializer(many=True, read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    channel_label = serializers.CharField(source="get_channel_display", read_only=True)
    incident_code = serializers.CharField(source="incident.code", default=None, read_only=True)
    reporter_name = serializers.SerializerMethodField()

    class Meta:
        model = ScamReport
        fields = ["id", "code", "category", "title", "description", "public_summary", "incident_date", "division",
                  "district", "location_note", "channel", "channel_label", "amount_lost", "indicator",
                  "display_anonymous", "consent_publish", "status", "status_label", "incident_code", "pii_flags",
                  "evidence", "history", "reporter_name", "created_at", "reviewed_at"]

    def get_reporter_name(self, o):
        return o.reporter.public_name if o.reporter_id else "Guest"


class ReportPublicSerializer(serializers.ModelSerializer):
    """What anyone may see: redacted text, approximate location, no indicator, no evidence."""

    category = CategoryMiniSerializer(read_only=True)
    title = serializers.SerializerMethodField()
    summary = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    channel_label = serializers.CharField(source="get_channel_display", read_only=True)
    incident_code = serializers.CharField(source="incident.code", default=None, read_only=True)
    reporter_name = serializers.SerializerMethodField()
    amount_lost_self_reported = serializers.DecimalField(source="amount_lost", max_digits=12, decimal_places=2,
                                                         read_only=True)

    class Meta:
        model = ScamReport
        fields = ["id", "category", "title", "summary", "division", "district", "channel", "channel_label",
                  "amount_lost_self_reported", "status", "status_label", "incident_code", "reporter_name",
                  "created_at"]

    def get_title(self, o):
        return redact(o.title)

    def get_summary(self, o):
        return redact(o.public_summary or o.description)[:1200]

    def get_reporter_name(self, o):
        return "Anonymous" if o.display_anonymous or not o.reporter_id else o.reporter.public_name
