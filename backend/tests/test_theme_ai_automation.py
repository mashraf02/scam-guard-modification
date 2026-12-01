from unittest import mock

from apps.ai_assistant.providers import AIUnavailable, AnthropicProvider
from apps.integrations.models import AutomationJob
from apps.integrations.services import run_job, sync_jobs
from apps.news.connectors import canonical, ingest
from apps.news.models import NewsArticle, NewsSource
from apps.video.models import YouTubeChannel

from .base import APITest

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>
<item><title>Police warn of fake bKash support calls asking for OTP</title>
<link>https://news.example.com/a?utm_source=x</link><description>&lt;p&gt;Fraud gang used OTP trick&lt;/p&gt;</description>
<pubDate>Mon, 30 Nov 2026 08:00:00 GMT</pubDate></item>
<item><title>Cricket team wins series</title><link>https://news.example.com/b</link></item>
<item><title>Police warn of fake bKash support calls asking for OTP!</title><link>https://other.example.com/c</link>
<description>scam</description></item>
</channel></rss>"""


class ThemeTests(APITest):
    def test_invalid_and_unreadable_themes_cannot_publish(self):
        a = self.as_(self.admin)
        self.assertEqual(a.post("/api/v1/site-config/themes/", {"tokens": {"primary": "lime"}}, format="json").status_code, 400)
        self.assertEqual(a.post("/api/v1/site-config/themes/", {"tokens": {"evil": "#000000"}}, format="json").status_code, 400)
        t = a.post("/api/v1/site-config/themes/", {"name": "Bad", "tokens": {"text": "#EEEAF6"}}, format="json").data
        r = a.post(f"/api/v1/site-config/themes/{t['id']}/publish/")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["error"]["code"], "contrast")

    def test_publish_appears_publicly_and_rollback(self):
        a = self.as_(self.admin)
        original = self.c.get("/api/v1/site-config/").data["theme"]["primary"]
        t = a.post("/api/v1/site-config/themes/", {"name": "Teal", "tokens": {"primary": "#69D6B0"}}, format="json").data
        a.post(f"/api/v1/site-config/themes/{t['id']}/publish/")
        self.assertEqual(self.c.get("/api/v1/site-config/").data["theme"]["primary"], "#69D6B0")
        self.assertEqual(a.patch(f"/api/v1/site-config/themes/{t['id']}/", {"name": "x"}, format="json").status_code, 400)
        first = [x for x in a.get("/api/v1/site-config/themes/").data if x["version"] == 1][0]
        a.post(f"/api/v1/site-config/themes/{first['id']}/publish/")  # rollback
        self.assertEqual(self.c.get("/api/v1/site-config/").data["theme"]["primary"], original)

    def test_homepage_draft_only_public_after_publish(self):
        a = self.as_(self.admin)
        sections = a.get("/api/v1/site-config/homepage/").data["sections"]
        sections[0]["is_enabled"] = False
        a.put("/api/v1/site-config/homepage/", {"sections": sections}, format="json")
        keys = [s["key"] for s in self.c.get("/api/v1/site-config/").data["homepage"]]
        self.assertIn(sections[0]["key"], keys)
        a.post("/api/v1/site-config/homepage/publish/")
        keys = [s["key"] for s in self.c.get("/api/v1/site-config/").data["homepage"]]
        self.assertNotIn(sections[0]["key"], keys)


class AITests(APITest):
    def test_invalid_inputs(self):
        self.assertEqual(self.c.post("/api/v1/ai/analyze/", {"content": ""}, format="json").status_code, 400)
        self.assertEqual(self.c.post("/api/v1/ai/analyze/", {"input_type": "url", "content": "not a url"}, format="json").status_code, 400)
        self.assertEqual(self.c.post("/api/v1/ai/analyze/", {"input_type": "virus"}, format="json").status_code, 400)
        self.assertEqual(self.c.post("/api/v1/ai/analyze/", {"content": "x" * 6000}, format="json").status_code, 400)

    def test_rule_based_analysis_without_ai(self):
        r = self.c.post("/api/v1/ai/analyze/", {"content": "Your bKash account will be blocked. Tell our agent the OTP now: http://bkash-verify.xyz"}, format="json")
        self.assertEqual(r.data["risk_level"], "high")
        self.assertFalse(r.data["ai_generated"])
        self.assertIn("not proof", r.data["limitations"])
        labels = " ".join(s["label"] for s in r.data["signals"])
        self.assertIn("isn't an official bkash domain", labels)

    def test_official_domain_not_flagged_as_lookalike(self):
        r = self.c.post("/api/v1/ai/analyze/", {"input_type": "url", "content": "https://www.bkash.com/"}, format="json")
        self.assertEqual(r.data["risk_level"], "low")

    def test_ai_failure_falls_back_safely(self):
        with self.settings(ANTHROPIC_API_KEY="test-key"), \
                mock.patch.object(AnthropicProvider, "complete", side_effect=AIUnavailable("timeout")):
            r = self.c.post("/api/v1/ai/analyze/", {"content": "Send money now, urgent"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("unavailable", r.data["ai_note"])

    def test_screenshot_without_ocr_is_explicit(self):
        from .base import png
        with mock.patch("apps.ai_assistant.ocr.is_available", return_value=False):
            r = self.c.post("/api/v1/ai/analyze/", {"input_type": "screenshot", "file": png()}, format="multipart")
        self.assertEqual(r.status_code, 501)

    def test_cyberaid_grounded_and_honest(self):
        r = self.c.post("/api/v1/assistant/", {"message": "Someone asked for my OTP on a bKash call"}, format="json")
        self.assertTrue(r.data["grounded"])
        self.assertTrue(r.data["sources"])
        r2 = self.c.post("/api/v1/assistant/", {"message": "qwzx plorb"}, format="json")
        self.assertFalse(r2.data["grounded"])
        self.assertIn("don't want to guess", r2.data["answer"])


class AutomationTests(APITest):
    def _source(self, **kw):
        return NewsSource.objects.create(name="Test feed", rss_url="https://feed.example.com/rss", **kw)

    def test_rss_ingestion_filters_and_dedupes(self):
        src = self._source()
        resp = mock.Mock(content=RSS, status_code=200)
        resp.raise_for_status = lambda: None
        with mock.patch("apps.news.connectors.requests.get", return_value=resp):
            run = ingest(src)
            self.assertEqual((run.fetched, run.created, run.skipped, run.duplicates), (3, 1, 1, 1))
            run2 = ingest(src)  # same feed again → all duplicates by URL/canonical
            self.assertEqual(run2.created, 0)
        a = NewsArticle.objects.get(duplicate_of__isnull=True)
        self.assertEqual(a.review_status, "pending")
        self.assertEqual(a.canonical_url, canonical("https://news.example.com/a"))
        self.assertEqual(a.ai_summary, "")  # no AI → no invented summary
        self.assertTrue(a.is_scam_related)
        self.assertEqual(self.c.get("/api/v1/news/").data["count"], 0)  # not public until reviewed

    def test_job_retries_with_backoff_then_fails(self):
        src = self._source()
        sync_jobs()
        job = AutomationJob.objects.get(key=f"news:{src.pk}")
        with mock.patch("apps.news.connectors.requests.get", side_effect=OSError("network down")):
            run_job(job)
            self.assertEqual(job.last_status, "retrying")
            run_job(job)
            run_job(job)
        self.assertEqual(job.last_status, "failed")
        self.assertEqual(job.executions.count(), 3)

    def test_youtube_without_key_reports_not_configured(self):
        ch = YouTubeChannel.objects.create(channel_id="UC1234567890123456789012")
        sync_jobs()
        job = AutomationJob.objects.get(key=f"youtube:{ch.pk}")
        ex = run_job(job)
        self.assertEqual(ex.status, "not_configured")
        self.assertIn("YOUTUBE_API_KEY", job.last_error)
