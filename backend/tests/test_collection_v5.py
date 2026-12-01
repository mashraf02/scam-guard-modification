"""API-independent collection: compliance layer, publisher websites, threat lists, newsletters, link submissions."""
import email as email_lib
import json
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.classifier.models import TrainingExample
from apps.collector import pipeline, webpolicy
from apps.collector.connectors.email import authenticated, links_from
from apps.collector.models import MonitoringTask
from apps.intelligence.models import SuspiciousURL
from apps.scams.models import LinkSubmission, ScamPost
from apps.sources.models import SourceConnector

from .base import APITest

FX = Path(__file__).parent / "fixtures"


class Resp:
    def __init__(self, body=b"", status=200, url="", headers=None):
        self.content = body if isinstance(body, bytes) else body.encode()
        self.text = self.content.decode("utf-8", "replace")
        self.status_code, self.url, self.headers, self.ok = status, url, headers or {}, status < 400

    def json(self):
        return json.loads(self.text)

    def iter_content(self, n):
        yield self.content

    def close(self):
        pass

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(str(self.status_code))


class Web:
    """Routes URL substrings to fixture responses and records every URL requested."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url, params=None, **kw):
        full = url + ("?" + "&".join(f"{k}={v}" for k, v in (params or {}).items()) if params else "")
        self.calls.append(full)
        for key, val in self.routes.items():
            if key in full:
                body, status = val if isinstance(val, tuple) else (val, 200)
                return Resp(body, status, url)
        return Resp(b"", 404, url)


def patched(routes):
    w = Web(routes)
    return w, mock.patch("requests.get", side_effect=w)


ALLOW = "User-agent: *\nAllow: /\n"


@override_settings(AI_PROVIDER="none", CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                                                          "LOCATION": "v5-tests"}})
class CollectionV5Tests(APITest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        call_command("seed_sources", verbosity=0)

    def setUp(self):
        super().setUp()
        from django.core.cache import cache

        cache.clear()
        webpolicy.MIN_DELAY = 0.0

    def make(self, name, ctype, config, trust="established", platform="prothomalo"):
        from apps.sources.models import SourcePlatform

        return SourceConnector.objects.create(platform=SourcePlatform.objects.get(key=platform), name=name, connector_type=ctype,
                                              config=config, trust_tier=trust, next_run_at=timezone.now())

    # ---------- compliance layer
    def test_policy_blocks_terms_restricted_platforms_and_robots(self):
        w, p = patched({"robots.txt": "User-agent: *\nDisallow: /private/\n"})
        with p:
            for url in ["https://www.facebook.com/somepage/posts/1", "https://instagram.com/p/x", "https://www.tiktok.com/@a/video/1"]:
                with self.assertRaises(webpolicy.Blocked):
                    webpolicy.polite_get(url)
            with self.assertRaises(webpolicy.Blocked):
                webpolicy.polite_get("https://news.test/private/page")
        self.assertFalse(any("facebook" in c or "instagram" in c or "tiktok" in c for c in w.calls))
        meta = webpolicy.page_metadata((FX / "news_article.html").read_text(), "https://x.test/a")
        self.assertIn("চাকরিপ্রার্থীদের", meta["description"])
        self.assertNotIn("FULL ARTICLE BODY", json.dumps(meta))

    def test_robots_403_means_disallow_all(self):
        _, p = patched({"robots.txt": ("", 403)})
        with p, self.assertRaises(webpolicy.Blocked):
            webpolicy.polite_get("https://locked.test/news")

    # ---------- publisher websites
    def test_news_site_autodiscovers_feed_enriches_metadata_only(self):
        c = self.make("Test Daily · Website", "news_site", {"homepage": "https://www.testdaily.test", "bangladesh_source": True})
        w, p = patched({"robots.txt": ALLOW, "feed/latest.xml": (FX / "news_feed.xml").read_bytes(),
                        "job-fraud-1": (FX / "news_article.html").read_bytes(), "testdaily.test": (FX / "news_home.html").read_bytes()})
        with p:
            task = pipeline.run_connector(c.pk, "test")
        self.assertEqual(task.status, "success", task.message)
        post = ScamPost.objects.get(original_url="https://www.testdaily.test/crime/job-fraud-1")
        self.assertIn("অগ্রিম টাকা", post.ai_summary)                 # from og:description
        self.assertNotIn("FULL ARTICLE BODY", post.original_description + post.ai_summary)
        self.assertEqual(post.publication_status, "published")
        self.assertFalse(ScamPost.objects.filter(original_url__contains="/sports/").exists())
        c.refresh_from_db()
        self.assertEqual(c.config["_discovered"], ["feed", "https://www.testdaily.test/feed/latest.xml"])
        self.assertFalse(any("/sports/bpl" in u for u in w.calls))   # irrelevant articles are never fetched

    def test_news_site_uses_news_sitemap_from_robots(self):
        c = self.make("Other · Website", "news_site", {"homepage": "https://other.test", "bangladesh_source": True})
        _, p = patched({"robots.txt": "User-agent: *\nAllow: /\nSitemap: https://other.test/sitemap-news.xml\n",
                        "sitemap-news.xml": (FX / "news_sitemap.xml").read_bytes(), "other.test/news/otp-1": "<html></html>",
                        "other.test": "<html><head></head></html>"})
        with p:
            task = pipeline.run_connector(c.pk, "test")
        self.assertEqual(task.created, 1, task.message)
        self.assertTrue(ScamPost.objects.filter(original_url="https://other.test/news/otp-1").exists())

    def test_news_site_respects_robots_disallow(self):
        c = self.make("Closed · Website", "news_site", {"homepage": "https://closed.test"})
        w, p = patched({"robots.txt": "User-agent: *\nDisallow: /\n"})
        with p:
            pipeline.run_connector(c.pk, "test")
        c.refresh_from_db()
        self.assertEqual(c.status, "pending_configuration")
        self.assertIn("robots.txt", c.status_detail)
        self.assertEqual([u for u in w.calls if not u.endswith("robots.txt")], [])

    # ---------- threat lists
    def test_phishing_database_keeps_only_bangladesh_urls(self):
        body = "https://bkash-verify.example.test/login\nhttps://paypal.example.test/\nwww.nagad-bonus.example.test\n# comment\n"
        _, p = patched({"Phishing.Database": body})
        with p:
            pipeline.run_connector(SourceConnector.objects.get(name="Phishing.Database · active links").pk, "test")
        self.assertEqual(sorted(SuspiciousURL.objects.values_list("url", flat=True)),
                         ["http://www.nagad-bonus.example.test/", "https://bkash-verify.example.test/login"])

    def test_threatfox_pending_without_key_and_works_with_key(self):
        c = SourceConnector.objects.get(name="ThreatFox · recent IOCs")
        pipeline.run_connector(c.pk, "test")
        c.refresh_from_db()
        self.assertEqual(c.status, "pending_configuration")
        data = {"data": [{"ioc": "https://bkash-gift.example.test/x", "ioc_type": "url", "malware_printable": "x"},
                         {"ioc": "1.2.3.4:80", "ioc_type": "ip:port"}]}
        with mock.patch.dict("os.environ", {"URLHAUS_AUTH_KEY": "k"}), \
                mock.patch("requests.post", return_value=Resp(json.dumps(data))) as post:
            SourceConnector.objects.filter(pk=c.pk).update(status="active")
            pipeline.run_connector(c.pk, "test")
        self.assertEqual(post.call_args.kwargs["headers"]["Auth-Key"], "k")
        self.assertTrue(SuspiciousURL.objects.filter(url="https://bkash-gift.example.test/x", threat_type="malware").exists())

    # ---------- newsletters
    def test_newsletter_parsing_and_spoof_protection(self):
        good = email_lib.message_from_bytes((FX / "newsletter.eml").read_bytes())
        spoof = email_lib.message_from_bytes((FX / "newsletter_spoof.eml").read_bytes())
        self.assertTrue(authenticated(good, "cirt.gov.bd"))
        self.assertFalse(authenticated(spoof, "cirt.gov.bd"))
        links = links_from(good)
        self.assertEqual([u for u, _ in links], ["https://cirt.gov.bd/alerts/fake-bkash-app-campaign"])  # unsubscribe dropped

    def test_newsletter_connector_imap(self):
        c = SourceConnector.objects.get(name="Newsletters · official advisories")
        c.config["allowed_senders"] = ["@cirt.gov.bd"]
        c.status = "active"
        c.save()
        msgs = {1: (FX / "newsletter.eml").read_bytes(), 2: (FX / "newsletter_spoof.eml").read_bytes()}
        box = mock.MagicMock()
        box.uid.side_effect = lambda cmd, *a: ("OK", [b"1 2"]) if cmd == "search" else ("OK", [(b"x", msgs[int(a[0])])])
        env = {"NEWSLETTER_IMAP_HOST": "imap.test", "NEWSLETTER_IMAP_USER": "u", "NEWSLETTER_IMAP_PASSWORD": "p"}
        with mock.patch.dict("os.environ", env), mock.patch("imaplib.IMAP4_SSL", return_value=box):
            task = pipeline.run_connector(c.pk, "test")
        self.assertEqual(task.created, 1, task.message)
        post = ScamPost.objects.get(original_url="https://cirt.gov.bd/alerts/fake-bkash-app-campaign")
        self.assertEqual((post.publication_status, post.publish_label), ("published", "source"))
        self.assertFalse(ScamPost.objects.filter(original_url__contains="evil.test").exists())
        c.refresh_from_db()
        self.assertEqual(c.config["_last_uid"], 2)

    # ---------- public link submissions
    def submit(self, url, desc="Fake page asked me to send bKash money for a prize and then blocked me, call 01712345678", **kw):
        return self.c.post("/api/v1/link-submissions/", {"url": url, "description": desc, "consent": True, **kw}, format="json")

    def test_submission_youtube_oembed_review_and_approve(self):
        _, p = patched({"youtube.com/oembed": json.dumps({"title": "বিকাশ প্রতারণার নতুন কৌশল", "author_name": "Some Channel",
                                                          "thumbnail_url": "https://i.ytimg.com/vi/abcDEF12345/hqdefault.jpg"})})
        with p:
            r = self.submit("https://www.youtube.com/watch?v=abcDEF12345")
        self.assertEqual(r.status_code, 201)
        sub = LinkSubmission.objects.get(code=r.json()["code"])
        self.assertEqual((sub.platform, sub.status, sub.metadata_status), ("youtube", "under_review", "ok"))
        self.assertTrue(sub.suggested_category)
        self.assertEqual(self.c.get("/api/v1/feed/").json()["count"], 0)     # nothing public before review
        self.assertEqual(self.c.get(f"/api/v1/link-submissions/track/?code={sub.code}").json()["status"], "under_review")
        self.assertEqual(self.as_(self.user).get("/api/v1/admin/submissions/").status_code, 403)
        r = self.as_(self.mod).post(f"/api/v1/admin/submissions/{sub.pk}/act/", {"action": "approve", "category": "bkash-scam"}, format="json")
        self.assertEqual(r.json()["status"], "approved")
        post = ScamPost.objects.get(original_url="https://www.youtube.com/watch?v=abcDEF12345")
        self.assertEqual((post.publish_label, post.verification_status, post.video_id), ("community", "unverified", "abcDEF12345"))
        self.assertNotIn("01712345678", post.ai_summary)                     # personal data redacted
        self.assertEqual(post.publication.rule, "C")
        self.assertEqual(self.c.get("/api/v1/feed/?section=social").json()["count"], 1)

    def test_submission_dedupe_honeypot_and_validation(self):
        _, p = patched({"tiktok.com/oembed": json.dumps({"title": "free gift", "embed_product_id": "7300000000000000001"})})
        with p:
            a = self.submit("https://www.tiktok.com/@shop/video/7300000000000000001").json()
            b = self.submit("https://www.tiktok.com/@shop/video/7300000000000000001?utm_source=x").json()
        self.assertEqual(a["code"], b["code"])
        self.assertTrue(b["duplicate"])
        sub = LinkSubmission.objects.get(code=a["code"])
        self.assertEqual(sub.submission_count, 2)
        self.assertEqual(sub.metadata["embed_url"], "https://www.tiktok.com/player/v1/7300000000000000001")
        self.submit("https://spam.test/x", website="i am a bot")
        self.assertFalse(LinkSubmission.objects.filter(url="https://spam.test/x").exists())
        self.assertEqual(self.c.post("/api/v1/link-submissions/", {"url": "https://a.test", "description": "short", "consent": False},
                                     format="json").status_code, 400)

    def test_facebook_without_token_is_never_scraped(self):
        w, p = patched({})
        with p:
            code = self.submit("https://www.facebook.com/fakeshop/posts/123").json()["code"]
        sub = LinkSubmission.objects.get(code=code)
        self.assertEqual((sub.platform, sub.metadata_status), ("facebook", "unavailable"))
        self.assertFalse(any("facebook.com" in u for u in w.calls))

    def test_website_submission_robots_and_reject_trains(self):
        _, p = patched({"robots.txt": "User-agent: *\nDisallow: /\n"})
        with p:
            code = self.submit("https://bkash-bonus-offer.test/claim").json()["code"]
        sub = LinkSubmission.objects.get(code=code)
        self.assertEqual(sub.metadata_status, "blocked")
        self.assertTrue(sub.url_signals)
        self.as_(self.mod).post(f"/api/v1/admin/submissions/{sub.pk}/act/", {"action": "reject", "not_scam": True}, format="json")
        sub.refresh_from_db()
        self.assertEqual(sub.status, "rejected")
        self.assertTrue(TrainingExample.objects.filter(category__isnull=True, source="admin").exists())

    # ---------- automation
    def test_stale_runs_are_closed_and_beat_has_all_jobs(self):
        from django.conf import settings

        from apps.collector.tasks import recover_stale_runs

        c = SourceConnector.objects.first()
        t = MonitoringTask.objects.create(connector=c)
        MonitoringTask.objects.filter(pk=t.pk).update(started_at=timezone.now() - timezone.timedelta(hours=2))
        self.assertEqual(recover_stale_runs(), 1)
        t.refresh_from_db()
        self.assertEqual(t.status, "failed")
        tasks = {v["task"] for v in settings.CELERY_BEAT_SCHEDULE.values()}
        self.assertTrue({"apps.collector.tasks.dispatch_due_connectors", "apps.collector.tasks.recover_stale_runs",
                         "apps.scams.tasks.retry_unprocessed_submissions"} <= tasks)
