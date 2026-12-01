"""Collector, classifier, de-duplication and publishing rules. All network calls are replaced by local fixtures."""
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.classifier import engine
from apps.classifier.extract import extract, extractive_summary, financial_risk
from apps.collector import pipeline
from apps.collector.connectors import REGISTRY
from apps.intelligence.models import SuspiciousURL
from apps.notifications.models import Notification
from apps.scams.models import DuplicateRecord, PublishedContent, PublishingPolicy, ScamPost
from apps.sources import credentials
from apps.sources.models import SourceConnector

from .base import APITest

FX = Path(__file__).parent / "fixtures"


class FakeResp:
    def __init__(self, body: bytes, status=200, headers=None):
        self.content, self.status_code, self.headers = body, status, headers or {}
        self.text = body.decode("utf-8", "replace")
        self.ok = status < 400
        self.url = ""

    def iter_content(self, n):
        yield self.content

    def close(self):
        pass

    def json(self):
        import json

        return json.loads(self.text)


def fake_get(url, **kw):
    if "news.google.com" in url:
        return FakeResp((FX / "google_news.xml").read_bytes())
    if "youtube.com/feeds" in url:
        return FakeResp((FX / "youtube.xml").read_bytes())
    if "gdeltproject" in url:
        return FakeResp((FX / "gdelt.json").read_bytes())
    if "reddit.com" in url:
        return FakeResp((FX / "reddit.xml").read_bytes())
    if "openphish" in url:
        return FakeResp((FX / "openphish.txt").read_bytes())
    if url.endswith("robots.txt"):
        return FakeResp(b"User-agent: *\nAllow: /\n")
    if "cirt.gov.bd" in url:
        return FakeResp((FX / "cirt.html").read_bytes())
    raise AssertionError(f"Unexpected network call: {url}")


def run(name):
    c = SourceConnector.objects.get(name=name)
    with mock.patch("apps.collector.connectors.base.requests.get", side_effect=fake_get):
        return pipeline.run_connector(c.pk, "test"), c


@override_settings(AI_PROVIDER="none", CREDENTIALS_ENCRYPTION_KEY="")
class CollectorTests(APITest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        call_command("seed_sources", verbosity=0)

    # ---------- classifier
    def test_language_detection(self):
        self.assertEqual(engine.detect_language("বিকাশ এজেন্ট সেজে প্রতারণা"), "bn")
        self.assertEqual(engine.detect_language("Fraudsters posing as bKash agents"), "en")
        self.assertEqual(engine.detect_language("apnar bkash e taka pathan, vai OTP ta bolen"), "bn-Latn")

    def test_contextual_classification_not_keyword_only(self):
        scam = engine.classify("প্রতারক চক্র বিকাশ এজেন্ট সেজে গ্রাহকদের কাছ থেকে টাকা নিচ্ছে")
        brand_news = engine.classify("bKash introduces new feature for merchants")
        sports = engine.classify("Bangladesh wins the toss and elects to bat in Chattogram")
        self.assertTrue(scam.is_scam_related)
        self.assertFalse(brand_news.is_scam_related, "a brand name alone must not make an item a scam")
        self.assertFalse(sports.is_scam_related)
        job = engine.classify("ভুয়া নিয়োগ বিজ্ঞপ্তি দিয়ে চাকরিপ্রার্থীদের কাছ থেকে টাকা আদায়")
        self.assertEqual(job.category, "job-recruitment")
        en = engine.classify("Fraudsters hacked her Facebook account and demanded money from friends")
        self.assertTrue(en.is_scam_related)

    def test_attributes_and_summary_are_grounded(self):
        attrs = extract("Fake bKash agent took Tk 25,000 over the phone", "Caller asked for the OTP.", None, "en")
        self.assertIn("bKash", attrs["platform"])
        self.assertIn("Asks for OTP or PIN", attrs["method"])
        self.assertEqual(attrs["country"], "Bangladesh")
        self.assertEqual(financial_risk("প্রায় ২ কোটি টাকা হাতিয়ে নেয়")["level"], "high")
        self.assertEqual(extractive_summary("Title", ""), "")  # no description → no invented summary
        s = extractive_summary("T", "First sentence has enough words here. Second one also. Third is extra words.", 8)
        self.assertTrue(s.startswith("First sentence"))

    # ---------- pipeline + publishing rules
    def test_google_news_rule_a_dedupe_and_irrelevant(self):
        task, c = run("Prothom Alo · Google News")
        self.assertEqual(task.status, "success")
        posts = ScamPost.objects.filter(connector=c)
        self.assertEqual(posts.count(), 2)  # bKash + fake job; cricket dropped; duplicate merged
        self.assertEqual(task.irrelevant, 1)
        self.assertEqual(task.duplicates, 1)
        self.assertEqual(DuplicateRecord.objects.filter(method="fingerprint").count(), 1)
        p = posts.get(original_title__startswith="বিকাশ")
        self.assertEqual(p.source_name, "প্রথম আলো")  # publisher from Google News kept as attribution
        self.assertEqual(p.publication_status, "published")
        self.assertEqual(p.publish_label, "source")
        self.assertEqual(p.publication.rule, "A")
        self.assertEqual(p.language, "bn")
        self.assertTrue(p.classifications.exists())
        self.assertFalse(p.is_demo)
        # second run: everything already known
        task2, _ = run("Prothom Alo · Google News")
        self.assertEqual(task2.created, 0)

    def test_youtube_feed_creates_playable_videos(self):
        task, c = run("Somoy TV · YouTube")
        v = ScamPost.objects.get(video_id="TESTvid0001")
        self.assertEqual(v.source_type, "tv")
        self.assertTrue(v.embeddable)
        self.assertIn("hqdefault", v.thumbnail_url)
        self.assertTrue(v.ai_summary)  # extractive summary from the video description
        self.assertFalse(ScamPost.objects.filter(video_id="TESTvid0002").exists())  # weather video dropped
        self.assertEqual(v.category.slug in ("investment", "cryptocurrency-scam", "ponzi-scheme"), True)

    def test_community_source_rule_b_label(self):
        PublishingPolicy.objects.update(min_relevance_ai=0.5)
        run("Reddit · r/bangladesh (RSS)")
        p = ScamPost.objects.get(source_platform="reddit")
        self.assertEqual(p.publication_status, "published")
        self.assertEqual(p.publish_label, "ai_detected")
        self.assertEqual(p.verification_status, "under_review")
        self.assertEqual(p.publication.rule, "B")

    def test_auto_publish_off_holds_everything(self):
        PublishingPolicy.objects.update(auto_publish_enabled=False)
        run("Prothom Alo · Google News")
        self.assertFalse(ScamPost.objects.filter(publication_status="published").exists())
        self.assertFalse(PublishedContent.objects.exists())

    def test_gdelt_and_official_listing(self):
        run("GDELT · Bangladesh outlets (English)")
        self.assertTrue(ScamPost.objects.filter(original_url__contains="fraud-courier").exists())
        self.assertFalse(ScamPost.objects.filter(original_url__contains="exports").exists())
        run("BGD e-GOV CIRT · Alerts")
        p = ScamPost.objects.get(source_platform="bgd-cirt")
        self.assertIn("/alerts/mbjob", p.original_url)

    def test_openphish_keeps_only_bangladesh_urls(self):
        task, _ = run("OpenPhish")
        self.assertEqual(SuspiciousURL.objects.count(), 2)
        self.assertFalse(SuspiciousURL.objects.filter(url__contains="paypal").exists())
        u = SuspiciousURL.objects.get(url__contains="bkash")
        self.assertTrue(u.bangladesh_related)
        self.assertEqual(u.sources, ["OpenPhish"])
        self.assertEqual(u.observations.count(), 1)

    # ---------- reliability
    def test_pending_connectors_produce_no_data_and_no_network(self):
        for name in ["Facebook · public Pages", "X · recent search", "URLhaus (abuse.ch)", "YouTube · keyword search (API)"]:
            task, c = run(name)  # fake_get raises if any request were made
            c.refresh_from_db()
            self.assertEqual(task.status, "pending_configuration")
            self.assertEqual(c.status, "pending_configuration")
        task, c = run("Facebook · Groups")
        c.refresh_from_db()
        self.assertEqual(c.status, "unavailable")
        self.assertEqual(ScamPost.objects.count(), 0)

    def test_failures_back_off_and_alert_admins(self):
        c = SourceConnector.objects.get(name="Dhaka Post · Google News")
        def boom(url, **kw):
            raise __import__("requests").ConnectionError("down")
        with mock.patch("apps.collector.connectors.base.requests.get", side_effect=boom):
            for _ in range(3):
                pipeline.run_connector(c.pk)
        c.refresh_from_db()
        self.assertEqual(c.consecutive_failures, 3)
        self.assertEqual(c.status, "error")
        self.assertTrue(c.alert_sent)
        self.assertGreater(c.next_run_at, timezone.now())
        self.assertTrue(Notification.objects.filter(user=self.admin, kind="connector_down").exists())
        # recovery resets state
        with mock.patch("apps.collector.connectors.base.requests.get", side_effect=fake_get):
            pipeline.run_connector(c.pk)
        c.refresh_from_db()
        self.assertEqual((c.status, c.consecutive_failures, c.alert_sent), ("active", 0, False))

    def test_rate_limit_respects_retry_after(self):
        c = SourceConnector.objects.get(name="New Age · Google News")
        with mock.patch("apps.collector.connectors.base.requests.get",
                        return_value=FakeResp(b"", 429, {"Retry-After": "1200"})):
            task = pipeline.run_connector(c.pk)
        c.refresh_from_db()
        self.assertEqual(task.status, "rate_limited")
        self.assertGreaterEqual((c.next_run_at - timezone.now()).total_seconds(), 1100)
        self.assertEqual(c.consecutive_failures, 0)

    def test_scheduler_dispatches_only_due_enabled_connectors(self):
        SourceConnector.objects.update(next_run_at=timezone.now() + timezone.timedelta(hours=1))
        SourceConnector.objects.filter(name="Prothom Alo · Google News").update(next_run_at=timezone.now())
        SourceConnector.objects.filter(name="LinkedIn").update(next_run_at=timezone.now())  # disabled
        self.assertEqual(list(pipeline.due_connectors()),
                         list(SourceConnector.objects.filter(name="Prothom Alo · Google News").values_list("id", flat=True)))
        from apps.collector.tasks import dispatch_due_connectors

        with mock.patch("apps.collector.connectors.base.requests.get", side_effect=fake_get):
            self.assertEqual(dispatch_due_connectors(), 1)
        self.assertEqual(ScamPost.objects.count(), 2)

    def test_every_registered_connector_is_seeded_or_documented(self):
        used = set(SourceConnector.objects.values_list("connector_type", flat=True))
        self.assertTrue({"google_news", "gdelt", "youtube_rss", "reddit_rss", "openphish", "html_listing"} <= used)
        for key, cls in REGISTRY.items():
            self.assertTrue(cls.label and (cls.available or cls.access_notes), key)

    # ---------- credentials
    def test_credentials_encrypted_and_env_wins(self):
        from cryptography.fernet import Fernet

        with override_settings(CREDENTIALS_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            credentials.set_credential("X_BEARER_TOKEN", "secret-token-123", self.admin)
            from apps.sources.models import Credential

            raw = bytes(Credential.objects.get(name="X_BEARER_TOKEN").encrypted_value)
            self.assertNotIn(b"secret-token-123", raw)
            self.assertEqual(credentials.get_credential("X_BEARER_TOKEN"), "secret-token-123")
            self.assertEqual(credentials.credential_source("X_BEARER_TOKEN"), "admin")
            with mock.patch.dict("os.environ", {"X_BEARER_TOKEN": "from-env"}):
                self.assertEqual(credentials.get_credential("X_BEARER_TOKEN"), "from-env")
