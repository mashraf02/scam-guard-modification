from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers as _s
from django.conf import settings
from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from apps.ai_assistant.providers import get_provider
from apps.core.permissions import IsAdminRole
from apps.moderation.services import audit
from apps.news.models import NewsSource
from apps.video.models import YouTubeChannel

from .models import AutomationJob, JobExecution, SocialSource
from .services import run_job, sync_jobs


class ExecutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobExecution
        fields = ["id", "started_at", "finished_at", "status", "attempt", "items", "message", "triggered_by"]


class JobSerializer(serializers.ModelSerializer):
    class Meta:
        model = AutomationJob
        fields = ["id", "key", "name", "kind", "target_id", "enabled", "interval_minutes", "last_run_at", "next_run_at",
                  "last_status", "last_error", "consecutive_failures", "max_retries", "meta"]
        read_only_fields = ["key", "kind", "target_id", "last_run_at", "last_status", "last_error",
                            "consecutive_failures", "meta"]


class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer
    permission_classes = [IsAdminRole]
    pagination_class = None
    http_method_names = ["get", "patch", "post"]

    def get_queryset(self):
        sync_jobs()
        return AutomationJob.objects.all()

    def perform_update(self, serializer):
        job = serializer.save()
        audit(self.request.user, "automation.update", job, self.request, enabled=job.enabled,
              interval=job.interval_minutes)

    @action(detail=True, methods=["post"])
    def run(self, request, pk=None):
        job = self.get_object()
        audit(request.user, "automation.run_now", job, request)
        ex = run_job(job, triggered_by=f"admin:{request.user.username}")
        return Response(ExecutionSerializer(ex).data)

    @action(detail=True)
    def executions(self, request, pk=None):
        return Response(ExecutionSerializer(self.get_object().executions.all()[:30], many=True).data)


class NewsSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NewsSource
        fields = "__all__"
        read_only_fields = ["last_run_at", "last_error"]


class ChannelSerializer(serializers.ModelSerializer):
    class Meta:
        model = YouTubeChannel
        fields = "__all__"
        read_only_fields = ["last_run_at", "last_error"]


class _Audited(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    pagination_class = None

    def perform_create(self, s):
        obj = s.save()
        sync_jobs()
        audit(self.request.user, f"source.create", obj, self.request)

    def perform_update(self, s):
        obj = s.save()
        sync_jobs()
        audit(self.request.user, f"source.update", obj, self.request)

    def perform_destroy(self, obj):
        audit(self.request.user, f"source.delete", obj, self.request)
        obj.delete()
        sync_jobs()


class NewsSourceViewSet(_Audited):
    serializer_class = NewsSourceSerializer
    queryset = NewsSource.objects.all().order_by("name")


class ChannelViewSet(_Audited):
    serializer_class = ChannelSerializer
    queryset = YouTubeChannel.objects.all().order_by("title")


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([IsAdminRole])
def connector_status(request):
    """Honest view of what is and isn't connected."""
    return Response({
        "youtube": {"configured": bool(settings.YOUTUBE_API_KEY)},
        "ai": {"configured": get_provider().available, "provider": settings.AI_PROVIDER, "model": settings.ANTHROPIC_MODEL},
        "malware_scanning": {"configured": bool(settings.CLAMAV_HOST)},
        "celery": {"eager": settings.CELERY_TASK_ALWAYS_EAGER},
        "email": {"backend": settings.EMAIL_BACKEND.split(".")[-2]},
        "social": [{"platform": s.get_platform_display(), "name": s.name, "url": s.url, "status": s.status}
                   for s in SocialSource.objects.all()],
    })
