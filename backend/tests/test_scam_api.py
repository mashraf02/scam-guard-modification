"""Public feed, URL checker, moderation of AI decisions and Control Room APIs."""
from unittest import mock

from cryptography.fernet import Fernet
from django.core.management import call_command
from django.test import override_settings

from apps.classifier.models import TrainingExample
from apps.intelligence.models import SuspiciousURL
from apps.scams.models import AdminReview, ScamPost
from apps.sources.models import SourceConnector

from .base import APITest
from .test_collector import fake_get, run


@override_settings(AI_PROVIDER="none")
class ScamAPITests(APITest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        call_command("seed_sources", verbosity=0)

    def setUp(self):
        super().setUp()
        run("Prothom Alo · Google News")
        run("OpenPhish")
        self.post = ScamPost.objects.get(original_title__startswith="বিকাশ")

    def test_feed_shows_only_published_with_source_link(self):
        ScamPost.objects.filter(original_title__startswith="ভুয়া").update(publication_status="held")
        r = self.c.get("/api/v1/feed/")
        self.assertEqual(r.status_code, 200)
        items = r.json()["results"]
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["url"].startswith("https://"))
        self.assertEqual(items[0]["label"], "source")
        self.assertEqual(self.c.get("/api/v1/feed/?section=financial").json()["count"], 1)
        self.assertEqual(self.c.get("/api/v1/feed/?section=videos").json()["count"], 0)

    def test_home_blocks(self):
        d = self.c.get("/api/v1/feed-home/").json()
        for k in ["latest", "ai_detected", "news", "videos", "trending_categories", "by_source", "most_reported",
                  "suspicious_urls", "awareness", "counts"]:
            self.assertIn(k, d)
        self.assertEqual(d["counts"]["suspicious_urls"], 2)
        self.assertIn("[.]", d["suspicious_urls"][0]["defanged"])
        self.assertTrue(self.c.get("/api/v1/feed-stats/").json()["by_category"])

    def test_check_url(self):
        r = self.c.post("/api/v1/check-url/", {"url": "https://bkash-reward-bd.example.test/login"}, format="json")
        self.assertEqual(r.json()["verdict"], "dangerous")
        self.assertEqual({s["status"] for s in r.json()["services"]}, {"not_configured"})
        r = self.c.post("/api/v1/check-url/", {"url": "https://www.bkash.com"}, format="json")
        self.assertEqual(r.json()["verdict"], "no_known_threats")
        self.assertEqual(self.c.post("/api/v1/check-url/", {}, format="json").status_code, 400)
        lst = self.c.get("/api/v1/suspicious-urls/").json()
        self.assertEqual(lst["count"], 2)
        self.assertNotIn("url", lst["results"][0])  # only the defanged form is exposed

    def test_review_permissions_and_actions(self):
        url = f"/api/v1/admin/review/{self.post.pk}/act/"
        self.assertEqual(self.as_(self.user).post(url, {"action": "reject"}).status_code, 403)
        mod = self.as_(self.mod)
        self.assertEqual(mod.post(url, {"action": "verify"}, format="json").status_code, 400)  # evidence required
        r = mod.post(url, {"action": "verify", "evidence": ["https://police.gov.bd/notice/1"]}, format="json")
        self.assertEqual(r.json()["verification_status"], "verified")
        self.assertEqual(r.json()["label"], "verified")
        self.post.refresh_from_db()
        self.assertEqual(self.post.publication.rule, "D")
        r = mod.post(url, {"action": "recategorize", "category": "mfs-fraud"}, format="json")
        self.assertEqual(r.json()["category"]["slug"], "mfs-fraud")
        self.assertTrue(TrainingExample.objects.filter(category__slug="mfs-fraud", source="admin").exists())
        mod.post(url, {"action": "edit_summary", "summary": "Edited by moderator."}, format="json")
        self.post.refresh_from_db()
        self.assertEqual((self.post.ai_summary, self.post.summary_method), ("Edited by moderator.", "edited"))
        r = mod.post(url, {"action": "reject", "not_scam": True}, format="json")
        self.assertEqual(r.json()["publication_status"], "rejected")
        self.assertTrue(TrainingExample.objects.filter(category__isnull=True).exists())
        self.assertEqual(AdminReview.objects.filter(post=self.post).count(), 4)
        self.assertEqual(self.c.get("/api/v1/feed/").json()["count"], 1)
        other = ScamPost.objects.exclude(pk=self.post.pk).first()
        mod.post(f"/api/v1/admin/review/{other.pk}/act/", {"action": "mark_duplicate", "duplicate_of": str(self.post.pk)},
                 format="json")
        other.refresh_from_db()
        self.assertEqual(other.publication_status, "removed")
        self.assertEqual(mod.get("/api/v1/admin/review/?status=all").json()["count"], 2)

    def test_connectors_admin(self):
        a = self.as_(self.admin)
        self.assertEqual(self.as_(self.mod).get("/api/v1/admin/connectors/").status_code, 403)
        lst = a.get("/api/v1/admin/connectors/").json()
        self.assertGreater(len(lst), 40)
        fb = next(c for c in lst if c["name"] == "Facebook · public Pages")
        self.assertEqual(fb["credentials"], [{"name": "META_ACCESS_TOKEN", "source": None}])
        c = SourceConnector.objects.get(name="Dhaka Post · Google News")
        r = a.patch(f"/api/v1/admin/connectors/{c.pk}/", {"config": {"api_key": "x"}}, format="json")
        self.assertEqual(r.status_code, 400)  # secrets never go in config
        r = a.patch(f"/api/v1/admin/connectors/{c.pk}/", {"interval_minutes": 30, "enabled": False}, format="json")
        self.assertEqual((r.json()["interval_minutes"], r.json()["status"]), (30, "disabled"))
        self.assertEqual(a.patch(f"/api/v1/admin/connectors/{c.pk}/", {"interval_minutes": 1}, format="json").status_code, 400)
        with mock.patch("apps.collector.connectors.base.requests.get", side_effect=fake_get):
            r = a.post(f"/api/v1/admin/connectors/{SourceConnector.objects.get(name='New Age · Google News').pk}/run/")
        self.assertEqual(r.status_code, 202)
        self.assertTrue(a.get("/api/v1/admin/collector-tasks/?status=success").json()["count"] >= 1)
        self.assertTrue(any(t["key"] == "google_news" for t in a.get("/api/v1/admin/connector-types/").json()))

    def test_credentials_never_returned(self):
        a = self.as_(self.admin)
        with override_settings(CREDENTIALS_ENCRYPTION_KEY=""):
            r = a.post("/api/v1/admin/credentials/", {"name": "X_BEARER_TOKEN", "value": "abc"}, format="json")
            self.assertEqual(r.status_code, 400)
        with override_settings(CREDENTIALS_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            r = a.post("/api/v1/admin/credentials/", {"name": "X_BEARER_TOKEN", "value": "super-secret-value"}, format="json")
            self.assertEqual(r.status_code, 200)
            self.assertNotIn("super-secret-value", r.content.decode())
            item = next(i for i in r.json()["items"] if i["name"] == "X_BEARER_TOKEN")
            self.assertEqual(item["source"], "admin")
            self.assertEqual(SourceConnector.objects.get(name="X · recent search").status, "active")  # will retry
            self.assertEqual(a.post("/api/v1/admin/credentials/", {"name": "EVIL", "value": "x"}, format="json").status_code, 400)

    def test_policy_health_classifier(self):
        a = self.as_(self.admin)
        self.assertEqual(a.patch("/api/v1/admin/publishing-policy/", {"min_relevance_ai": 0.8}, format="json")
                         .json()["min_relevance_ai"], 0.8)
        h = a.get("/api/v1/admin/system-health/").json()
        self.assertTrue(h["database"]["ok"])
        self.assertIn("pending_configuration", h["connectors"]["by_status"])
        self.assertIn("version", a.get("/api/v1/admin/classifier/").json())
        kw = self.as_(self.mod).post("/api/v1/admin/keywords/", {"category": "courier-scam", "term": "কুরিয়ার চার্জ",
                                                                  "language": "bn"}, format="json")
        self.assertEqual(kw.status_code, 201)

    def test_demo_items_are_marked(self):
        with override_settings(DEBUG=True):
            call_command("seed_feed_demo", verbosity=0)
        demo = self.c.get("/api/v1/feed/?platform=demo").json()["results"]
        self.assertTrue(demo and all(d["is_demo"] and d["title"].startswith("[DEMO]") for d in demo))
        call_command("seed_feed_demo", clear=True, verbosity=0)
        self.assertFalse(ScamPost.objects.filter(is_demo=True).exists())
