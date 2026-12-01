"""Public 'Submit a scam link' endpoint + moderator queue."""
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

from apps.core.permissions import IsModerator
from apps.intelligence.models import ScamCategory
from apps.intelligence.views import CategoryMiniSerializer
from apps.moderation.services import audit

from . import submissions as svc
from .models import LinkSubmission, ScamPost


class SubmitAnon(AnonRateThrottle):
    rate = "10/hour"


class SubmitUser(UserRateThrottle):
    rate = "30/hour"


class SubmissionIn(serializers.Serializer):
    url = serializers.URLField(max_length=1000)
    description = serializers.CharField(min_length=15, max_length=2000)
    category = serializers.SlugField(required=False, allow_blank=True)
    contact_email = serializers.EmailField(required=False, allow_blank=True)
    consent = serializers.BooleanField()
    website = serializers.CharField(required=False, allow_blank=True)  # honeypot: must stay empty

    def validate_consent(self, v):
        if not v:
            raise serializers.ValidationError("Please confirm the statement before submitting.")
        return v

    def validate_url(self, v):
        if not v.lower().startswith(("http://", "https://")):
            raise serializers.ValidationError("Use a full link starting with http:// or https://")
        return v


def _ip(request):
    return (request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", ""))


@extend_schema(request=SubmissionIn, responses=inline_serializer("SubmissionOut", {"code": serializers.CharField(), "status": serializers.CharField()}))
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([SubmitAnon, SubmitUser])
def submit_link(request):
    s = SubmissionIn(data=request.data)
    s.is_valid(raise_exception=True)
    d = s.validated_data
    if d.get("website"):  # bots fill hidden fields; answer normally but store nothing
        return Response({"code": "LS-000000", "status": "pending", "duplicate": False}, status=201)
    cat = ScamCategory.objects.filter(slug=d.get("category")).first() if d.get("category") else None
    sub, created = svc.create(d["url"], d["description"].strip(), category=cat, user=request.user, email=d.get("contact_email", ""),
                              ip=_ip(request), consent=True)
    if created:
        from .tasks import process_submission_task

        process_submission_task.delay(str(sub.pk))
    return Response({"code": sub.code, "status": sub.status, "duplicate": not created, "platform": sub.platform}, status=201)


@extend_schema(responses=inline_serializer("SubmissionTrack", {"status": serializers.CharField()}))
@api_view(["GET"])
@permission_classes([AllowAny])
def track_link(request):
    sub = get_object_or_404(LinkSubmission, code=(request.query_params.get("code") or "").strip().upper())
    return Response({"code": sub.code, "status": sub.status, "status_label": sub.get_status_display(), "platform": sub.platform,
                     "submitted_at": sub.created_at, "reviewed_at": sub.reviewed_at,
                     "published_id": str(sub.post_id) if sub.status == "approved" and sub.post_id else None})


class SubmissionSerializer(serializers.ModelSerializer):
    category = CategoryMiniSerializer(read_only=True)
    suggested_category = CategoryMiniSerializer(read_only=True)
    submitter_name = serializers.CharField(source="submitter.username", default=None, read_only=True)

    class Meta:
        model = LinkSubmission
        exclude = ["ip_hash"]


class SubmissionAction(serializers.Serializer):
    action = serializers.ChoiceField(choices=["approve", "reject", "spam", "duplicate", "reprocess"])
    title = serializers.CharField(required=False, allow_blank=True, max_length=300)
    summary = serializers.CharField(required=False, allow_blank=True, max_length=1200)
    category = serializers.SlugField(required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    duplicate_of = serializers.UUIDField(required=False)
    not_scam = serializers.BooleanField(required=False, default=False)


class SubmissionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = SubmissionSerializer
    permission_classes = [IsModerator]

    def get_queryset(self):
        qs = LinkSubmission.objects.select_related("category", "suggested_category", "submitter")
        st = self.request.query_params.get("status", "open") if self.action == "list" else "all"
        if st == "open":
            qs = qs.filter(status__in=svc.OPEN)
        elif st != "all":
            qs = qs.filter(status=st)
        if p := self.request.query_params.get("platform"):
            qs = qs.filter(platform=p)
        return qs.order_by("-submission_count", "-created_at") if st == "open" else qs

    @extend_schema(request=SubmissionAction, responses=SubmissionSerializer)
    @action(detail=True, methods=["post"])
    def act(self, request, pk=None):
        sub = self.get_object()
        s = SubmissionAction(data=request.data)
        s.is_valid(raise_exception=True)
        d, a = s.validated_data, s.validated_data["action"]
        if a == "approve":
            svc.approve(sub, request.user, title=d.get("title", ""), summary=d.get("summary", ""),
                        category_slug=d.get("category", ""), note=d.get("note", ""))
        elif a == "reprocess":
            svc.process(sub)
        elif a == "duplicate":
            post = get_object_or_404(ScamPost, pk=d.get("duplicate_of")) if d.get("duplicate_of") else None
            svc.close(sub, request.user, "duplicate", d.get("note", ""), duplicate_of=post)
        else:
            svc.close(sub, request.user, "rejected" if a == "reject" else "spam", d.get("note", ""), not_scam=d.get("not_scam", False))
        audit(request.user, f"submission.{a}", sub, request)
        sub.refresh_from_db()
        return Response(SubmissionSerializer(sub).data)
