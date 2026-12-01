import re
from datetime import timedelta

from django.utils import timezone

from apps.core.redaction import redact
from apps.moderation.services import record
from apps.notifications.models import notify

from .models import Incident, ReportStatusHistory, ScamReport

STATUS_MESSAGES = {
    "under_review": "A moderator is reviewing your report.",
    "community_reported": "Your report is published as a community report.",
    "verified": "Your report was verified by ScamGuard moderators.",
    "disputed": "Your report is marked as disputed while we review conflicting information.",
    "rejected": "Your report could not be published.",
    "archived": "Your report was archived.",
}


def change_status(report: ScamReport, to_status: str, actor=None, note="", request=None, action=None):
    if report.status == to_status:
        return report
    old = report.status
    report.status = to_status
    report.reviewed_at = timezone.now()
    if not report.public_summary:
        report.public_summary = redact(report.description)[:1200]
    report.save(update_fields=["status", "reviewed_at", "public_summary", "updated_at"])
    ReportStatusHistory.objects.create(report=report, from_status=old, to_status=to_status, actor=actor, note=note[:500])
    record(actor, "report", report, action or to_status, old, to_status, note, request)
    if report.reporter_id:
        notify(report.reporter, "report_status", f"Report {report.code}: {report.get_status_display()}",
               note or STATUS_MESSAGES.get(to_status, ""), f"/me/reports/{report.pk}")
    return report


def link_incident(report: ScamReport, incident_code: str | None, actor=None, request=None) -> Incident:
    """Attach the report to an existing incident, or open a new one ('new')."""
    if incident_code and incident_code != "new":
        incident = Incident.objects.get(code=incident_code)
    else:
        incident = Incident.objects.create(title=redact(report.title), category=report.category,
                                           first_seen=report.incident_date or report.created_at.date())
    report.incident = incident
    report.save(update_fields=["incident", "updated_at"])
    record(actor, "report", report, "mark_duplicate", note=f"Linked to {incident.code}", request=request)
    return incident


def _tokens(text):
    return {w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 3}


def similar_reports(report: ScamReport, limit=5):
    """Duplicate candidates: same indicator, or same category + overlapping title words within 45 days."""
    window = report.created_at - timedelta(days=45)
    qs = ScamReport.objects.exclude(pk=report.pk).filter(created_at__gte=window)
    out = []
    if report.indicator:
        for r in qs.filter(indicator__iexact=report.indicator)[:limit]:
            out.append((1.0, r))
    mine = _tokens(report.title + " " + report.description[:300])
    for r in qs.filter(category=report.category).exclude(pk__in=[x.pk for _, x in out])[:200]:
        theirs = _tokens(r.title + " " + r.description[:300])
        if mine and theirs:
            score = len(mine & theirs) / len(mine | theirs)
            if score >= 0.25:
                out.append((round(score, 2), r))
    return sorted(out, key=lambda x: -x[0])[:limit]
