"""Job registry and the runner used by both Celery beat and the admin 'Run now' button."""
from datetime import timedelta

from django.utils import timezone

from .models import AutomationJob, JobExecution

GLOBAL_JOBS = [
    ("video_availability", "video_availability", "Check YouTube video availability", 720),
    ("ai_enrichment", "ai_enrichment", "AI enrichment of items still missing a summary", 120),
    ("daily_snapshot", "daily_snapshot", "Daily statistics snapshot", 1440),
]


def sync_jobs():
    from apps.news.models import NewsSource
    from apps.video.models import YouTubeChannel

    keep = set()
    for key, kind, name, interval in GLOBAL_JOBS:
        AutomationJob.objects.get_or_create(key=key, defaults={"kind": kind, "name": name, "interval_minutes": interval,
                                                               "next_run_at": timezone.now()})
        keep.add(key)
    for s in NewsSource.objects.exclude(method="manual"):
        key = f"news:{s.pk}"
        job, _ = AutomationJob.objects.update_or_create(key=key, defaults={
            "kind": "news_source", "name": f"News · {s.name}", "target_id": str(s.pk),
            "interval_minutes": s.scan_minutes})
        if not s.is_active and job.enabled:
            job.enabled = False
            job.save(update_fields=["enabled"])
        keep.add(key)
    for c in YouTubeChannel.objects.all():
        key = f"youtube:{c.pk}"
        AutomationJob.objects.update_or_create(key=key, defaults={
            "kind": "youtube_channel", "name": f"YouTube · {c.title or c.channel_id}", "target_id": str(c.pk),
            "interval_minutes": c.scan_minutes, "enabled": c.is_active})
        keep.add(key)
    AutomationJob.objects.exclude(key__in=keep).delete()


def _handler(job):
    from apps.ai_assistant.enrich import enrich_news, enrich_video
    from apps.news.connectors import ingest
    from apps.news.models import NewsArticle, NewsSource
    from apps.video.connectors import check_availability, discover
    from apps.video.models import VideoItem, YouTubeChannel

    if job.kind == "news_source":
        run = ingest(NewsSource.objects.get(pk=job.target_id))
        return run.created, f"fetched {run.fetched}, new {run.created}, duplicates {run.duplicates}, skipped {run.skipped}", 0
    if job.kind == "youtube_channel":
        created, units = discover(YouTubeChannel.objects.get(pk=job.target_id))
        return created, f"{created} new videos", units
    if job.kind == "video_availability":
        changed, units = check_availability()
        return changed, f"{changed} videos changed availability", units
    if job.kind == "ai_enrichment":
        n = 0
        for a in NewsArticle.objects.filter(ai_generated_at__isnull=True, duplicate_of__isnull=True)[:20]:
            enrich_news(a)
            n += 1
        for v in VideoItem.objects.filter(ai_model="")[:20]:
            enrich_video(v)
            n += 1
        return n, f"enriched {n} items", 0
    if job.kind == "daily_snapshot":
        from apps.analytics.models import DailySnapshot
        from apps.analytics.services import overview

        DailySnapshot.objects.update_or_create(date=timezone.localdate(), defaults={"metrics": overview({"period": "all"})})
        return 1, "snapshot stored", 0
    raise ValueError(f"Unknown job kind {job.kind}")


def run_job(job: AutomationJob, triggered_by="schedule") -> JobExecution:
    from apps.news.connectors import NotConfigured

    ex = JobExecution.objects.create(job=job, triggered_by=triggered_by, attempt=job.consecutive_failures + 1)
    now = timezone.now()
    try:
        items, message, units = _handler(job)
        ex.status, ex.items, ex.message = "success", items, message
        job.last_status, job.last_error, job.consecutive_failures = "success", "", 0
        job.next_run_at = now + timedelta(minutes=job.interval_minutes)
        if units:
            day = timezone.localdate().isoformat()
            q = job.meta.get("quota", {})
            q = {"date": day, "units": (q.get("units", 0) if q.get("date") == day else 0) + units}
            job.meta = {**job.meta, "quota": q}
    except NotConfigured as exc:
        ex.status, ex.message = "not_configured", str(exc)
        job.last_status, job.last_error = "not_configured", str(exc)[:500]
        job.next_run_at = now + timedelta(minutes=job.interval_minutes)
    except Exception as exc:
        job.consecutive_failures += 1
        ex.status, ex.message = "error", str(exc)[:2000]
        job.last_error = str(exc)[:500]
        if job.consecutive_failures < job.max_retries:  # bounded exponential backoff
            job.last_status = "retrying"
            job.next_run_at = now + timedelta(minutes=min(5 * 2 ** (job.consecutive_failures - 1), job.interval_minutes))
        else:
            job.last_status = "failed"
            job.next_run_at = now + timedelta(minutes=job.interval_minutes)
            job.consecutive_failures = 0
    ex.finished_at = timezone.now()
    ex.save()
    job.last_run_at = now
    job.save()
    return ex
