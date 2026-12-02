"""Hourly scheduling, key-based activation, quota protection and the new homepage sections."""
from unittest import mock

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.collector import pipeline
from apps.collector.connectors import REGISTRY
from apps.site_config.models import SiteSettings
from apps.sources.models import SourceConnector

from .base import APITest

KEYS = {"YOUTUBE_API_KEY": "yt", "URLHAUS_AUTH_KEY": "ab"}


@override_settings(AI_PROVIDER="none", COLLECTION_INTERVAL_MINUTES=60)
class V6Tests(APITest):
    def test_every_collector_runs_at_least_hourly(self):
        call_command("seed_sources", verbosity=0)
        for c in SourceConnector.objects.all():
            if REGISTRY[c.connector_type].produces != "lookup":
                self.assertLessEqual(c.interval_minutes, 60, c.name)
        SourceConnector.objects.update(interval_minutes=240)
        call_command("set_collection_interval", "--run-now", verbosity=0)
        self.assertFalse(SourceConnector.objects.filter(interval_minutes__gt=60, connector_type="google_news").exists())
        self.assertFalse(SourceConnector.objects.filter(enabled=True, next_run_at__gt=timezone.now()).exists())

    def test_keys_in_env_activate_connectors(self):
        SourceConnector.objects.all().delete()
        with mock.patch.dict("os.environ", KEYS):
            call_command("seed_sources", verbosity=0)
        self.assertEqual(SourceConnector.objects.get(name="YouTube · keyword search (API)").status, "active")
        self.assertEqual(SourceConnector.objects.get(name="URLhaus (abuse.ch)").status, "active")
        self.assertEqual(SourceConnector.objects.get(name="X · recent search").status, "pending_configuration")

    def test_pending_connector_rechecks_within_the_hour(self):
        call_command("seed_sources", verbosity=0)
        c = SourceConnector.objects.get(name="X · recent search")
        pipeline.run_connector(c.pk, "test")
        c.refresh_from_db()
        self.assertLessEqual((c.next_run_at - timezone.now()).total_seconds(), 3700)

    def test_youtube_quota_guard_pauses_until_tomorrow(self):
        call_command("seed_sources", verbosity=0)
        c = SourceConnector.objects.get(name="YouTube · keyword search (API)")
        c.status, c.quota = "active", {"date": timezone.localdate().isoformat(), "used": 9400, "unit": "units", "limit": 10000}
        c.save()
        with mock.patch.dict("os.environ", KEYS), mock.patch("requests.get") as get:
            task = pipeline.run_connector(c.pk, "test")
        get.assert_not_called()
        self.assertEqual(task.status, "rate_limited")
        c.refresh_from_db()
        self.assertGreater(c.next_run_at, timezone.now() + timezone.timedelta(minutes=1))

    def test_new_homepage_sections_slot_into_published_layout(self):
        s = SiteSettings.load()
        s.homepage_published = [{"key": "hero", "title": "Hero", "is_enabled": True},
                                {"key": "quick_stats", "title": "Stats", "is_enabled": True}]
        s.save()
        keys = [x["key"] for x in self.c.get("/api/v1/site-config/").json()["homepage"]]
        self.assertEqual(keys[:6], ["hero", "sources_marquee", "story", "how_it_works", "source_network", "quick_stats"])
        self.assertEqual(keys[-1], "final_cta")
