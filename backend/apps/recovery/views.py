from rest_framework import serializers, viewsets
from rest_framework.response import Response

from .models import RecoveryGuide, RecoveryStep


class StepSerializer(serializers.ModelSerializer):
    phase_label = serializers.CharField(source="get_phase_display")

    class Meta:
        model = RecoveryStep
        fields = ["id", "phase", "phase_label", "situations", "text", "detail", "link", "link_label"]


class GuideSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecoveryGuide
        fields = ["slug", "provider", "title", "summary", "situations", "official_url", "official_label", "icon"]


class RecoveryViewSet(viewsets.ReadOnlyModelViewSet):
    """Guided self-help. ScamGuard never asks for passwords, OTPs, PINs or recovery codes."""

    serializer_class = GuideSerializer
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        return RecoveryGuide.objects.filter(is_published=True)

    def retrieve(self, request, *args, **kwargs):
        guide = self.get_object()
        situation = request.query_params.get("situation")
        steps = [s for s in guide.steps.all() if not s.situations or not situation or situation in s.situations]
        return Response({**GuideSerializer(guide).data, "steps": StepSerializer(steps, many=True).data,
                         "never_share": ["passwords", "OTP codes", "PINs", "recovery codes", "remote access"]})
