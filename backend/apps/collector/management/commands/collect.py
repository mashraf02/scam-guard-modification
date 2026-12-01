"""Run the collector without Celery/Redis (handy on a laptop or Windows).

  python manage.py collect            # one pass over every due connector
  python manage.py collect --forever  # keep running: checks every minute, each connector on its own interval
In production use Celery worker + beat instead (docker compose does this).
"""
import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.collector import pipeline


class Command(BaseCommand):
    help = "Collect from all due connectors now (or keep collecting with --forever)"

    def add_arguments(self, p):
        p.add_argument("--forever", action="store_true")

    def handle(self, *args, forever=False, **opts):
        from django.core.cache import cache

        while True:
            cache.set("sg:beat", timezone.now().timestamp(), 600)
            ids = list(pipeline.due_connectors())
            for cid in ids:
                t = pipeline.run_connector(cid, "command")
                if t:
                    self.stdout.write(f"{timezone.localtime():%H:%M} {t.connector.name[:48]:48} {t.status:22} "
                                      f"+{t.created} saved, {t.published} published")
            if not forever:
                self.stdout.write(self.style.SUCCESS(f"Done: {len(ids)} connectors run."))
                return
            try:
                from apps.scams.tasks import retry_unprocessed_submissions

                retry_unprocessed_submissions()
            except Exception:
                pass
            time.sleep(60)
