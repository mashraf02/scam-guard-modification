"""Connectors that need credentials or platform approval. Each one is real code against the official API and
reports 'pending configuration' until its credentials exist. Nothing here fakes data."""
import base64
import re
from datetime import datetime
from datetime import timezone as dt_tz

from django.utils.dateparse import parse_datetime

from .base import BaseConnector, ConnectorError, NotConfigured, RawItem, RawURL
from .feeds import SCAM_QUERY_EN

# Brands matched as whole URL tokens (short ones) or inside a token (long, distinctive ones).
BD_EXACT = {"bkash", "nagad", "dbbl", "ebl", "robi", "nbr", "upay", "nid", "ekpay", "bdjobs", "bd", "rocketbd", "sonali", "daraz"}
BD_INSIDE = ["bkash", "nagad", "dutchbangla", "sonalibank", "janatabank", "agranibank", "bracbank", "islamibank",
             "citybankplc", "grameenphone", "banglalink", "teletalk", "bangladesh", "surecash", "mcash", "bdtax", "pathao"]


def bd_related(url: str) -> tuple[bool, str]:
    """Is this malicious URL aimed at Bangladesh? (.bd domain, or a Bangladeshi brand in the URL)."""
    u = url.lower()
    host = u.split("/")[2] if "://" in u else u.split("/")[0]
    host = host.split(":")[0]
    if host.endswith(".bd"):
        return True, ""
    tokens = [t for t in re.split(r"[^a-z0-9]+", u) if t]
    for t in tokens:
        if t in BD_EXACT and t != "bd":
            return True, t
    for t in tokens:
        for b in BD_INSIDE:
            if b in t:
                return True, b
    return False, ""


# ---------------- Video
class YouTubeAPIConnector(BaseConnector):
    key, label = "youtube_api", "YouTube Data API v3 search"
    source_type = "video"
    required_credentials = ["YOUTUBE_API_KEY"]
    access_notes = "Free key from Google Cloud Console → APIs & Services → YouTube Data API v3 (10,000 units/day)."
    config_help = '{"channel_ids": ["UC..."], "queries": ["প্রতারণা|জালিয়াতি|scam|fraud"], "region": "BD", "max": 25}'
    daily_limit, quota_unit = 10000, "units"

    def fetch(self):
        key = self.credential("YOUTUBE_API_KEY")
        queries = self.config.get("queries", ["প্রতারণা|জালিয়াতি|ভুয়া|হ্যাক|scam|fraud"])
        channel_ids = [c for c in self.config.get("channel_ids", []) if c]
        allowed = set(channel_ids)
        targets = channel_ids or [None]
        self.check_quota(101 * len(queries) * len(targets))  # search = 100 units, video details = 1
        for cid in targets:
            for q in queries:
                params = {
                    "key": key, "part": "snippet", "q": q, "type": "video", "order": "date",
                    "regionCode": self.config.get("region", "BD"),
                    "maxResults": min(int(self.config.get("max", 25)), 50),
                }
                if cid:
                    params["channelId"] = cid
                data = self.get("https://www.googleapis.com/youtube/v3/search", cost=100, params=params).json()
                ids = [i["id"]["videoId"] for i in data.get("items", []) if i.get("id", {}).get("videoId")]
                if not ids:
                    continue
                details = self.get("https://www.googleapis.com/youtube/v3/videos", params={
                    "key": key, "part": "snippet,status", "id": ",".join(ids)}).json()
                for d in details.get("items", []):
                    sn, st = d["snippet"], d.get("status", {})
                    if allowed and sn.get("channelId") not in allowed:
                        continue
                    th = sn.get("thumbnails", {})
                    yield RawItem(title=sn.get("title", ""), url=f"https://www.youtube.com/watch?v={d['id']}", video_id=d["id"],
                                  description=sn.get("description", "")[:3000], author=sn.get("channelTitle", ""),
                                  published_at=parse_datetime(sn["publishedAt"]) if sn.get("publishedAt") else None,
                                  thumbnail=(th.get("high") or th.get("medium") or th.get("default") or {}).get("url", ""),
                                  embeddable=st.get("embeddable", True))


# ---------------- Social media (official APIs only)
class FacebookPagesConnector(BaseConnector):
    key, label = "meta_pages", "Facebook Pages (Meta Graph API)"
    source_type = "social"
    required_credentials = ["META_ACCESS_TOKEN"]
    access_notes = ("Needs a Meta app with Page Public Content Access (app review) or a Page token for Pages you manage. "
                    "Set META_ACCESS_TOKEN and list page IDs in config.")
    config_help = '{"page_ids": ["123456789"], "api_version": "v21.0"}'

    def fetch(self):
        token = self.credential("META_ACCESS_TOKEN")
        ver = self.config.get("api_version", "v21.0")
        if not self.config.get("page_ids"):
            raise ConnectorError("Add page_ids to the connector config.")
        for pid in self.config["page_ids"]:
            data = self.get(f"https://graph.facebook.com/{ver}/{pid}/posts", params={
                "access_token": token, "fields": "message,permalink_url,created_time,full_picture,from", "limit": 25}).json()
            for p in data.get("data", []):
                msg = p.get("message", "")
                if not msg or not p.get("permalink_url"):
                    continue
                yield RawItem(title=msg.split("\n")[0][:200], url=p["permalink_url"], description=msg[:3000],
                              published_at=parse_datetime(p.get("created_time", "")) if p.get("created_time") else None,
                              author=(p.get("from") or {}).get("name", ""), thumbnail=p.get("full_picture", ""))


class InstagramBusinessDiscoveryConnector(BaseConnector):
    key, label = "instagram_business", "Instagram (Business Discovery API)"
    source_type = "social"
    required_credentials = ["META_ACCESS_TOKEN"]
    access_notes = "Needs an Instagram professional account linked to a Facebook Page and its IG user ID in config."
    config_help = '{"ig_user_id": "1784…", "usernames": ["publicbusinessaccount"]}'

    def fetch(self):
        token = self.credential("META_ACCESS_TOKEN")
        ig = self.config.get("ig_user_id")
        if not ig:
            raise ConnectorError("Set ig_user_id in config.")
        for name in self.config.get("usernames", []):
            data = self.get(f"https://graph.facebook.com/v21.0/{ig}", params={
                "access_token": token,
                "fields": f"business_discovery.username({name}){{media.limit(20){{caption,permalink,timestamp,media_url}}}}"}).json()
            for m in (data.get("business_discovery", {}).get("media", {}) or {}).get("data", []):
                cap = m.get("caption", "")
                if cap and m.get("permalink"):
                    yield RawItem(title=cap.split("\n")[0][:200], url=m["permalink"], description=cap[:3000], author=name,
                                  published_at=parse_datetime(m.get("timestamp", "")) if m.get("timestamp") else None)


class XRecentSearchConnector(BaseConnector):
    key, label = "x_api", "X (Twitter) API v2 recent search"
    source_type = "social"
    required_credentials = ["X_BEARER_TOKEN"]
    access_notes = "Recent search needs a paid X API tier (Basic or higher). Set X_BEARER_TOKEN."
    config_help = '{"query": "(scam OR fraud OR প্রতারণা) (bkash OR bangladesh) -is:retweet", "max": 50}'
    daily_limit = 300

    def fetch(self):
        token = self.credential("X_BEARER_TOKEN")
        data = self.get("https://api.x.com/2/tweets/search/recent", headers={"Authorization": f"Bearer {token}"}, params={
            "query": self.config.get("query", "(scam OR fraud OR প্রতারণা) (bkash OR bangladesh) -is:retweet"),
            "max_results": min(int(self.config.get("max", 50)), 100), "tweet.fields": "created_at,lang,author_id"}).json()
        for t in data.get("data", []):
            yield RawItem(title=t["text"][:200], url=f"https://x.com/i/web/status/{t['id']}", description=t["text"],
                          published_at=parse_datetime(t.get("created_at", "")) if t.get("created_at") else None)


class ThreadsKeywordConnector(BaseConnector):
    key, label = "threads_api", "Threads API keyword search"
    source_type = "social"
    required_credentials = ["THREADS_ACCESS_TOKEN"]
    access_notes = "Needs a Threads app with the threads_keyword_search permission (app review)."
    config_help = '{"queries": ["bkash scam"]}'

    def fetch(self):
        token = self.credential("THREADS_ACCESS_TOKEN")
        for q in self.config.get("queries", ["bkash scam"]):
            data = self.get("https://graph.threads.net/v1.0/keyword_search", params={
                "q": q, "search_type": "RECENT", "fields": "id,text,permalink,timestamp,username", "access_token": token}).json()
            for t in data.get("data", []):
                if t.get("text") and t.get("permalink"):
                    yield RawItem(title=t["text"][:200], url=t["permalink"], description=t["text"], author=t.get("username", ""),
                                  published_at=parse_datetime(t.get("timestamp", "")) if t.get("timestamp") else None)


class TikTokResearchConnector(BaseConnector):
    key, label = "tiktok_research", "TikTok Research API"
    source_type = "social"
    required_credentials = ["TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"]
    access_notes = "Only for approved academic/non-profit researchers. Apply at developers.tiktok.com/products/research-api."
    config_help = '{"keywords": ["scam", "প্রতারণা"], "region": "BD", "days": 7}'

    def fetch(self):
        import requests
        from django.utils import timezone

        tok = requests.post("https://open.tiktokapis.com/v2/oauth/token/", timeout=20, data={
            "client_key": self.credential("TIKTOK_CLIENT_KEY"), "client_secret": self.credential("TIKTOK_CLIENT_SECRET"),
            "grant_type": "client_credentials"}).json().get("access_token")
        if not tok:
            raise ConnectorError("TikTok did not issue a token. Check research API approval.")
        end = timezone.now().date()
        start = end - timezone.timedelta(days=int(self.config.get("days", 7)))
        body = {"query": {"and": [
            {"operation": "IN", "field_name": "region_code", "field_values": [self.config.get("region", "BD")]},
            {"operation": "IN", "field_name": "keyword", "field_values": self.config.get("keywords", ["scam"])}]},
            "start_date": start.strftime("%Y%m%d"), "end_date": end.strftime("%Y%m%d"), "max_count": 50}
        self.requests += 1
        r = requests.post("https://open.tiktokapis.com/v2/research/video/query/?fields=id,video_description,create_time,username",
                          json=body, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        if r.status_code >= 400:
            raise ConnectorError(f"TikTok research API HTTP {r.status_code}")
        for v in r.json().get("data", {}).get("videos", []):
            yield RawItem(title=(v.get("video_description") or "")[:200], description=v.get("video_description", ""),
                          url=f"https://www.tiktok.com/@{v.get('username')}/video/{v['id']}", author=v.get("username", ""),
                          published_at=datetime.fromtimestamp(v["create_time"], tz=dt_tz.utc) if v.get("create_time") else None)


class TelegramBotConnector(BaseConnector):
    """Reads posts from Telegram channels where your bot has been added as an administrator."""

    key, label = "telegram_bot", "Telegram Bot API (channels where the bot is admin)"
    source_type = "messaging"
    required_credentials = ["TELEGRAM_BOT_TOKEN"]
    access_notes = "Create a bot with @BotFather, add it as admin to channels you're authorised to monitor."
    config_help = '{"allowed_channels": ["@channelname"]}'

    def fetch(self):
        token = self.credential("TELEGRAM_BOT_TOKEN")
        offset = int(self.config.get("_offset", 0))
        data = self.get(f"https://api.telegram.org/bot{token}/getUpdates", params={"offset": offset, "allowed_updates": '["channel_post"]'}).json()
        allowed = {c.lower().lstrip("@") for c in self.config.get("allowed_channels", [])}
        for u in data.get("result", []):
            self.config["_offset"] = u["update_id"] + 1
            post = u.get("channel_post") or {}
            chat = post.get("chat", {})
            uname = (chat.get("username") or "").lower()
            text = post.get("text") or post.get("caption") or ""
            if not text or not uname or (allowed and uname not in allowed):
                continue
            yield RawItem(title=text.split("\n")[0][:200], description=text[:3000], url=f"https://t.me/{uname}/{post['message_id']}",
                          author=chat.get("title", uname), published_at=datetime.fromtimestamp(post["date"], tz=dt_tz.utc))
        self.connector.config = self.config


class RedditAPIConnector(BaseConnector):
    key, label = "reddit_api", "Reddit API (OAuth)"
    source_type = "community"
    required_credentials = ["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"]
    access_notes = "Create a 'script' app at reddit.com/prefs/apps. Free for non-commercial use within rate limits."
    config_help = '{"subreddits": ["bangladesh", "dhaka"], "query": "scam OR fraud"}'

    def fetch(self):
        import requests

        from .base import USER_AGENT

        auth = requests.auth.HTTPBasicAuth(self.credential("REDDIT_CLIENT_ID"), self.credential("REDDIT_CLIENT_SECRET"))
        tok = requests.post("https://www.reddit.com/api/v1/access_token", auth=auth, data={"grant_type": "client_credentials"},
                            headers={"User-Agent": USER_AGENT}, timeout=20).json().get("access_token")
        if not tok:
            raise ConnectorError("Reddit did not issue a token.")
        for sub in self.config.get("subreddits", ["bangladesh"]):
            data = self.get(f"https://oauth.reddit.com/r/{sub}/search", headers={"Authorization": f"bearer {tok}"}, params={
                "q": self.config.get("query", "scam OR fraud OR bkash"), "restrict_sr": 1, "sort": "new", "limit": 50}).json()
            for c in data.get("data", {}).get("children", []):
                p = c["data"]
                yield RawItem(title=p.get("title", ""), url=f"https://www.reddit.com{p['permalink']}", description=p.get("selftext", "")[:3000],
                              author=f"r/{sub}", published_at=datetime.fromtimestamp(p["created_utc"], tz=dt_tz.utc))


# ---------------- Platforms with no supported collection method
def unavailable(key_, label_, notes, source_type_="social"):
    return type(key_.title().replace("_", "") + "Connector", (BaseConnector,), {
        "key": key_, "label": label_, "available": False, "access_notes": notes, "source_type": source_type_})


FacebookGroupsConnector = unavailable("facebook_groups", "Facebook Groups",
                                      "Meta retired the Groups API in April 2024. There is no supported way to collect group posts; "
                                      "ask group admins to forward warnings to your WhatsApp tip line or report form.")
LinkedInConnector = unavailable("linkedin", "LinkedIn", "LinkedIn offers no public post-search API. Partner programmes only.")
QuoraConnector = unavailable("quora", "Quora", "Quora has no public API. Crawling is not permitted by its terms.", "community")
WhatsAppGroupsConnector = unavailable("whatsapp_groups", "WhatsApp groups",
                                      "WhatsApp groups are private. Use the WhatsApp Business tip line instead.", "messaging")


# ---------------- Cybersecurity feeds (produce suspicious URLs)
class OpenPhishConnector(BaseConnector):
    key, label = "openphish", "OpenPhish community feed"
    produces, source_type = "urls", "threat_intel"
    access_notes = "Free community feed, refreshed every 12 hours. Check openphish.com terms for commercial use."

    def fetch(self):
        for line in self.get(self.config.get("url", "https://openphish.com/feed.txt")).text.splitlines():
            line = line.strip()
            if line.startswith("http"):
                yield RawURL(url=line, threat_type="phishing", extra={"feed": "OpenPhish"})


class URLhausConnector(BaseConnector):
    key, label = "urlhaus", "URLhaus (abuse.ch)"
    produces, source_type = "urls", "threat_intel"
    required_credentials = ["URLHAUS_AUTH_KEY"]
    access_notes = "Free Auth-Key from auth.abuse.ch (required since June 2025)."

    def fetch(self):
        data = self.get("https://urlhaus-api.abuse.ch/v1/urls/recent/limit/1000/",
                        headers={"Auth-Key": self.credential("URLHAUS_AUTH_KEY")}).json()
        for u in data.get("urls", []):
            yield RawURL(url=u["url"], threat_type="malware", is_online=u.get("url_status") == "online",
                         extra={"feed": "URLhaus", "threat": u.get("threat"), "tags": u.get("tags")})


class PhishTankConnector(BaseConnector):
    key, label = "phishtank", "PhishTank"
    produces, source_type = "urls", "threat_intel"
    required_credentials = ["PHISHTANK_APP_KEY"]
    access_notes = "Needs a PhishTank application key (new registrations are sometimes paused)."

    def fetch(self):
        data = self.get(f"https://data.phishtank.com/data/{self.credential('PHISHTANK_APP_KEY')}/online-valid.json").json()
        for p in data:
            yield RawURL(url=p["url"], threat_type="phishing", target_brand=(p.get("target") or "")[:60],
                         extra={"feed": "PhishTank", "phish_id": p.get("phish_id")})


# Lookup-only services used by the URL checker (registered so they appear on the health dashboard)
class SafeBrowsingLookup(BaseConnector):
    key, label = "safe_browsing", "Google Safe Browsing (URL checks)"
    produces, source_type = "lookup", "threat_intel"
    required_credentials = ["GOOGLE_SAFE_BROWSING_KEY"]
    access_notes = "Free API key from Google Cloud (Safe Browsing API). Used by 'Check a URL', not for collection."

    def fetch(self):
        return []


class VirusTotalLookup(BaseConnector):
    key, label = "virustotal", "VirusTotal (URL checks)"
    produces, source_type = "lookup", "threat_intel"
    required_credentials = ["VIRUSTOTAL_API_KEY"]
    access_notes = "Free public API key (4 requests/min, 500/day, non-commercial). Used by 'Check a URL'."
    daily_limit = 500

    def fetch(self):
        return []

    @staticmethod
    def url_id(url: str) -> str:
        return base64.urlsafe_b64encode(url.encode()).decode().strip("=")


# ---------------- More public threat-intelligence feeds
class URLListFeedConnector(BaseConnector):
    """Any public plain-text or CSV list of malicious URLs/domains (one per line, or a column of a CSV)."""

    key, label = "url_list", "Public URL / domain list (txt or CSV)"
    produces, source_type = "urls", "threat_intel"
    config_help = '{"url": "https://…/list.txt", "column": "url", "threat_type": "phishing", "feed_name": "…", "bangladesh_only": true}'
    default_url = ""
    feed_name = ""

    def fetch(self):
        import csv
        import io

        url = self.config.get("url") or self.default_url
        if not url:
            raise ConnectorError("Set 'url' in the connector config.")
        text = self.get(url, timeout=60).text
        name = self.config.get("feed_name") or self.feed_name or self.connector.platform.name
        tt = self.config.get("threat_type", "phishing")
        col = self.config.get("column")
        rows = (r.get(col, "") for r in csv.DictReader(io.StringIO(text))) if col else text.splitlines()
        for line in rows:
            v = (line or "").strip()
            if not v or v.startswith(("#", ";")):
                continue
            if not v.startswith("http"):
                v = f"http://{v}/" if "." in v and " " not in v else ""
            if v:
                yield RawURL(url=v, threat_type=tt, extra={"feed": name})


class PhishingDatabaseConnector(URLListFeedConnector):
    key, label = "phishing_database", "Phishing.Database (GitHub, keyless)"
    default_url = "https://raw.githubusercontent.com/mitchellkrogza/Phishing.Database/master/phishing-links-ACTIVE-NOW.txt"
    feed_name = "Phishing.Database"
    access_notes = "Community-maintained list on GitHub, refreshed regularly. Free, no key."


class PhishStatsConnector(BaseConnector):
    key, label = "phishstats", "PhishStats (keyless, 50 requests/day)"
    produces, source_type = "urls", "threat_intel"
    access_notes = "Anonymous: 50 requests/day per IP. Optional free key (PHISHSTATS_API_KEY) raises it to 150/day."
    daily_limit = 50

    def fetch(self):
        from apps.sources.credentials import get_credential

        key = get_credential("PHISHSTATS_API_KEY")
        data = self.get("https://api.phishstats.info/api/phishing", headers={"X-API-Key": key} if key else None,
                        params={"_sort": "-id", "_size": int(self.config.get("size", 100))}).json()
        for p in data if isinstance(data, list) else data.get("data", []):
            if p.get("url"):
                yield RawURL(url=p["url"], threat_type="phishing", target_brand=(p.get("title") or "")[:60],
                             extra={"feed": "PhishStats", "score": p.get("score"), "country": p.get("countrycode")})


class ThreatFoxConnector(BaseConnector):
    key, label = "threatfox", "ThreatFox (abuse.ch)"
    produces, source_type = "urls", "threat_intel"
    required_credentials = ["URLHAUS_AUTH_KEY"]
    access_notes = "Same free abuse.ch Auth-Key as URLhaus (auth.abuse.ch)."

    def fetch(self):
        import requests

        from .base import USER_AGENT

        self.requests += 1
        r = requests.post("https://threatfox-api.abuse.ch/api/v1/", timeout=40, json={"query": "get_iocs", "days": int(self.config.get("days", 1))},
                          headers={"Auth-Key": self.credential("URLHAUS_AUTH_KEY"), "User-Agent": USER_AGENT})
        if r.status_code in (401, 403):
            raise NotConfigured("ThreatFox rejected the Auth-Key.")
        if r.status_code >= 400:
            self.failed += 1
            raise ConnectorError(f"ThreatFox HTTP {r.status_code}")
        for i in r.json().get("data") or []:
            ioc, t = i.get("ioc", ""), i.get("ioc_type", "")
            if t == "url":
                url = ioc
            elif t == "domain":
                url = f"http://{ioc}/"
            else:
                continue
            yield RawURL(url=url, threat_type="malware", extra={"feed": "ThreatFox", "malware": i.get("malware_printable"),
                                                               "tags": i.get("tags"), "indicator_type": t})


# ---------------- Open social networks with authorised public APIs
class MastodonHashtagConnector(BaseConnector):
    """Public hashtag timelines on Mastodon instances (public API, no login for public posts)."""

    key, label = "mastodon_tag", "Mastodon public hashtag timeline"
    source_type = "social"
    config_help = '{"instance": "https://mastodon.social", "tags": ["bkash", "scamalert"]}'

    def fetch(self):
        inst = self.config.get("instance", "https://mastodon.social").rstrip("/")
        for tag in self.config.get("tags", []):
            for st in self.get(f"{inst}/api/v1/timelines/tag/{tag}", params={"limit": 40}).json():
                text = re.sub(r"<[^>]+>", " ", st.get("content") or "").strip()
                if text and st.get("url") and st.get("visibility") == "public":
                    yield RawItem(title=text.split("\n")[0][:200], url=st["url"], description=text[:2000],
                                  author=(st.get("account") or {}).get("acct", ""),
                                  published_at=parse_datetime(st["created_at"]) if st.get("created_at") else None)


class BlueskySearchConnector(BaseConnector):
    """Bluesky post search via the official AT Protocol API, signed in with an app password."""

    key, label = "bluesky_search", "Bluesky post search (AT Protocol)"
    source_type = "social"
    required_credentials = ["BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD"]
    access_notes = "Create an app password in Bluesky → Settings → App passwords. Free."
    config_help = '{"queries": ["bkash scam", "প্রতারণা"], "lang": ""}'

    def fetch(self):
        import requests

        s = requests.post("https://bsky.social/xrpc/com.atproto.server.createSession", timeout=20, json={
            "identifier": self.credential("BLUESKY_HANDLE"), "password": self.credential("BLUESKY_APP_PASSWORD")})
        if s.status_code in (400, 401):
            raise NotConfigured("Bluesky rejected the handle or app password.")
        s.raise_for_status()
        sess = s.json()
        for q in self.config.get("queries", ["bkash scam"]):
            data = self.get("https://bsky.social/xrpc/app.bsky.feed.searchPosts", params={"q": q, "limit": 50, "sort": "latest"},
                            headers={"Authorization": f"Bearer {sess['accessJwt']}"}).json()
            for p in data.get("posts", []):
                rec, author = p.get("record", {}), p.get("author", {})
                rkey = p.get("uri", "").rsplit("/", 1)[-1]
                if rec.get("text") and rkey:
                    yield RawItem(title=rec["text"][:200], description=rec["text"], author=author.get("handle", ""),
                                  url=f"https://bsky.app/profile/{author.get('handle')}/post/{rkey}",
                                  published_at=parse_datetime(rec.get("createdAt", "")) if rec.get("createdAt") else None)
