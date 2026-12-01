"""Connector contract. Every source gets its own class; the runner only knows this interface."""
from dataclasses import dataclass, field
from datetime import datetime

import requests

from apps.sources.credentials import get_credential

USER_AGENT = "ScamGuardBot/1.0 (+public-interest scam awareness; respects robots.txt and rate limits)"


class ConnectorError(Exception):
    pass


class NotConfigured(ConnectorError):
    """Credentials, permissions or configuration are missing. Not counted as a failure."""


class Unavailable(ConnectorError):
    """The platform offers no supported access method for this use."""


class RateLimited(ConnectorError):
    def __init__(self, msg, retry_after=900):
        super().__init__(msg)
        self.retry_after = retry_after


@dataclass
class RawItem:
    title: str
    url: str
    description: str = ""
    published_at: datetime | None = None
    author: str = ""
    thumbnail: str = ""
    video_id: str = ""
    embeddable: bool = True
    extra: dict = field(default_factory=dict)


@dataclass
class RawURL:
    url: str
    threat_type: str = "phishing"
    target_brand: str = ""
    is_online: bool | None = None
    extra: dict = field(default_factory=dict)


class BaseConnector:
    key = ""
    label = ""
    produces = "posts"  # "posts" or "urls"
    source_type = "news"
    required_credentials: list[str] = []
    available = True
    access_notes = ""
    config_help = ""
    daily_limit: int | None = None
    quota_unit = "requests"
    min_interval = 1.0  # seconds between requests to the same host (shared across workers)

    def __init__(self, connector):
        self.connector = connector
        self.config = connector.config or {}
        self.requests = 0
        self.failed = 0
        self.quota_used = 0

    # ---- helpers
    def credential(self, name: str) -> str:
        value = get_credential(name)
        if not value:
            raise NotConfigured(f"{name} is not set. {self.access_notes}".strip())
        return value

    def check_quota(self, needed: int):
        """Stop before a daily quota would be exceeded; resume after midnight."""
        if self.daily_limit and self.connector.quota_left(int(self.daily_limit * 0.95)) < needed:
            from django.utils import timezone

            now = timezone.localtime()
            midnight = (now + timezone.timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
            raise RateLimited(f"Daily quota almost used ({self.connector.quota.get('used')}/{self.daily_limit} "
                              f"{self.quota_unit}); paused until tomorrow.", int((midnight - now).total_seconds()))

    def check_ready(self):
        if not self.available:
            raise Unavailable(self.access_notes or "No supported access method.")
        for name in self.required_credentials:
            self.credential(name)

    def get(self, url, *, params=None, headers=None, timeout=25, cost=1):
        from urllib.parse import urlparse

        from apps.collector.webpolicy import Blocked, _wait_turn

        h = {"User-Agent": USER_AGENT, **(headers or {})}
        try:
            _wait_turn((urlparse(url).hostname or "").lower(), self.min_interval)
        except Blocked as exc:
            raise RateLimited(str(exc), 120)
        self.requests += 1
        self.quota_used += cost
        try:
            r = requests.get(url, params=params, headers=h, timeout=timeout)
        except requests.RequestException as exc:
            self.failed += 1
            raise ConnectorError(f"Network error: {exc}") from exc
        if r.status_code == 429:
            self.failed += 1
            raise RateLimited("Rate limited by the source", int(r.headers.get("Retry-After", "900") or 900))
        if r.status_code in (401, 403):
            self.failed += 1
            raise NotConfigured(f"Access denied by the source (HTTP {r.status_code}). Check credentials and permissions.")
        if r.status_code >= 400:
            self.failed += 1
            raise ConnectorError(f"HTTP {r.status_code} from {url.split('?')[0]}")
        return r

    def polite(self, url, **kw):
        """Fetch a publisher's own page/feed: robots.txt, crawl-delay, platform blocklist (see webpolicy)."""
        from apps.collector.webpolicy import Blocked, polite_get

        self.requests += 1
        try:
            r = polite_get(url, **kw)
        except Blocked as exc:
            raise ConnectorError(str(exc)) from exc
        except requests.RequestException as exc:
            self.failed += 1
            raise ConnectorError(f"Network error: {exc}") from exc
        if r.status_code == 429:
            self.failed += 1
            raise RateLimited("Rate limited by the site", int(r.headers.get("Retry-After", "900") or 900))
        if r.status_code >= 400:
            self.failed += 1
            raise ConnectorError(f"HTTP {r.status_code} from {url.split('?')[0]}")
        return r

    # ---- to implement
    def fetch(self):
        raise NotImplementedError
