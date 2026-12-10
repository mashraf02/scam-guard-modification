"""Create the 32 scam categories + keywords and every source/connector from the master prompt with its real status.

Idempotent: re-running updates names/notes but never overwrites admin-edited config, intervals or enabled flags.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.classifier.data.taxonomy import CATEGORIES
from apps.intelligence.models import ScamCategory
from apps.scams.models import PublishingPolicy, ScamKeyword
from apps.sources.credentials import get_credential
from apps.sources.models import SourceConnector, SourcePlatform

WARNINGS = {
    "bkash-scam": ["Caller says money was sent to you “by mistake”", "Asks for your PIN or OTP", "Claims to be bKash customer care from a personal number"],
    "nagad-scam": ["Unofficial Nagad offer links", "Requests for PIN or verification code"],
    "rocket-scam": ["Fake agent asks you to dial a code", "Unexpected Rocket ‘refund’ request"],
    "facebook-marketplace": ["Seller insists on advance payment", "Price far below market", "Refuses meeting or cash on delivery"],
    "fake-facebook-page": ["Page recently created or renamed", "No verification badge on a brand page", "Asks you to message on WhatsApp to claim"],
    "instagram-scam": ["Giveaway asks for a fee or login", "New shop account with copied photos"],
    "youtube-scam": ["Comments promoting a WhatsApp number", "Investment ‘tips’ with guaranteed profit"],
    "freelancing-scam": ["Pay to unlock tasks or training", "Earnings shown but withdrawal needs a fee"],
    "cryptocurrency-scam": ["Guaranteed daily returns", "Withdrawal blocked until you pay ‘tax’"],
    "fake-giveaway": ["You must pay delivery or processing to claim a prize", "Link asks for account login"],
    "courier-scam": ["Parcel ‘held’ until you pay a fee by link", "SMS link to a look-alike courier site"],
    "visa-immigration": ["Guaranteed visa for a large advance", "Agent not licensed by BMET", "Ticket and visa only after full payment"],
    "fake-website": ["Domain slightly misspells a known brand", "Only mobile wallet payment accepted"],
    "ponzi-scheme": ["Returns paid from new members' money", "Rewards for recruiting others"],
    "online-gambling": ["Betting app promises guaranteed wins", "Deposit via personal wallet numbers"],
}


def tg(site, lang, name):
    return {"site": site, "lang": lang, "bangladesh_source": True, "label": name}


NEWS = [  # (platform key, name, domain, language)
    ("prothomalo", "Prothom Alo", "prothomalo.com", "bn"), ("dailystar", "The Daily Star", "thedailystar.net", "en"),
    ("dhakatribune", "Dhaka Tribune", "dhakatribune.com", "en"), ("bdnews24", "bdnews24.com", "bdnews24.com", "bn"),
    ("tbs", "The Business Standard", "tbsnews.net", "en"), ("banglatribune", "Bangla Tribune", "banglatribune.com", "bn"),
    ("jagonews24", "Jago News 24", "jagonews24.com", "bn"), ("dhakapost", "Dhaka Post", "dhakapost.com", "bn"),
    ("risingbd", "RisingBD", "risingbd.com", "bn"), ("newage", "New Age", "newagebd.net", "en"),
]
TV = [
    ("somoy", "Somoy TV", "somoynews.tv", "bn", "UCxHoBXkY88Tb8z1Ssj6CWsQ"),
    ("jamuna", "Jamuna TV", "jamuna.tv", "bn", "UCN6sm8iHiPd0cnoUardDAnw"),
    ("channel24", "Channel 24", "channel24bd.tv", "bn", "UCHLqIOMPk20w-6cFgkA90jw"),
    ("ekattor", "Ekattor TV", "ekattor.tv", "bn", "UCtqvtAVmad5zywaziN6CbfA"),
    ("ntv", "NTV", "ntvbd.com", "bn", "UCUDQdVsKssximyFwg4IxnOQ"),
    ("rtv", "RTV", "rtvonline.com", "bn", "UC2P5Fd5g41Gtdqf0Uzh8Qaw"),
    ("dbc", "DBC News", "dbcnews.tv", "bn", "UCUvXoiDEKI8VZJrr58g4VAw"),
    ("independent", "Independent Television", "independent24.com", "bn", "UCATUkaOHwO9EP_W87zCiPbA"),
    ("atn", "ATN News", "atnnewstv.com", "bn", "UC9Rgo0CrNyd7OWliLekqqGA"),
]
# Extra YouTube uploads from news publishers (verified official channel IDs)
EXTRA_YT = {
    "prothomalo": "UCeG7m5-AJ4I0H4EIleIty4Q",
    "dailystar": "UCKSJ5rTXq-pYgAmAOhVS_zQ",
    "dhakatribune": "UCB58cDLM3zZlgV6iIG9bdoQ",
    "bdnews24": "UCjFMRqrsABGBh-6eFUlMuAA",
    "tbs": "UCUNEzmQ3zcifrhn0HwCgjYg",
    "banglatribune": "UCPbpOnmqK8O_FC4ejdzDTHQ",
    "dhakapost": "UCuzoe7B4zeAKhdhcNKsQJ1w",
}
PROMINENT_YT_CHANNELS = list(dict.fromkeys([*EXTRA_YT.values(), *[yt for *_, yt in TV if yt]]))


def P(key, name, kind, website="", notes="", docs=""):
    p, _ = SourcePlatform.objects.update_or_create(key=key, defaults=dict(
        name=name, kind=kind, website=website, access_notes=notes, docs_url=docs))
    return p


def C(platform, name, ctype, *, config=None, trust="unverified", interval=60, enabled=True):
    from django.conf import settings

    from apps.collector.connectors import REGISTRY

    cls = REGISTRY[ctype]
    if cls.produces != "lookup":
        interval = min(interval, settings.COLLECTION_INTERVAL_MINUTES)  # at least hourly by default
    obj, created = SourceConnector.objects.get_or_create(platform=platform, name=name, defaults=dict(
        connector_type=ctype, config=config or {}, trust_tier=trust, interval_minutes=interval, enabled=enabled))
    if created:
        if not cls.available:
            obj.status, obj.status_detail = "unavailable", cls.access_notes[:500]
        elif cls.required_credentials and not all(get_credential(n) for n in cls.required_credentials):
            obj.status = "pending_configuration"
            obj.status_detail = f"Needs {', '.join(cls.required_credentials)}. {cls.access_notes}"[:500]
        elif ctype == "youtube_rss" and not obj.config.get("channel_ids"):
            obj.status, obj.status_detail = "pending_configuration", "Add the channel ID (or resolve its @handle) to start."
        obj.next_run_at = timezone.now()
        obj.save()
    return obj


class Command(BaseCommand):
    help = "Seed scam categories, keywords and all sources/connectors (real status, no fake data)"

    def handle(self, *args, **opts):
        for i, (slug, name, icon, color, short, kws) in enumerate(CATEGORIES):
            cat, created = ScamCategory.objects.get_or_create(slug=slug, defaults=dict(name=name, icon=icon, color=color, short=short))
            cat.name, cat.icon, cat.color, cat.order, cat.is_active = name, icon, color, i, True
            cat.short = cat.short or short
            cat.keywords = list(dict.fromkeys((cat.keywords or []) + kws))
            if not cat.warning_signs and slug in WARNINGS:
                cat.warning_signs = WARNINGS[slug]
            cat.save()
            for k in kws:
                lang = "bn" if any("ঀ" <= ch <= "৿" for ch in k) else "en"
                ScamKeyword.objects.get_or_create(category=cat, term=k.lower(), defaults={"language": lang})
        PublishingPolicy.objects.get_or_create(pk=1)

        # ---- Newspapers and TV (keyless via Google News; YouTube uploads via channel feeds)
        for key, name, domain, lang in NEWS:
            p = P(key, name, "news", f"https://{domain}")
            C(p, f"{name} · Google News", "google_news", config=tg(domain, lang, name), trust="established", interval=60)
            C(p, f"{name} · Website", "news_site", trust="established", interval=120,
              config={"homepage": f"https://www.{domain}" if domain.count(".") == 1 else f"https://{domain}", "bangladesh_source": True,
                      "enrich": True, "max_enrich": 10})
            if key in EXTRA_YT:
                C(p, f"{name} · YouTube", "youtube_rss", config={"channel_ids": [EXTRA_YT[key]], "bangladesh_source": True},
                  trust="established", interval=120)
        for key, name, domain, lang, yt in TV:
            p = P(key, name, "tv", f"https://{domain}")
            C(p, f"{name} · Google News", "google_news", config=tg(domain, lang, name), trust="established", interval=90)
            C(p, f"{name} · Website", "news_site", trust="established", interval=180,
              config={"homepage": f"https://www.{domain}" if domain.count(".") == 1 else f"https://{domain}", "bangladesh_source": True,
                      "enrich": True, "max_enrich": 8})
            C(p, f"{name} · YouTube", "youtube_rss", trust="established", interval=120, enabled=bool(yt),
              config={"channel_ids": [yt] if yt else [], "bangladesh_source": True,
                      **({} if yt else {"setup": "Paste the channel's @handle in Control Room → Sources to resolve its ID"})})

        # ---- Search / aggregators
        gn = P("google-news", "Google News", "search", "https://news.google.com",
               "Public RSS search. Used to follow publishers by domain without an API key.")
        C(gn, "Google News · Bangla scam search", "google_news", config={"lang": "bn", "when": "1d"}, trust="community", interval=45)
        C(gn, "Google News · English scam search (BD)", "google_news",
          config={"lang": "en", "query": "(scam OR fraud OR fraudsters OR phishing) Bangladesh", "when": "1d"}, trust="community", interval=45)
        gd = P("gdelt", "GDELT", "search", "https://www.gdeltproject.org", "Free, keyless. Limit: one request every 5 seconds.",
               "https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/")
        C(gd, "GDELT · Bangladesh outlets (English)", "gdelt", trust="established", interval=60,
          config={"query": "(scam OR fraud OR fraudsters OR phishing OR hacked) sourcecountry:bangladesh", "timespan": "1d"})
        C(gd, "GDELT · Bangla-language outlets", "gdelt", trust="established", interval=60,
          config={"query": "(প্রতারণা OR প্রতারক OR জালিয়াতি) sourcelang:bengali", "timespan": "1d", "bangladesh_source": True})

        # ---- Video (prominent Bangladeshi news & TV channels only)
        yt = P("youtube", "YouTube", "video", "https://www.youtube.com",
               "Prominent news & TV channel feeds need no key. API search is restricted to verified news channels.",
               "https://developers.google.com/youtube/v3/getting-started")
        C(yt, "YouTube · keyword search (API)", "youtube_api", trust="established", interval=360,
          config={"channel_ids": PROMINENT_YT_CHANNELS, "queries": ["প্রতারণা|জালিয়াতি|ভুয়া|হ্যাক|scam|fraud"],
                  "region": "BD", "max": 20, "bangladesh_source": True,
                  "note": "Searches only verified Bangladeshi news & TV YouTube channels"})

        # ---- Social media (official APIs only)
        fb = P("facebook", "Facebook", "social", "https://facebook.com",
               "Pages: Meta Graph API with Page Public Content Access. Groups: no API since April 2024.",
               "https://developers.facebook.com/docs/graph-api")
        C(fb, "Facebook · public Pages", "meta_pages", trust="community", interval=60,
          config={"page_ids": [], "note": "Add Page IDs of official warning pages (e.g. police, banks, MFS providers)"})
        C(fb, "Facebook · Groups", "facebook_groups", enabled=False)
        ig = P("instagram", "Instagram", "social", "https://instagram.com", "Business Discovery API for public professional accounts.")
        C(ig, "Instagram · business accounts", "instagram_business", trust="community", config={"usernames": []})
        th = P("threads", "Threads", "social", "https://threads.net", "Threads API keyword search (approval required).")
        C(th, "Threads · keyword search", "threads_api", trust="community", config={"queries": ["bkash scam", "প্রতারণা"]})
        x = P("x", "X (Twitter)", "social", "https://x.com", "API v2 recent search requires a paid tier.")
        C(x, "X · recent search", "x_api", trust="community", interval=120)
        tt = P("tiktok", "TikTok", "social", "https://tiktok.com", "Research API: approved researchers only.")
        C(tt, "TikTok · Research API", "tiktok_research", trust="community", interval=720)
        li = P("linkedin", "LinkedIn", "social", "https://linkedin.com", "No public content API.")
        C(li, "LinkedIn", "linkedin", enabled=False)

        # ---- Messaging
        tg_ = P("telegram", "Telegram", "messaging", "https://telegram.org", "Bot API: only channels where your bot is admin.")
        C(tg_, "Telegram · authorised channels", "telegram_bot", trust="community", interval=30)
        wa = P("whatsapp", "WhatsApp Business", "messaging", "https://business.whatsapp.com",
               "Groups are private. Use a WhatsApp Business tip line that forwards to the Report form.")
        C(wa, "WhatsApp · groups", "whatsapp_groups", enabled=False)

        # ---- Community
        rd = P("reddit", "Reddit", "community", "https://reddit.com")
        C(rd, "Reddit · r/bangladesh (RSS)", "reddit_rss", trust="community", interval=120,
          config={"subreddit": "bangladesh", "query": "scam OR fraud OR bkash OR nagad OR প্রতারণা"})
        C(rd, "Reddit · r/dhaka (RSS)", "reddit_rss", trust="community", interval=180,
          config={"subreddit": "dhaka", "query": "scam OR fraud OR bkash OR প্রতারণা", "bangladesh_source": True})
        C(rd, "Reddit · API (higher volume)", "reddit_api", trust="community", interval=60,
          config={"subreddits": ["bangladesh", "dhaka"], "query": "scam OR fraud OR bkash"})
        qu = P("quora", "Quora", "community", "https://quora.com", "No public API.")
        C(qu, "Quora", "quora", enabled=False)

        # ---- Official / government
        cirt = P("bgd-cirt", "BGD e-GOV CIRT", "government", "https://cirt.gov.bd",
                 "Bangladesh national CIRT. No RSS, so the public alerts and advisories listings are read (robots.txt respected).")
        C(cirt, "BGD e-GOV CIRT · Alerts", "html_listing", trust="official", interval=360,
          config={"url": "https://cirt.gov.bd/alerts", "link_prefix": "/alerts/", "bangladesh_source": True})
        C(cirt, "BGD e-GOV CIRT · Advisories", "html_listing", trust="official", interval=360,
          config={"url": "https://cirt.gov.bd/advisories", "link_prefix": "/advisories/", "bangladesh_source": True})
        sc = P("scamcheck-bd", "ScamCheck Bangladesh", "community", "",
               "No public feed or API was found. Add a feed URL or partner API here once one is provided.")
        obj = C(sc, "ScamCheck Bangladesh · feed", "rss", trust="community", enabled=False, config={"url": ""})
        if obj.status == "active" and not obj.config.get("url"):
            obj.status, obj.status_detail = "pending_configuration", "Feed URL not available yet."
            obj.save()

        # ---- Threat intelligence
        ti = [("openphish", "OpenPhish", "https://openphish.com", "openphish", 720),
              ("urlhaus", "URLhaus (abuse.ch)", "https://urlhaus.abuse.ch", "urlhaus", 60),
              ("phishtank", "PhishTank", "https://phishtank.org", "phishtank", 360),
              ("safe-browsing", "Google Safe Browsing", "https://safebrowsing.google.com", "safe_browsing", 1440),
              ("virustotal", "VirusTotal", "https://virustotal.com", "virustotal", 1440)]
        for key, name, site, ctype, every in ti:
            p = P(key, name, "threat_intel", site)
            C(p, name, ctype, trust="established", interval=every, enabled=ctype not in ("safe_browsing", "virustotal"),
              config={"bangladesh_only": True})

        # ---- More keyless threat feeds (only Bangladesh-related URLs are kept)
        pdb = P("phishing-database", "Phishing.Database", "threat_intel", "https://github.com/Phishing-Database/Phishing.Database")
        C(pdb, "Phishing.Database · active links", "phishing_database", trust="established", interval=720,
          config={"bangladesh_only": True, "max_items": 200000})
        ps = P("phishstats", "PhishStats", "threat_intel", "https://phishstats.info")
        C(ps, "PhishStats · latest", "phishstats", trust="established", interval=360, config={"bangladesh_only": True, "size": 100})
        tf = P("threatfox", "ThreatFox (abuse.ch)", "threat_intel", "https://threatfox.abuse.ch")
        C(tf, "ThreatFox · recent IOCs", "threatfox", trust="established", interval=360, config={"bangladesh_only": True, "days": 1})

        # ---- Open social networks with authorised public APIs
        md = P("mastodon", "Mastodon", "social", "https://joinmastodon.org", "Public hashtag timelines via the official API. No login.")
        C(md, "Mastodon · scam hashtags", "mastodon_tag", trust="community", interval=180,
          config={"instance": "https://mastodon.social", "tags": ["bkash", "nagad", "bangladesh", "scamalert"]})
        bs = P("bluesky", "Bluesky", "social", "https://bsky.app", "Official AT Protocol API with an app password.")
        C(bs, "Bluesky · post search", "bluesky_search", trust="community", interval=120,
          config={"queries": ["bkash scam", "nagad scam", "প্রতারণা", "bangladesh scam"]})

        # ---- Authorised email newsletters
        nl = P("newsletters", "Email newsletters", "news", "",
               "A dedicated mailbox subscribed to advisories and newsletters you're authorised to receive.")
        C(nl, "Newsletters · official advisories", "email_newsletter", trust="official", interval=30,
          config={"folder": "INBOX", "allowed_senders": [], "require_auth": True})
        C(nl, "Newsletters · Google Alerts & publishers", "email_newsletter", trust="community", interval=30,
          config={"folder": "Alerts", "allowed_senders": ["googlealerts-noreply@google.com"], "require_auth": True})

        # ---- Official pages shown with each platform's own embed plugin (nothing is collected from them)
        from apps.sources.models import SocialEmbed

        for i, (plat, name, url, desc) in enumerate([
            ("facebook", "Police Cyber Support for Women (PCSW)", "https://www.facebook.com/PCSW.PHQ",
             "Bangladesh Police's all-women cyber support wing. Hotline 01320000888."),
            ("facebook", "BGD e-GOV CIRT", "https://www.facebook.com/bgdegovcirt",
             "Bangladesh's national computer incident response team: advisories and alerts."),
            ("facebook", "bKash", "https://www.facebook.com/bKashlimited",
             "bKash's official page. Offers are only announced through official channels."),
        ]):
            SocialEmbed.objects.get_or_create(url=url, defaults={"platform": plat, "name": name, "description": desc, "order": i})

        n = SourceConnector.objects.count()
        by = {s: SourceConnector.objects.filter(status=s).count() for s, _ in SourceConnector.STATUS}
        if opts["verbosity"]:
            self.stdout.write(self.style.SUCCESS(f"{len(CATEGORIES)} categories, {SourcePlatform.objects.count()} platforms, {n} connectors {by}"))
