"""Control Room APIs: source health, connectors, credentials, logs, policy, keywords, classifier and system health."""
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.db.models import Count, Q, Sum
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.collector.connectors import REGISTRY, describe
from apps.collector.models import MonitoringTask
from apps.core.permissions import IsAdminRole, IsModerator
from apps.intelligence.models import ScamCategory
from apps.moderation.services import audit
from apps.scams.models import PublishingPolicy, ScamKeyword, ScamPost

from . import credentials
from .models import SocialEmbed, SourceConnector, SourcePlatform

SECRET_HINT = ("key", "token", "secret", "password")


class PlatformSerializer(serializers.ModelSerializer):
    class Meta:
        model = SourcePlatform
        fields = ["id", "key", "name", "kind", "website", "access_notes", "docs_url"]


class ConnectorSerializer(serializers.ModelSerializer):
    platform_name = serializers.CharField(source="platform.name", read_only=True)
    platform_kind = serializers.CharField(source="platform.kind", read_only=True)
    label = serializers.SerializerMethodField()
    credentials = serializers.SerializerMethodField()
    failed_24h = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = SourceConnector
        fields = ["id", "platform", "platform_name", "platform_kind", "name", "connector_type", "label", "config", "enabled",
                  "trust_tier", "interval_minutes", "status", "status_detail", "last_run_at", "last_success_at",
                  "next_run_at", "last_error", "consecutive_failures", "max_retries", "total_collected",
                  "total_published", "total_failed_requests", "quota", "credentials", "failed_24h", "created_at"]
        read_only_fields = ["status", "status_detail", "last_run_at", "last_success_at", "last_error", "consecutive_failures",
                            "total_collected", "total_published", "total_failed_requests", "quota", "created_at"]

    def get_label(self, obj) -> str:
        cls = REGISTRY.get(obj.connector_type)
        return cls.label if cls else obj.connector_type

    def get_credentials(self, obj) -> list:
        cls = REGISTRY.get(obj.connector_type)
        return [{"name": n, "source": credentials.credential_source(n) or None} for n in (cls.required_credentials if cls else [])]

    def validate_connector_type(self, v):
        if v not in REGISTRY:
            raise serializers.ValidationError("Unknown connector type.")
        return v

    def validate_config(self, v):
        for k in v:
            if any(h in k.lower() for h in SECRET_HINT):
                raise serializers.ValidationError(f"'{k}' looks like a secret. Store it under Credentials, not in config.")
        return v

    def validate_interval_minutes(self, v):
        if v < 5:
            raise serializers.ValidationError("Minimum interval is 5 minutes.")
        return v


class ConnectorViewSet(viewsets.ModelViewSet):
    serializer_class = ConnectorSerializer
    permission_classes = [IsAdminRole]
    pagination_class = None

    def get_queryset(self):
        day = timezone.now() - timedelta(days=1)
        qs = SourceConnector.objects.select_related("platform").annotate(
            failed_24h=Count("tasks", filter=Q(tasks__status="failed", tasks__started_at__gte=day)))
        p = self.request.query_params
        if k := p.get("kind"):
            qs = qs.filter(platform__kind=k)
        if s := p.get("status"):
            qs = qs.filter(status=s)
        return qs

    def _reset_status(self, obj):
        """After config/credential changes, let the next run decide the real status."""
        if obj.enabled and obj.status in ("pending_configuration", "error", "disabled"):
            obj.status, obj.status_detail, obj.consecutive_failures, obj.next_run_at = "active", "", 0, timezone.now()
        if not obj.enabled:
            obj.status = "disabled" if obj.status != "unavailable" else obj.status
        obj.save()

    def perform_create(self, s):
        obj = s.save(next_run_at=timezone.now())
        self._reset_status(obj)
        audit(self.request.user, "connector.create", obj, self.request)

    def perform_update(self, s):
        obj = s.save()
        self._reset_status(obj)
        audit(self.request.user, "connector.update", obj, self.request, fields=list(self.request.data.keys()))

    def perform_destroy(self, obj):
        audit(self.request.user, "connector.delete", obj, self.request)
        obj.delete()

    @action(detail=True, methods=["post"])
    def run(self, request, pk=None):
        from apps.collector.tasks import run_connector_task

        c = self.get_object()
        run_connector_task.delay(c.pk, "manual")
        audit(request.user, "connector.run", c, request)
        c.refresh_from_db()
        return Response(self.get_serializer(c).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["get"])
    def tasks(self, request, pk=None):
        return Response(TaskSerializer(MonitoringTask.objects.filter(connector_id=pk)[:50], many=True).data)


class TaskSerializer(serializers.ModelSerializer):
    connector_name = serializers.CharField(source="connector.name", read_only=True)

    class Meta:
        model = MonitoringTask
        fields = "__all__"


class TaskViewSet(viewsets.ReadOnlyModelViewSet):
    """Collection logs. ?status=failed for failed tasks."""

    serializer_class = TaskSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        qs = MonitoringTask.objects.select_related("connector")
        if s := self.request.query_params.get("status"):
            qs = qs.filter(status__in=s.split(","))
        if c := self.request.query_params.get("connector"):
            qs = qs.filter(connector_id=c)
        return qs


class PlatformViewSet(viewsets.ModelViewSet):
    serializer_class = PlatformSerializer
    permission_classes = [IsAdminRole]
    pagination_class = None
    queryset = SourcePlatform.objects.all()


class KeywordSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(slug_field="slug", queryset=ScamCategory.objects.all())

    class Meta:
        model = ScamKeyword
        fields = ["id", "category", "term", "language", "weight", "is_active"]


class KeywordViewSet(viewsets.ModelViewSet):
    serializer_class = KeywordSerializer
    permission_classes = [IsModerator]

    def get_queryset(self):
        qs = ScamKeyword.objects.select_related("category")
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category__slug=c)
        return qs


class PolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = PublishingPolicy
        exclude = ["id"]


@extend_schema(request=PolicySerializer, responses=PolicySerializer)
@api_view(["GET", "PATCH"])
@permission_classes([IsAdminRole])
def publishing_policy(request):
    pol = PublishingPolicy.objects.get_or_create(pk=1)[0]
    if request.method == "PATCH":
        s = PolicySerializer(pol, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        audit(request.user, "policy.update", pol, request, **{k: str(v) for k, v in request.data.items()})
    return Response(PolicySerializer(pol).data)


@extend_schema(responses=inline_serializer("ConnectorTypes", {"key": serializers.CharField()}, many=True))
@api_view(["GET"])
@permission_classes([IsAdminRole])
def connector_types(request):
    return Response(describe())


def _credential_names():
    names = {}
    for key, cls in REGISTRY.items():
        for n in cls.required_credentials:
            names.setdefault(n, []).append(cls.label)
    for n in ("ANTHROPIC_API_KEY",):
        names.setdefault(n, ["AI summaries (optional)"])
    for n in ("META_PAGE_ID", "META_PAGE_ACCESS_TOKEN"):
        names.setdefault(n, ["Share top alerts to your own Facebook Page"])
    names.setdefault("META_OEMBED_TOKEN", ["Facebook/Instagram previews for submitted links"])
    return names


@extend_schema(request=inline_serializer("CredIn", {"name": serializers.CharField(), "value": serializers.CharField()}),
               responses=inline_serializer("Cred", {"name": serializers.CharField()}, many=True))
@api_view(["GET", "POST", "DELETE"])
@permission_classes([IsAdminRole])
def credentials_view(request):
    """Never returns secret values: only whether each one is set, and where (environment or admin)."""
    names = _credential_names()
    if request.method in ("POST", "DELETE"):
        name = (request.data.get("name") or request.query_params.get("name") or "").strip()
        if name not in names:
            return Response({"detail": "Unknown credential name."}, status=400)
        if request.method == "POST":
            value = (request.data.get("value") or "").strip()
            if not value:
                return Response({"detail": "Value is required."}, status=400)
            if not credentials.can_store():
                return Response({"detail": "Set CREDENTIALS_ENCRYPTION_KEY on the server first, or put this key in the "
                                           "environment (.env)."}, status=400)
            credentials.set_credential(name, value, request.user)
        else:
            credentials.delete_credential(name)
        audit(request.user, f"credential.{request.method.lower()}", None, request, name=name)
        # Connectors waiting for this credential get another try now.
        types = [k for k, c in REGISTRY.items() if name in c.required_credentials]
        SourceConnector.objects.filter(connector_type__in=types, enabled=True, status="pending_configuration").update(
            status="active", status_detail="", next_run_at=timezone.now())
    return Response({"can_store": credentials.can_store(), "items": [
        {"name": n, "used_by": sorted(set(u)), "source": credentials.credential_source(n) or None} for n, u in sorted(names.items())]})


@extend_schema(request=inline_serializer("YTIn", {"value": serializers.CharField()}),
               responses=inline_serializer("YTOut", {"channel_id": serializers.CharField()}))
@api_view(["POST"])
@permission_classes([IsAdminRole])
def resolve_youtube(request):
    from apps.collector.connectors import ConnectorError
    from apps.collector.connectors.feeds import resolve_youtube_channel

    try:
        return Response({"channel_id": resolve_youtube_channel(request.data.get("value", ""))})
    except (ConnectorError, Exception) as exc:
        return Response({"detail": str(exc)[:300]}, status=400)


@extend_schema(request=None, responses=inline_serializer("ClassifierStatus", {"version": serializers.CharField()}))
@api_view(["GET", "POST"])
@permission_classes([IsAdminRole])
def classifier_view(request):
    from apps.classifier import engine
    from apps.classifier.models import TrainingExample

    b = engine.train(save=True) if request.method == "POST" else engine.get_bundle()
    if request.method == "POST":
        audit(request.user, "classifier.retrain", None, request, version=b.version)
    return Response({"model": engine.MODEL_NAME, "version": b.version, "trained_at": b.trained_at, "metrics": b.metrics,
                     "admin_examples": TrainingExample.objects.filter(source="admin").count(),
                     "llm_provider": _llm_status()})


def _llm_status():
    from apps.ai_assistant.providers import get_provider

    if settings.AI_PROVIDER in ("", "none"):
        return "off (local model only)"
    p = get_provider()
    return f"{p.name} ({'connected' if p.available else 'not configured: local model only'})"


@extend_schema(responses=inline_serializer("SystemHealth", {"ok": serializers.BooleanField()}))
@api_view(["GET"])
@permission_classes([IsAdminRole])
def system_health(request):
    out = {}
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        out["database"] = {"ok": True, "engine": connection.vendor}
    except Exception as exc:
        out["database"] = {"ok": False, "error": str(exc)[:200]}
    try:
        cache.set("sg:ping", 1, 10)
        out["cache"] = {"ok": cache.get("sg:ping") == 1, "backend": settings.CACHES["default"]["BACKEND"].rsplit(".", 1)[-1]}
    except Exception as exc:
        out["cache"] = {"ok": False, "error": str(exc)[:200]}
    beat = cache.get("sg:beat")
    eager = getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False)
    out["scheduler"] = {"ok": bool(beat) and (timezone.now().timestamp() - beat) < 180, "last_beat": beat, "eager_mode": eager}
    day = timezone.now() - timedelta(days=1)
    by_status = dict(SourceConnector.objects.values_list("status").annotate(n=Count("id")))
    out["connectors"] = {"by_status": by_status, "enabled": SourceConnector.objects.filter(enabled=True).count(),
                         "need_attention": SourceConnector.objects.filter(status="error").count()}
    tasks = MonitoringTask.objects.filter(started_at__gte=day)
    out["last_24h"] = {"runs": tasks.count(), "failed": tasks.filter(status="failed").count(),
                       "rate_limited": tasks.filter(status="rate_limited").count(),
                       **tasks.aggregate(fetched=Sum("fetched"), created=Sum("created"), published=Sum("published"),
                                         held=Sum("held"), duplicates=Sum("duplicates"), irrelevant=Sum("irrelevant"))}
    out["review_queue"] = {"held": ScamPost.objects.filter(publication_status="held").count(),
                           "ai_detected_unreviewed": ScamPost.objects.filter(publish_label="ai_detected",
                                                                             verification_status="under_review").count()}
    out["quotas"] = [{"connector": c.name, **c.quota} for c in SourceConnector.objects.exclude(quota={})]
    out["ok"] = out["database"]["ok"] and out["cache"]["ok"] and out["connectors"]["need_attention"] == 0
    return Response(out)


@extend_schema(responses=inline_serializer("PublicSource", {"name": serializers.CharField()}, many=True))
@api_view(["GET"])
@permission_classes([AllowAny])
def public_sources(request):
    """Transparency list (About page, Source network): what ScamGuard monitors, whether each source is working,
    how much it has contributed, and its latest published items. No secrets or configs are exposed."""
    from django.core.cache import cache

    data = cache.get("sg:public-sources")
    if data is None:
        rows = SourceConnector.objects.select_related("platform").order_by("platform__kind", "platform__name", "name")
        latest = {}
        for key in {c.platform.key for c in rows}:
            latest[key] = [{"id": str(p.pk), "title": p.generated_title, "published_at": p.published_at, "video_id": p.video_id}
                           for p in ScamPost.objects.filter(publication_status="published", source_platform=key)
                           .order_by("-published_at").only("id", "generated_title", "published_at", "video_id")[:3]]
        data = [{"id": c.pk, "platform": c.platform.name, "platform_key": c.platform.key, "kind": c.platform.kind, "name": c.name,
                 "type": c.connector_type, "label": getattr(REGISTRY.get(c.connector_type), "label", c.connector_type),
                 "status": c.status, "enabled": c.enabled, "trust": c.trust_tier, "interval_minutes": c.interval_minutes,
                 "last_success_at": c.last_success_at, "total_collected": c.total_collected, "total_published": c.total_published,
                 "website": c.platform.website, "latest": latest.get(c.platform.key, []),
                 "note": c.platform.access_notes if c.status in ("unavailable", "pending_configuration") else ""} for c in rows]
        cache.set("sg:public-sources", data, 120)
    return Response(data)


class SocialEmbedSerializer(serializers.ModelSerializer):
    class Meta:
        model = SocialEmbed
        fields = ["id", "platform", "name", "url", "description", "order", "is_active"]

    def validate(self, d):
        url = d.get("url", getattr(self.instance, "url", ""))
        plat = d.get("platform", getattr(self.instance, "platform", "facebook"))
        hosts = {"facebook": ("facebook.com",), "youtube": ("youtube.com",)}[plat]
        from urllib.parse import urlparse

        host = (urlparse(url).hostname or "").lower()
        if not any(host == h or host.endswith("." + h) for h in hosts):
            raise serializers.ValidationError({"url": f"Use a public {plat} URL."})
        return d


@extend_schema(responses=SocialEmbedSerializer(many=True))
@api_view(["GET"])
@permission_classes([AllowAny])
def public_embeds(request):
    return Response(SocialEmbedSerializer(SocialEmbed.objects.filter(is_active=True), many=True).data)


class SocialEmbedViewSet(viewsets.ModelViewSet):
    serializer_class = SocialEmbedSerializer
    permission_classes = [IsAdminRole]
    pagination_class = None
    queryset = SocialEmbed.objects.all()


@extend_schema(responses=inline_serializer("FacebookStatus", {"configured": serializers.BooleanField()}))
@api_view(["GET"])
@permission_classes([IsAdminRole])
def facebook_status(request):
    from . import facebook
    from .models import FacebookShare

    return Response({"configured": facebook.configured(),
                     "max_per_day": getattr(settings, "META_PAGE_MAX_POSTS_PER_DAY", 6),
                     "recent": [{"post": str(s.post_id), "title": s.post.generated_title, "fb_post_id": s.fb_post_id,
                                 "error": s.error, "shared_at": s.shared_at} for s in FacebookShare.objects.select_related("post")[:20]]})
