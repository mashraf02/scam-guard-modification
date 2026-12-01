"""Copy v3 NewsSource / YouTubeChannel rows into the new connector system. Old tables are left untouched."""
from django.core.management.base import BaseCommand

from apps.news.models import NewsSource
from apps.sources.models import SourceConnector, SourcePlatform
from apps.video.models import YouTubeChannel

TRUST = {"high": "established", "medium": "community", "low": "unverified"}


class Command(BaseCommand):
    help = "Create connectors for legacy news feeds and YouTube channels"

    def handle(self, *args, **opts):
        made = 0
        for s in NewsSource.objects.exclude(rss_url=""):
            p, _ = SourcePlatform.objects.get_or_create(key=f"legacy-{s.pk}", defaults={"name": s.name, "kind": "news",
                                                                                        "website": s.website})
            _, created = SourceConnector.objects.get_or_create(platform=p, name=f"{s.name} · RSS", defaults=dict(
                connector_type="rss", config={"url": s.rss_url, "bangladesh_source": True}, enabled=s.is_active,
                trust_tier=TRUST.get(s.trust_level, "community"), interval_minutes=max(5, s.scan_minutes)))
            made += created
        yt = SourcePlatform.objects.filter(key="youtube").first()
        if yt:
            for ch in YouTubeChannel.objects.all():
                _, created = SourceConnector.objects.get_or_create(platform=yt, name=f"YouTube · {ch.title or ch.channel_id}",
                    defaults=dict(connector_type="youtube_rss", config={"channel_ids": [ch.channel_id]}, enabled=ch.is_active,
                                  trust_tier="established" if ch.auto_publish else "community",
                                  interval_minutes=max(15, ch.scan_minutes)))
                made += created
        if opts["verbosity"]:
            self.stdout.write(self.style.SUCCESS(f"{made} connectors created from legacy sources"))
