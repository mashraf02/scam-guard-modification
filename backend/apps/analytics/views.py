from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers as _s
import csv

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count
from django.db.models.functions import TruncDay
from django.http import HttpResponse
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.core.models import ContentStatus
from apps.core.permissions import IsAnalyst
from apps.moderation.services import audit

from .services import filtered_reports, overview, trends


def _key(prefix, params):
    return prefix + ":" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def statistics(request):
    params = request.query_params.dict()
    key = _key("stats", params)
    data = cache.get(key)
    if data is None:
        data = overview(params)
        cache.set(key, data, 60)
    return Response(data)


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def statistics_trends(request):
    params = request.query_params.dict()
    key = _key("trends", params)
    data = cache.get(key)
    if data is None:
        data = trends(params)
        cache.set(key, data, 60)
    return Response(data)


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([IsAnalyst])
def export_csv(request):
    """Anonymised aggregate export for the research/analyst role (no row-level report data)."""
    k = settings.STATS_MIN_GROUP_SIZE
    rows = (filtered_reports(request.query_params.dict()).exclude(status=ContentStatus.REJECTED)
            .annotate(day=TruncDay("created_at")).values("day", "category__slug", "division", "channel")
            .annotate(count=Count("id")).order_by("day"))
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = 'attachment; filename="scamguard_aggregates.csv"'
    w = csv.writer(resp)
    w.writerow(["date", "category", "division", "channel", "count"])
    for r in rows:
        division = r["division"] if r["count"] >= k else "suppressed"
        w.writerow([r["day"].date().isoformat(), r["category__slug"], division, r["channel"], r["count"]])
    audit(request.user, "statistics.export", None, request)
    return resp
