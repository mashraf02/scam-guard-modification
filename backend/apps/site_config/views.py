from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers as _s
from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsAdminRole, is_admin
from apps.moderation.services import audit

from .contrast import on_color, validate_tokens
from .models import PRESETS, SECTION_KEYS, HomepageSection, SiteSettings, ThemeConfiguration


def ensure_sections():
    existing = set(HomepageSection.objects.values_list("key", flat=True))
    for i, (key, title) in enumerate(SECTION_KEYS):
        if key not in existing:
            HomepageSection.objects.create(key=key, title=title, order=i)


def published_homepage(s: SiteSettings):
    if s.homepage_published:
        # Sections added in a later release appear (enabled, at the end) until an admin republishes the layout.
        ensure_sections()
        out = list(s.homepage_published)
        have = {x["key"] for x in out}
        missing = {x.key: x.as_dict() for x in HomepageSection.objects.filter(key__in=[k for k, _ in SECTION_KEYS if k not in have])}
        order = [k for k, _ in SECTION_KEYS]
        for k in order:  # new sections go right after the section that precedes them by default
            if k in missing:
                prev = [o for o in order[: order.index(k)] if o in {x["key"] for x in out}]
                at = next((i + 1 for i, x in enumerate(out) if prev and x["key"] == prev[-1]), 0)
                out.insert(at, missing[k])
        return [{**x, "order": i} for i, x in enumerate(out)]  # keep the merged order when sorted later
    ensure_sections()
    return [x.as_dict() for x in HomepageSection.objects.all()]


def public_tokens():
    t = ThemeConfiguration.current_tokens()
    return {**t, "on_primary": on_color(t["primary"]), "on_secondary": on_color(t["secondary"]),
            "on_danger": on_color(t["danger"])}


class SettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        exclude = ["id", "homepage_published"]
        read_only_fields = ["homepage_published_at", "updated_at"]


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def site_config(request):
    """Everything the public frontend needs to render chrome: settings, theme tokens, homepage layout."""
    s = SiteSettings.load()
    preview = request.query_params.get("preview") == "1" and is_admin(request.user)
    if preview:
        ensure_sections()
        homepage = [x.as_dict() for x in HomepageSection.objects.all()]
    else:
        homepage = published_homepage(s)
    return Response({
        "site_name": s.site_name, "tagline": s.tagline, "contact_email": s.contact_email,
        "footer_note": s.footer_note, "stats_disclosure": s.stats_disclosure,
        "theme": public_tokens(),
        "homepage": [x for x in sorted(homepage, key=lambda x: x["order"]) if x["is_enabled"] or preview],
        "preview": preview,
    })


class ThemeSerializer(serializers.ModelSerializer):
    created_by = serializers.CharField(source="created_by.username", read_only=True, default=None)

    class Meta:
        model = ThemeConfiguration
        fields = ["id", "version", "name", "status", "tokens", "note", "created_by", "created_at", "published_at"]
        read_only_fields = ["version", "status", "created_at", "published_at"]

    def validate_tokens(self, tokens):
        report = validate_tokens(tokens or {})
        if report["errors"] and set(report["errors"]) - {"contrast"}:
            raise ValidationError({k: v for k, v in report["errors"].items() if k != "contrast"})
        return report["tokens"]


class ThemeViewSet(viewsets.ModelViewSet):
    """Theme Studio: drafts are editable; publishing archives the previous live version; rollback re-publishes."""

    serializer_class = ThemeSerializer
    permission_classes = [IsAdminRole]
    queryset = ThemeConfiguration.objects.all()
    pagination_class = None
    http_method_names = ["get", "post", "patch", "delete"]

    def perform_create(self, serializer):
        obj = serializer.save(created_by=self.request.user)
        audit(self.request.user, "theme.create_draft", obj, self.request)

    def perform_update(self, serializer):
        if serializer.instance.status != "draft":
            raise ValidationError("Only drafts can be edited. Duplicate this version to make changes.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.status == "published":
            raise ValidationError("The live theme can't be deleted.")
        instance.delete()

    @action(detail=False, methods=["post"])
    def validate(self, request):
        return Response(validate_tokens(request.data.get("tokens", {})))

    @action(detail=False, methods=["get"])
    def presets(self, request):
        return Response(PRESETS)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        theme = self.get_object()
        report = validate_tokens(theme.tokens)
        if not report["valid"]:
            return Response({"error": {"code": "contrast", "message": "This theme fails readability checks.",
                                       "fields": report["errors"]}}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            ThemeConfiguration.objects.filter(status="published").update(status="archived")
            theme.status = "published"
            theme.published_at = timezone.now()
            theme.save()
        audit(request.user, "theme.publish", theme, request, version=theme.version)
        return Response(self.get_serializer(theme).data)

    @action(detail=True, methods=["post"])
    def duplicate(self, request, pk=None):
        src = self.get_object()
        copy = ThemeConfiguration.objects.create(name=f"{src.name} (copy)", tokens=src.tokens, created_by=request.user)
        return Response(self.get_serializer(copy).data, status=201)


class HomepageView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        ensure_sections()
        s = SiteSettings.load()
        return Response({"sections": [x.as_dict() for x in HomepageSection.objects.all()],
                         "published_at": s.homepage_published_at})

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def put(self, request):
        ensure_sections()
        rows = request.data.get("sections", [])
        keys = {k for k, _ in SECTION_KEYS}
        for i, row in enumerate(rows):
            if row.get("key") not in keys:
                raise ValidationError(f"Unknown section: {row.get('key')}")
            HomepageSection.objects.filter(key=row["key"]).update(
                title=str(row.get("title", ""))[:80] or dict(SECTION_KEYS)[row["key"]],
                description=str(row.get("description", ""))[:200],
                is_enabled=bool(row.get("is_enabled", True)), order=i,
                config=row.get("config") if isinstance(row.get("config"), dict) else {},
            )
        audit(request.user, "homepage.save_draft", None, request)
        return self.get(request)


@extend_schema(request=None, responses=OpenApiTypes.OBJECT)
@api_view(["POST"])
@permission_classes([IsAdminRole])
def publish_homepage(request):
    ensure_sections()
    s = SiteSettings.load()
    s.homepage_published = [x.as_dict() for x in HomepageSection.objects.all()]
    s.homepage_published_at = timezone.now()
    s.save()
    audit(request.user, "homepage.publish", None, request)
    return Response({"published_at": s.homepage_published_at})


class SettingsView(APIView):
    permission_classes = [IsAdminRole]
    serializer_class = SettingsSerializer

    def get(self, request):
        return Response(SettingsSerializer(SiteSettings.load()).data)

    def patch(self, request):
        s = SettingsSerializer(SiteSettings.load(), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        audit(request.user, "settings.update", s.instance, request, fields=list(request.data.keys()))
        return Response(s.data)
