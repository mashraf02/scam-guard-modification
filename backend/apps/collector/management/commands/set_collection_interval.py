"""Make every collecting connector run at least every N minutes (default: COLLECTION_INTERVAL_MINUTES, i.e. hourly)."""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.collector.connectors import REGISTRY
from apps.sources.models import SourceConnector


class Command(BaseCommand):
    help = "Set the run interval of all collecting connectors (default from COLLECTION_INTERVAL_MINUTES)"

    def add_arguments(self, p):
        p.add_argument("--minutes", type=int, default=None)
        p.add_argument("--run-now", action="store_true", help="Also make every connector due immediately")

    def handle(self, *args, minutes=None, run_now=False, **opts):
        minutes = max(5, minutes or settings.COLLECTION_INTERVAL_MINUTES)
        types = [k for k, c in REGISTRY.items() if c.produces != "lookup"]
        qs = SourceConnector.objects.filter(connector_type__in=types, interval_minutes__gt=minutes)
        n = qs.update(interval_minutes=minutes)
        if run_now:
            SourceConnector.objects.filter(enabled=True).update(next_run_at=timezone.now())
        self.stdout.write(self.style.SUCCESS(f"{n} connectors now run every {minutes} minutes"
                                             f"{' and are due now' if run_now else ''}."))
