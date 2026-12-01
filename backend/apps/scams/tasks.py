from datetime import timedelta

from celery import shared_task
from django.utils import timezone


@shared_task(bind=True, max_retries=3, default_retry_delay=120, acks_late=True)
def process_submission_task(self, sub_id):
    from .models import LinkSubmission
    from .submissions import process

    sub = LinkSubmission.objects.filter(pk=sub_id).first()
    if not sub:
        return "missing"
    try:
        process(sub)
    except Exception as exc:  # network trouble: retry later; the submission stays safely in review
        raise self.retry(exc=exc)
    return sub.metadata_status


@shared_task(ignore_result=True)
def retry_unprocessed_submissions():
    """Picks up submissions whose processing never ran (e.g. the worker was down)."""
    from .models import LinkSubmission

    cutoff = timezone.now() - timedelta(minutes=5)
    for pk in LinkSubmission.objects.filter(processed_at__isnull=True, created_at__lte=cutoff).values_list("pk", flat=True)[:50]:
        process_submission_task.delay(str(pk))
