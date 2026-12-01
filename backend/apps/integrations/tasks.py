from datetime import timedelta

from celery import shared_task
from django.db.models import Q
from django.utils import timezone


@shared_task
def dispatch_due_jobs():
    from .models import AutomationJob

    due = AutomationJob.objects.filter(enabled=True).filter(Q(next_run_at__lte=timezone.now()) | Q(next_run_at__isnull=True))
    for job in due:
        # Push next_run forward first so a slow job isn't dispatched twice.
        AutomationJob.objects.filter(pk=job.pk).update(next_run_at=timezone.now() + timedelta(minutes=job.interval_minutes))
        run_job_task.delay(job.pk)
    return due.count()


@shared_task
def run_job_task(job_id, triggered_by="schedule"):
    from .models import AutomationJob
    from .services import run_job

    job = AutomationJob.objects.filter(pk=job_id).first()
    if job:
        run_job(job, triggered_by)
