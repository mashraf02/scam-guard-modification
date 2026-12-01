from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, parsers, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.core.models import PUBLIC_STATUSES
from apps.core.permissions import is_moderator
from apps.core.signing import signed_url
from apps.moderation.services import audit

from .models import Evidence, ScamReport
from .serializers import (
    HistorySerializer, ReportCreateSerializer, ReportPrivateSerializer, ReportPublicSerializer,
)
from .services import similar_reports


class SubmitThrottle(ScopedRateThrottle):
    def allow_request(self, request, view):
        if view.action != "create":
            return True
        self.scope = "submit" if request.user.is_authenticated else "guest_submit"
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        ident = request.user.pk if request.user.is_authenticated else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class ReportViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Public list = consented, moderated, redacted stories. Full detail only for the reporter and moderators."""

    parser_classes = [parsers.MultiPartParser, parsers.FormParser, parsers.JSONParser]
    throttle_classes = [SubmitThrottle]
    filterset_fields = ["channel", "division", "status"]
    search_fields = ["title", "public_summary"]
    ordering_fields = ["created_at"]

    def get_permissions(self):
        if self.action in ("create", "list", "retrieve", "track"):
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = ScamReport.objects.select_related("category", "incident", "reporter")
        if self.action == "list":
            qs = qs.filter(status__in=PUBLIC_STATUSES, consent_publish=True)
            if c := self.request.query_params.get("category"):
                qs = qs.filter(category__slug=c)
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return ReportCreateSerializer
        if self.action == "list":
            return ReportPublicSerializer
        return ReportPrivateSerializer

    def _can_see_private(self, report):
        u = self.request.user
        return is_moderator(u) or (u.is_authenticated and report.reporter_id == u.id)

    def create(self, request, *args, **kwargs):
        if not request.user.is_authenticated and not request.data.get("guest_email"):
            raise ValidationError({"guest_email": ["Add an email so we can send status updates, or sign in."]})
        response = super().create(request, *args, **kwargs)
        return response

    def retrieve(self, request, *args, **kwargs):
        report = self.get_object()
        if self._can_see_private(report):
            if is_moderator(request.user) and report.reporter_id != request.user.id:
                audit(request.user, "report.view_private", report, request)
            return Response(ReportPrivateSerializer(report, context=self.get_serializer_context()).data)
        if report.status in PUBLIC_STATUSES and report.consent_publish:
            return Response(ReportPublicSerializer(report).data)
        raise NotFound()

    @action(detail=False)
    def mine(self, request):
        qs = ScamReport.objects.filter(reporter=request.user).select_related("category", "incident")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(ReportPrivateSerializer(page, many=True).data)

    @extend_schema(description="Status lookup for guest reporters using the report code and email.")
    @action(detail=False)
    def track(self, request):
        code, email = request.query_params.get("code", "").strip().upper(), request.query_params.get("email", "")
        report = ScamReport.objects.filter(code=code).filter(
            Q(guest_email__iexact=email) | Q(reporter__email__iexact=email)).first() if code and email else None
        if not report:
            raise NotFound("No report matches that code and email.")
        return Response({"code": report.code, "status": report.status, "status_label": report.get_status_display(),
                         "history": HistorySerializer(report.history.all(), many=True).data})

    @action(detail=True, url_path=r"evidence/(?P<evidence_id>[^/.]+)/url")
    def evidence_url(self, request, pk=None, evidence_id=None):
        report = ScamReport.objects.filter(pk=pk).first()
        if not report or not self._can_see_private(report):
            raise PermissionDenied()
        ev = Evidence.objects.filter(pk=evidence_id, report=report).first()
        if not ev:
            raise NotFound()
        if ev.scan_status == "infected":
            raise PermissionDenied("This file failed the malware scan and is quarantined.")
        audit(request.user, "evidence.access", ev, request, report=report.code)
        return Response({"url": signed_url(request, "evidence", ev.pk), "expires_in": 300})

    @action(detail=True)
    def similar(self, request, pk=None):
        if not is_moderator(request.user):
            raise PermissionDenied()
        report = ScamReport.objects.get(pk=pk)
        return Response([{"score": s, "id": str(r.pk), "code": r.code, "title": r.title, "status": r.status,
                          "incident_code": r.incident.code if r.incident_id else None}
                         for s, r in similar_reports(report)])
