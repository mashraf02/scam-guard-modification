"""Connector registry: connector_type -> class."""
from . import apis, email, feeds
from .base import BaseConnector, ConnectorError, NotConfigured, RateLimited, RawItem, RawURL, Unavailable

REGISTRY: dict[str, type[BaseConnector]] = {c.key: c for c in [
    feeds.RSSConnector, feeds.GoogleNewsConnector, feeds.GDELTConnector, feeds.YouTubeChannelRSSConnector,
    feeds.RedditSearchConnector, feeds.HTMLListingConnector, feeds.NewsSiteConnector,
    apis.YouTubeAPIConnector, apis.FacebookPagesConnector, apis.InstagramBusinessDiscoveryConnector,
    apis.XRecentSearchConnector, apis.ThreadsKeywordConnector, apis.TikTokResearchConnector, apis.TelegramBotConnector,
    apis.RedditAPIConnector, apis.FacebookGroupsConnector, apis.LinkedInConnector, apis.QuoraConnector,
    apis.WhatsAppGroupsConnector, apis.OpenPhishConnector, apis.URLhausConnector, apis.PhishTankConnector,
    apis.SafeBrowsingLookup, apis.VirusTotalLookup, apis.URLListFeedConnector, apis.PhishingDatabaseConnector,
    apis.PhishStatsConnector, apis.ThreatFoxConnector, apis.MastodonHashtagConnector, apis.BlueskySearchConnector,
    email.EmailNewsletterConnector,
]}


def get_connector_class(key: str) -> type[BaseConnector]:
    try:
        return REGISTRY[key]
    except KeyError:
        raise ConnectorError(f"Unknown connector type '{key}'")


def describe():
    return [{"key": k, "label": c.label, "produces": c.produces, "source_type": c.source_type,
             "required_credentials": c.required_credentials, "available": c.available,
             "access_notes": c.access_notes, "config_help": c.config_help} for k, c in REGISTRY.items()]
