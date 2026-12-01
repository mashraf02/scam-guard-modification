from celery import shared_task

from . import pipeline


@shared_task(ignore_result=True)
def dispatch_due_connectors():
    """Runs every minute from Celery Beat. Each connector gets its own task so one failure never blocks others."""
    from django.core.cache import cache
    from django.utils import timezone

    cache.set("sg:beat", timezone.now().timestamp(), 600)  # scheduler heartbeat for the health dashboard
    ids = list(pipeline.due_connectors())
    for cid in ids:
        run_connector_task.delay(cid)
    return len(ids)


@shared_task(bind=True, acks_late=True, max_retries=0, soft_time_limit=600, time_limit=900)
def run_connector_task(self, connector_id, triggered_by="schedule"):
    t = pipeline.run_connector(connector_id, triggered_by)
    return t.status if t else "skipped"


@shared_task(ignore_result=True)
def recover_stale_runs():
    """A worker killed mid-run leaves a MonitoringTask 'running'. Close it so logs stay truthful; the connector's
    next_run_at is already in the database, so the schedule continues on its own."""
    from datetime import timedelta

    from django.utils import timezone

    from .models import MonitoringTask

    cutoff = timezone.now() - timedelta(minutes=45)
    return MonitoringTask.objects.filter(status="running", started_at__lt=cutoff).update(
        status="failed", finished_at=timezone.now(), message="Run interrupted (worker restarted or timed out).")
