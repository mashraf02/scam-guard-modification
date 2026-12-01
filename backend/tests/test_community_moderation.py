from apps.community.models import Post
from apps.reports.models import ScamReport

from .base import APITest, png


class CommunityTests(APITest):
    def create_post(self, user=None, **kw):
        data = {"kind": "post", "category": "mfs-fraud", "body": "Call me on 01712345678 if this happened to you",
                "uploads": [png()]}
        data.update(kw)
        return self.as_(user or self.user).post("/api/v1/posts/", data, format="multipart")

    def test_post_waits_for_review_and_media_stays_private(self):
        r = self.create_post()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["status"], "under_review")
        self.assertTrue(r.data["media"][0]["pending"])  # author sees a signed private link
        self.assertEqual(self.c.get("/api/v1/posts/").data["count"], 0)
        self.assertEqual(self.c.get(f"/api/v1/posts/{r.data['id']}/").status_code, 404)

    def test_approval_publishes_and_redacts(self):
        pid = self.create_post().data["id"]
        self.as_(self.mod).post(f"/api/v1/admin/moderation/post/{pid}/", {"action": "approve"}, format="json")
        item = self.c.get("/api/v1/posts/").data["results"][0]
        self.assertNotIn("01712345678", item["body"])
        self.assertFalse(item["media"][0]["pending"])
        self.assertNotIn("pii_flags", item)

    def test_story_requires_title(self):
        self.assertEqual(self.create_post(kind="story").status_code, 400)

    def test_only_owner_or_moderator_can_edit(self):
        pid = self.create_post().data["id"]
        self.as_(self.mod).post(f"/api/v1/admin/moderation/post/{pid}/", {"action": "approve"}, format="json")
        self.assertEqual(self.as_(self.other).patch(f"/api/v1/posts/{pid}/", {"body": "hijack"}, format="json").status_code, 403)
        r = self.as_(self.user).patch(f"/api/v1/posts/{pid}/", {"body": "edited"}, format="json")
        self.assertEqual(r.data["status"], "under_review")  # edits re-enter review

    def test_helpful_save_comment_flag(self):
        pid = self.create_post().data["id"]
        self.as_(self.mod).post(f"/api/v1/admin/moderation/post/{pid}/", {"action": "approve"}, format="json")
        c = self.as_(self.other)
        self.assertEqual(c.post(f"/api/v1/posts/{pid}/helpful/").data["helpful_count"], 1)
        self.assertEqual(c.post(f"/api/v1/posts/{pid}/helpful/").data["helpful_count"], 0)
        self.assertTrue(c.post(f"/api/v1/posts/{pid}/save/").data["is_saved"])
        self.assertEqual(c.get("/api/v1/posts/saved/").data["count"], 1)
        self.assertEqual(c.post(f"/api/v1/posts/{pid}/comments/", {"body": "Same here"}, format="json").status_code, 201)
        self.assertEqual(self.as_(self.user).get("/api/v1/notifications/unread/").data["count"], 2)  # approval + reply
        self.assertEqual(c.post(f"/api/v1/posts/{pid}/flag/", {"reason": "private_info"}, format="json").status_code, 201)
        q = self.as_(self.mod).get("/api/v1/admin/moderation/queue/?type=flags").data
        self.assertEqual(len(q), 1)
        self.as_(self.mod).post(f"/api/v1/admin/moderation/flag/{q[0]['id']}/", {"action": "hide_target"}, format="json")
        self.assertEqual(Post.objects.get(pk=pid).status, "archived")


class IncidentAndStatsTests(APITest):
    def test_duplicates_grouped_into_one_incident(self):
        ids = [self.as_(self.user).post("/api/v1/reports/", self.report_payload(amount_lost="1000"), format="multipart").data["id"]
               for _ in range(3)]
        m = self.as_(self.mod)
        m.post(f"/api/v1/admin/moderation/report/{ids[0]}/", {"action": "link_incident", "incident": "new"}, format="json")
        code = ScamReport.objects.get(pk=ids[0]).incident.code
        m.post(f"/api/v1/admin/moderation/report/{ids[1]}/", {"action": "link_incident", "incident": code}, format="json")
        sim = m.get(f"/api/v1/reports/{ids[2]}/similar/").data
        self.assertGreaterEqual(len(sim), 2)
        m.post(f"/api/v1/admin/moderation/report/{ids[0]}/", {"action": "verify", "confirmed_loss": "800"}, format="json")
        s = self.c.get("/api/v1/statistics/?period=all").data["metrics"]
        self.assertEqual(s["total_submissions"], 3)
        self.assertEqual(s["distinct_incidents"], 2)
        self.assertEqual(s["duplicate_linked"], 1)
        self.assertEqual(s["verified_incidents"], 1)
        self.assertEqual(s["reported_loss"], 3000.0)
        self.assertEqual(s["confirmed_loss"], 800.0)

    def test_small_location_groups_are_suppressed(self):
        for div in ["Dhaka", "Dhaka", "Dhaka", "Sylhet"]:
            self.as_(self.user).post("/api/v1/reports/", self.report_payload(division=div), format="multipart")
        rows = {r["division"]: r["count"] for r in self.c.get("/api/v1/statistics/?period=all").data["by_division"]}
        self.assertEqual(rows["Dhaka"], 3)
        self.assertNotIn("Sylhet", rows)
        self.assertEqual(rows["Other or not shared"], 1)

    def test_empty_database_gives_zeros_not_fake_numbers(self):
        s = self.c.get("/api/v1/statistics/?period=7d").data
        self.assertTrue(all(v == 0 for v in s["metrics"].values()))
        self.assertIn("reported_loss", s["definitions"])
        self.assertEqual(self.c.get("/api/v1/statistics/trends/?granularity=week").data, [])
