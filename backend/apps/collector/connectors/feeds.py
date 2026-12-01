"""Keyless connectors: RSS, Google News, GDELT, YouTube channel feeds, Reddit search feeds."""
import re
from datetime import datetime
from datetime import timezone as dt_tz
from urllib.parse import quote, urlencode

import feedparser

from apps.classifier.extract import clean_title

from django.utils.dateparse import parse_datetime

from .base import BaseConnector, ConnectorError, NotConfigured, RawItem

SCAM_QUERY_BN = "(প্রতারণা OR প্রতারক OR প্রতারিত OR জালিয়াতি OR হ্যাক OR ফাঁদ OR মলম পার্টি OR ভুয়া)"
SCAM_QUERY_EN = "(scam OR fraud OR fraudsters OR phishing OR hacked OR cheated OR swindled)"


def _clean(html: str) -> str:
    from html import unescape

    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html or ""))).strip()


def _date(entry):
    tm = entry.get("published_parsed") or entry.get("updated_parsed")
    return datetime(*tm[:6], tzinfo=dt_tz.utc) if tm else None


def _thumb(entry):
    for k in ("media_thumbnail", "media_content"):
        if entry.get(k):
            return entry[k][0].get("url", "")
    return ""


class RSSConnector(BaseConnector):
    key, label = "rss", "RSS / Atom feed"
    config_help = '{"url": "https://example.com/feed.xml"}'

    def feed_url(self):
        url = self.config.get("url")
        if not url:
            raise ConnectorError("Feed URL is missing in the connector config.")
        return url

    def parse(self, content):
        feed = feedparser.parse(content)
        if feed.bozo and not feed.entries:
            raise ConnectorError(f"Feed could not be parsed: {feed.bozo_exception}")
        return feed

    def fetch(self):
        feed = self.parse(self.get(self.feed_url()).content)
        for e in feed.entries:
            yield RawItem(title=_clean(e.get("title")), url=e.get("link", ""), description=_clean(e.get("summary"))[:2000],
                          published_at=_date(e), author=e.get("author", "") or feed.feed.get("title", ""), thumbnail=_thumb(e))


class GoogleNewsConnector(RSSConnector):
    """Google News RSS search. Used to follow Bangladeshi newspapers and TV sites by domain, without any key."""

    key, label = "google_news", "Google News search (RSS)"
    config_help = '{"site": "prothomalo.com", "lang": "bn", "query": "optional extra terms", "when": "7d"}'

    def feed_url(self):
        lang = self.config.get("lang", "bn")
        q = self.config.get("query") or (SCAM_QUERY_BN if lang == "bn" else SCAM_QUERY_EN)
        if self.config.get("site"):
            q += f" site:{self.config['site']}"
        q += f" when:{self.config.get('when', '7d')}"
        return f"https://news.google.com/rss/search?q={quote(q)}&hl={lang}&gl=BD&ceid=BD:{lang}"

    def fetch(self):
        for item in super().fetch():
            # Google appends " - Publisher" to titles; keep the publisher as author.
            m = re.match(r"^(.*)\s+-\s+([^-]{2,80})$", item.title)
            if m:
                item.title, item.author = m.group(1).strip(), m.group(2).strip()
            item.description = "" if item.description.startswith(item.title[:30]) else item.description
            yield item


class GDELTConnector(BaseConnector):
    """GDELT DOC 2.0 API: global news monitoring, free and keyless. Max one request every 5 seconds."""

    key, label = "gdelt", "GDELT DOC 2.0 API"
    min_interval = 5.5
    config_help = '{"query": "(scam OR fraud) sourcecountry:bangladesh", "timespan": "1d", "max": 75}'

    def fetch(self):
        params = {"query": self.config.get("query", f"{SCAM_QUERY_EN} sourcecountry:bangladesh"), "mode": "artlist",
                  "format": "json", "maxrecords": min(int(self.config.get("max", 75)), 250),
                  "timespan": self.config.get("timespan", "1d"), "sort": "datedesc"}
        r = self.get(f"https://api.gdeltproject.org/api/v2/doc/doc?{urlencode(params)}")
        try:
            data = r.json()
        except ValueError:
            raise ConnectorError(f"GDELT returned non-JSON: {r.text[:120]}")
        for a in data.get("articles", []):
            seen = a.get("seendate", "")
            when = datetime.strptime(seen, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt_tz.utc) if seen else None
            yield RawItem(title=a.get("title", ""), url=a.get("url", ""), published_at=when, author=a.get("domain", ""),
                          thumbnail=a.get("socialimage", ""), extra={"language": a.get("language"), "country": a.get("sourcecountry")})


class YouTubeChannelRSSConnector(RSSConnector):
    """Public YouTube channel / playlist Atom feeds (latest ~15 uploads each). No API key required."""

    key, label = "youtube_rss", "YouTube channel feeds (no key)"
    source_type = "video"
    config_help = '{"channel_ids": ["UC..."], "playlist_ids": ["PL..."]}'

    def fetch(self):
        urls = [f"https://www.youtube.com/feeds/videos.xml?channel_id={c}" for c in self.config.get("channel_ids", [])]
        urls += [f"https://www.youtube.com/feeds/videos.xml?playlist_id={p}" for p in self.config.get("playlist_ids", [])]
        if not urls:
            raise ConnectorError("Add at least one channel ID (UC…) in this connector's config.")
        for url in urls:
            feed = self.parse(self.get(url).content)
            for e in feed.entries:
                vid = e.get("yt_videoid") or (e.get("id", "").split(":")[-1])
                desc = e.get("media_description") or e.get("summary", "")
                yield RawItem(title=_clean(e.get("title")), url=f"https://www.youtube.com/watch?v={vid}", video_id=vid,
                              description=_clean(desc)[:3000], published_at=_date(e), author=e.get("author", ""),
                              thumbnail=_thumb(e) or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg")


class RedditSearchConnector(RSSConnector):
    """Reddit's public search RSS for a subreddit (keyless). Use the Reddit API connector for higher volume."""

    key, label = "reddit_rss", "Reddit search (RSS)"
    source_type = "community"
    config_help = '{"subreddit": "bangladesh", "query": "scam OR fraud OR প্রতারণা"}'

    def feed_url(self):
        sub = self.config.get("subreddit", "bangladesh")
        q = self.config.get("query", "scam OR fraud OR প্রতারণা OR bkash")
        return f"https://www.reddit.com/r/{sub}/search.rss?q={quote(q)}&restrict_sr=1&sort=new"


def resolve_youtube_channel(value: str) -> str:
    """Accept a channel ID, a /channel/UC… URL or an @handle URL and return the UC… ID."""
    import requests

    from .base import USER_AGENT

    value = value.strip()
    m = re.search(r"(UC[\w-]{22})", value)
    if m:
        return m.group(1)
    handle = value if value.startswith("http") else f"https://www.youtube.com/{value if value.startswith('@') else '@' + value}"
    html = requests.get(handle, headers={"User-Agent": USER_AGENT, "Accept-Language": "en"}, timeout=15).text
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', html) or \
        re.search(r'"(?:externalId|channelId)":"(UC[\w-]{22})"', html)
    if not m:
        raise ConnectorError("Couldn't find the channel ID. Open the channel → About → Share → Copy channel ID.")
    return m.group(1)


class HTMLListingConnector(BaseConnector):
    """For official sites without RSS (e.g. BGD e-GOV CIRT alerts): reads the public listing page and the link
    titles on it. robots.txt, crawl-delay and the platform blocklist are enforced by webpolicy."""

    key, label = "html_listing", "Public listing page (no RSS)"
    config_help = '{"url": "https://cirt.gov.bd/alerts", "link_prefix": "/alerts/"}'

    def fetch(self):
        from urllib.parse import urljoin, urlparse

        url, prefix = self.config.get("url"), self.config.get("link_prefix", "/")
        if not url:
            raise ConnectorError("Listing URL is missing in the connector config.")
        html = self.polite(url).text
        seen = set()
        for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
            href, text = urljoin(url, m.group(1)), _clean(m.group(2))
            path = urlparse(href).path
            if not path.startswith(prefix) or path.rstrip("/") == prefix.rstrip("/") or href in seen or len(text) < 15:
                continue
            seen.add(href)
            yield RawItem(title=text[:300], url=href, author=self.connector.platform.name)


FEED_LINK = re.compile(r'<link[^>]+type=["\']application/(?:rss|atom)\+xml["\'][^>]*>', re.I)
HREF = re.compile(r'href=["\']([^"\']+)["\']', re.I)
COMMON_FEEDS = ["/feed", "/rss", "/rss.xml", "/feed/rss", "/rss/rss.xml", "/feeds/latest.xml"]
COMMON_SITEMAPS = ["/sitemap_news.xml", "/news-sitemap.xml", "/sitemap-news.xml"]


def _pdt(v: str):
    try:
        return parse_datetime((v or "").strip()[:32])
    except (ValueError, TypeError):
        return None


def _xml_items(xml: str):
    """Google News sitemap / plain sitemap → (loc, title, date). Sitemap index → ('index', child, '')."""
    for m in re.finditer(r"<sitemap>\s*<loc>\s*(.*?)\s*</loc>", xml, re.S | re.I):
        yield "index", _clean(m.group(1)), ""
    for m in re.finditer(r"<url>(.*?)</url>", xml, re.S | re.I):
        block = m.group(1)
        loc = re.search(r"<loc>\s*(.*?)\s*</loc>", block, re.S)
        title = re.search(r"<news:title>\s*(.*?)\s*</news:title>", block, re.S)
        date = re.search(r"<news:publication_date>\s*(.*?)\s*</news:publication_date>", block, re.S) or \
            re.search(r"<lastmod>\s*(.*?)\s*</lastmod>", block, re.S)
        if loc:
            t = title.group(1) if title else ""
            t = re.sub(r"^<!\[CDATA\[(.*)\]\]>$", r"\1", t, flags=re.S)
            yield _clean(loc.group(1)), _clean(t), date.group(1).strip() if date else ""


class NewsSiteConnector(BaseConnector):
    """Direct collection from a publisher's own website, the permitted way:
    1. its RSS/Atom feed (autodiscovered from <link rel="alternate"> or common paths), else
    2. its Google News sitemap (from robots.txt Sitemap: lines or common paths).
    Scam candidates are enriched with the page's own meta description (og:description), never the article body.
    robots.txt, crawl-delay and per-host spacing are enforced for every request."""

    key, label = "news_site", "Publisher website (RSS autodiscovery / news sitemap)"
    config_help = '{"homepage": "https://www.example.com", "feed_url": "", "sitemap_url": "", "enrich": true, "max_enrich": 10}'

    def _discover(self):
        from urllib.parse import urljoin

        from apps.collector.webpolicy import sitemaps_from_robots

        home = self.config.get("homepage")
        if not home:
            raise ConnectorError("Set 'homepage' in the connector config.")
        try:
            html = self.polite(home).text
            for tag in FEED_LINK.findall(html):
                if m := HREF.search(tag):
                    return "feed", urljoin(home, m.group(1))
        except ConnectorError as exc:
            if "robots.txt" in str(exc):
                raise NotConfigured(f"{exc}. Use the Google News connector for this site.")
        for path in COMMON_FEEDS:
            try:
                r = self.polite(urljoin(home, path), accept="application/rss+xml,application/atom+xml,application/xml,text/xml")
                if re.search(rb"<(rss|feed|rdf:RDF)[\s>]", r.content[:2000]):
                    return "feed", r.url
            except ConnectorError:
                continue
        maps = sitemaps_from_robots(home)
        for sm in sorted(maps, key=lambda u: "news" not in u.lower()):
            if "news" in sm.lower():
                return "sitemap", sm
        for path in COMMON_SITEMAPS:
            try:
                r = self.polite(urljoin(home, path), accept="application/xml,text/xml")
                if b"<urlset" in r.content[:3000] or b"<sitemapindex" in r.content[:3000]:
                    return "sitemap", r.url
            except ConnectorError:
                continue
        raise NotConfigured("No public RSS feed or news sitemap found (robots.txt respected). "
                            "The Google News connector still covers this site; or paste a feed_url.")

    def _source(self):
        if self.config.get("feed_url"):
            return "feed", self.config["feed_url"]
        if self.config.get("sitemap_url"):
            return "sitemap", self.config["sitemap_url"]
        if self.config.get("_discovered"):
            return self.config["_discovered"]
        found = self._discover()
        self.config["_discovered"] = list(found)
        self.connector.config = self.config
        return found

    def _raw(self):
        kind, url = self._source()
        if kind == "feed":
            feed = feedparser.parse(self.polite(url, accept="application/rss+xml,application/atom+xml,application/xml").content)
            if feed.bozo and not feed.entries:
                self.config.pop("_discovered", None)   # rediscover next time
                raise ConnectorError(f"Feed could not be parsed: {feed.bozo_exception}")
            for e in feed.entries:
                yield RawItem(title=_clean(e.get("title")), url=e.get("link", ""), description=_clean(e.get("summary"))[:600],
                              published_at=_date(e), author=self.connector.platform.name, thumbnail=_thumb(e))
            return
        xml = self.polite(url, accept="application/xml,text/xml").text
        children = []
        for loc, title, date in _xml_items(xml):
            if loc == "index":
                children.append(title)
                continue
            yield RawItem(title=title, url=loc, published_at=_pdt(date),
                          author=self.connector.platform.name)
        for child in sorted(children, key=lambda u: "news" not in u.lower())[:2]:
            for loc, title, date in _xml_items(self.polite(child, accept="application/xml,text/xml").text):
                if loc != "index":
                    yield RawItem(title=title, url=loc, published_at=_pdt(date),
                                  author=self.connector.platform.name)

    def fetch(self):
        from apps.classifier import engine
        from apps.collector.webpolicy import Blocked, excerpt, page_metadata, polite_get

        budget = int(self.config.get("max_enrich", 10)) if self.config.get("enrich", True) else 0
        for item in self._raw():
            if not item.url:
                continue
            needs_meta = not item.title or not item.description
            if needs_meta and budget > 0 and (not item.title or engine.classify(item.title).relevance >= 0.3):
                budget -= 1
                try:
                    self.requests += 1
                    meta = page_metadata(polite_get(item.url).text, item.url)
                    item.title = item.title or meta["title"]
                    item.description = item.description or meta["description"]
                    item.thumbnail = item.thumbnail or meta["image"]
                    if not item.published_at and meta["published"]:
                        item.published_at = _pdt(meta["published"])
                except (Blocked, Exception):
                    pass
            item.description = excerpt(item.description, 600)
            if item.title:
                yield item
