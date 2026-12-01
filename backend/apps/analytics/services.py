"""Statistics derived only from database records, with privacy-safe geography."""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncQuarter, TruncWeek, TruncYear
from django.utils import timezone

from apps.core.models import PENDING_STATUSES, Channel, ContentStatus, ReviewStatus
from apps.intelligence.models import ScamIntelligence
from apps.news.models import NewsArticle
from apps.reports.models import Incident, ScamReport
from apps.video.models import VideoItem

PERIODS = {"today": 0, "7d": 7, "30d": 30, "90d": 90}
DEFINITIONS = {
    "total_submissions": "Every report submitted to ScamGuard in the period, including ones not yet reviewed.",
    "duplicate_linked": "Submissions a moderator linked to an incident that another submission already describes.",
    "distinct_incidents": "Separate incidents after duplicates are grouped. Rejected submissions are excluded.",
    "verified_incidents": "Incidents reviewed against ScamGuard's evidence checks. This is not a court finding.",
    "awaiting_review": "Submissions a moderator hasn't reviewed yet.",
    "reported_loss": "Money reporters say they lost. Self-reported and unconfirmed.",
    "confirmed_loss": "Losses moderators confirmed with supporting evidence.",
}


def date_range(params):
    now = timezone.now()
    p = params.get("period", "30d")
    if p == "custom":
        try:
            start = timezone.make_aware(datetime.combine(datetime.fromisoformat(params["from"]).date(), time.min))
            end = timezone.make_aware(datetime.combine(datetime.fromisoformat(params["to"]).date(), time.max))
            return start, end
        except (KeyError, ValueError):
            p = "30d"
    if p == "ytd":
        return timezone.make_aware(datetime(now.year, 1, 1)), now
    if p == "all":
        return None, now
    if p == "today":
        return timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0), now
    return now - timedelta(days=PERIODS.get(p, 30)), now


def _csv(params, key):
    return [x for x in (params.get(key) or "").split(",") if x]


def filtered_reports(params):
    start, end = date_range(params)
    qs = ScamReport.objects.all()
    if start:
        qs = qs.filter(created_at__gte=start)
    qs = qs.filter(created_at__lte=end)
    if cats := _csv(params, "category"):
        qs = qs.filter(category__slug__in=cats)
    if d := params.get("division"):
        qs = qs.filter(division=d)
    if d := params.get("district"):
        qs = qs.filter(district=d)
    if st := _csv(params, "status"):
        qs = qs.filter(status__in=st)
    if ch := _csv(params, "channel"):
        qs = qs.filter(channel__in=ch)
    return qs


def _k_anon(rows, key, k):
    """Hide location groups smaller than k so individuals can't be singled out."""
    shown, hidden = [], 0
    for r in rows:
        if r[key] and r["count"] >= k:
            shown.append(r)
        else:
            hidden += r["count"]
    if hidden:
        shown.append({key: "Other or not shared", "count": hidden})
    return shown


def overview(params):
    k = settings.STATS_MIN_GROUP_SIZE
    qs = filtered_reports(params)
    valid = qs.exclude(status=ContentStatus.REJECTED)
    linked = valid.exclude(incident=None)
    incident_ids = set(linked.values_list("incident_id", flat=True))
    distinct = len(incident_ids) + valid.filter(incident=None).count()
    verified = (Incident.objects.filter(pk__in=incident_ids, status=ContentStatus.VERIFIED).count()
                + valid.filter(incident=None, status=ContentStatus.VERIFIED).count())
    start, end = date_range(params)
    sources = params.get("source")
    news = NewsArticle.objects.filter(review_status=ReviewStatus.APPROVED, is_scam_related=True)
    vids = VideoItem.objects.filter(review_status=ReviewStatus.APPROVED)
    official = ScamIntelligence.objects.filter(review_status=ReviewStatus.APPROVED, source_type="official")
    if start:
        news, vids, official = (news.filter(created_at__gte=start), vids.filter(created_at__gte=start),
                                official.filter(created_at__gte=start))
    by_division = list(valid.values("division").annotate(count=Count("id")).order_by("-count"))
    data = {
        "period": {"start": start, "end": end},
        "metrics": {
            "total_submissions": qs.count(),
            "duplicate_linked": linked.count() - len(incident_ids),
            "distinct_incidents": distinct,
            "verified_incidents": verified,
            "awaiting_review": qs.filter(status__in=PENDING_STATUSES).count(),
            "reported_loss": float(valid.aggregate(s=Sum("amount_lost"))["s"] or 0),
            "confirmed_loss": float(Incident.objects.filter(pk__in=incident_ids).aggregate(s=Sum("confirmed_loss"))["s"] or 0),
        },
        "by_category": list(valid.values("category__slug", "category__name", "category__color")
                            .annotate(count=Count("id")).order_by("-count")),
        "by_channel": [{"channel": r["channel"], "label": Channel(r["channel"]).label, "count": r["count"]}
                       for r in valid.values("channel").annotate(count=Count("id")).order_by("-count")],
        "by_status": [{"status": r["status"], "label": ContentStatus(r["status"]).label, "count": r["count"]}
                      for r in qs.values("status").annotate(count=Count("id")).order_by("-count")],
        "by_division": _k_anon(by_division, "division", k),
        "by_district": _k_anon(list(valid.filter(division=params["division"]).values("district")
                                    .annotate(count=Count("id")).order_by("-count")), "district", k)
        if params.get("division") else [],
        "by_source": [
            {"source": "community", "label": "Community reports", "count": qs.count()},
            {"source": "news", "label": "News articles", "count": news.count()},
            {"source": "video", "label": "YouTube videos", "count": vids.count()},
            {"source": "official", "label": "Official notices", "count": official.count()},
        ] if not sources else [],
        "definitions": DEFINITIONS,
        "min_group_size": k,
        "generated_at": timezone.now(),
    }
    return data


TRUNC = {"day": TruncDay, "week": TruncWeek, "month": TruncMonth, "quarter": TruncQuarter, "year": TruncYear}


def trends(params):
    g = params.get("granularity", "day")
    qs = filtered_reports(params)
    rows = (qs.annotate(b=TRUNC.get(g, TruncDay)("created_at")).values("b")
            .annotate(submissions=Count("id"), verified=Count("id", filter=Q(status=ContentStatus.VERIFIED)))
            .order_by("b"))
    return [{"bucket": r["b"].date().isoformat() if r["b"] else None, "submissions": r["submissions"],
             "verified": r["verified"]} for r in rows]
