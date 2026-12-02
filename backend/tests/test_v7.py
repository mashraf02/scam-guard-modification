"""Facebook within platform rules (Page Plugin embeds, sharing to your own Page) and the public source network."""
from unittest import mock

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.scams.models import ScamPost
from apps.sources import facebook
from apps.sources.models import FacebookShare, SocialEmbed

from .base import APITest

PAGE = {"META_PAGE_ID": "1234567890", "META_PAGE_ACCESS_TOKEN": "page-token"}


class Resp:
    def __init__(self, data, status=200):
        import json

        self.status_code, self.ok, self._d = status, status < 400, data
        self.content = json.dumps(data).encode()

    def json(self):
        return self._d


@override_settings(AI_PROVIDER="none", META_PAGE_MAX_POSTS_PER_DAY=3)
class V7Tests(APITest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        call_command("seed_sources", verbosity=0)

    def post(self, i, **kw):
        return ScamPost.objects.create(
            source_name="Prothom Alo", source_type="news", source_platform="prothomalo", original_title=f"Fraud {i}",
            generated_title=f"Fraud ring posing as bKash agents {i}", ai_summary="Summary from the source.", original_url=f"https://x.test/{i}",
            canonical_url=f"https://x.test/{i}", content_fingerprint=f"fp{i}", published_at=timezone.now(), relevance=0.9,
            publication_status="published", publish_label="source", **kw)

    def test_official_pages_public_and_admin_managed(self):
        r = self.c.get("/api/v1/social-embeds/").json()
        self.assertIn("https://www.facebook.com/PCSW.PHQ", [e["url"] for e in r])
        a = self.as_(self.admin)
        self.assertEqual(a.post("/api/v1/admin/social-embeds/", {"platform": "facebook", "name": "Evil", "url": "https://evil.test/page"},
                                format="json").status_code, 400)  # only facebook.com URLs
        self.assertEqual(a.post("/api/v1/admin/social-embeds/", {"platform": "facebook", "name": "CID", "url": "https://www.facebook.com/cid.bangladesh"},
                                format="json").status_code, 201)
        self.assertEqual(self.as_(self.mod).get("/api/v1/admin/social-embeds/").status_code, 403)

    def test_facebook_share_off_without_page_token(self):
        self.post(1)
        with mock.patch("requests.post") as p:
            self.assertEqual(facebook.share_pending(), 0)
        p.assert_not_called()

    def test_facebook_share_to_own_page_with_daily_cap(self):
        for i in range(5):
            self.post(i)
        self.post(99, is_demo=True)          # demo items are never shared
        with mock.patch.dict("os.environ", PAGE), mock.patch("requests.post", return_value=Resp({"id": "123_456"})) as p:
            self.assertEqual(facebook.share_pending(), 2)   # at most 2 per run
            self.assertEqual(facebook.share_pending(), 1)   # cap of 3 per day reached
            self.assertEqual(facebook.share_pending(), 0)
        self.assertEqual(FacebookShare.objects.filter(error="").count(), 3)
        url, kw = p.call_args.args[0], p.call_args.kwargs
        self.assertEqual(url, "https://graph.facebook.com/v21.0/1234567890/feed")
        self.assertIn("/alerts/", kw["data"]["link"])
        self.assertIn("Never share your PIN or OTP", kw["data"]["message"])
        self.assertFalse(FacebookShare.objects.filter(post__is_demo=True).exists())

    def test_facebook_share_stops_on_bad_token(self):
        self.post(1), self.post(2)
        with mock.patch.dict("os.environ", PAGE), mock.patch("requests.post",
                                                             return_value=Resp({"error": {"message": "Invalid OAuth access token"}}, 400)) as p:
            self.assertEqual(facebook.share_pending(), 0)
        self.assertEqual(p.call_count, 1)
        self.assertIn("Invalid OAuth", FacebookShare.objects.get().error)

    def test_public_sources_feed_the_3d_network(self):
        self.post(1)
        data = self.c.get("/api/v1/sources/").json()
        row = next(r for r in data if r["platform_key"] == "prothomalo")
        for k in ["type", "label", "total_collected", "total_published", "interval_minutes", "latest", "kind", "status"]:
            self.assertIn(k, row)
        self.assertEqual(row["latest"][0]["title"], "Fraud ring posing as bKash agents 1")
        self.assertFalse(any("config" in r or "credentials" in r for r in data))  # nothing secret exposed
        self.assertTrue(SocialEmbed.objects.exists())
