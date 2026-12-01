from django.core.files.uploadedfile import SimpleUploadedFile

from apps.reports.models import Evidence, ScamReport

from .base import APITest, png


class ReportTests(APITest):
    def submit(self, client, **kw):
        return client.post("/api/v1/reports/", self.report_payload(**kw), format="multipart")

    def test_guest_must_leave_email(self):
        r = self.submit(self.c)
        self.assertEqual(r.status_code, 400)
        r = self.submit(self.c, guest_email="g@example.com")
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["code"].startswith("R-"))

    def test_consent_and_honeypot(self):
        self.assertEqual(self.submit(self.as_(self.user), consent_processing=False).status_code, 400)
        self.assertEqual(self.submit(self.as_(self.user), website="spam.example").status_code, 400)

    def test_public_list_hides_private_fields_and_pending_reports(self):
        rid = self.submit(self.as_(self.user)).data["id"]
        self.assertEqual(self.c.get("/api/v1/reports/").data["count"], 0)  # submitted, not public yet
        self.as_(self.mod).post(f"/api/v1/admin/moderation/report/{rid}/", {"action": "approve"}, format="json")
        rows = self.c.get("/api/v1/reports/").data["results"]
        self.assertEqual(len(rows), 1)
        self.assertNotIn("indicator", rows[0])
        self.assertNotIn("evidence", rows[0])
        self.assertNotIn("01712345678", rows[0]["summary"])
        self.assertEqual(rows[0]["reporter_name"], "Anonymous")

    def test_unconsented_report_never_public(self):
        rid = self.submit(self.as_(self.user), consent_publish=False).data["id"]
        self.as_(self.mod).post(f"/api/v1/admin/moderation/report/{rid}/", {"action": "verify"}, format="json")
        self.assertEqual(self.c.get("/api/v1/reports/").data["count"], 0)
        self.assertEqual(self.as_(self.other).get(f"/api/v1/reports/{rid}/").status_code, 404)

    def test_evidence_access_is_owner_or_moderator_and_signed(self):
        rid = self.as_(self.user).post("/api/v1/reports/", {**self.report_payload(), "uploads": [png()]},
                                       format="multipart").data["id"]
        ev = Evidence.objects.get(report_id=rid)
        url = f"/api/v1/reports/{rid}/evidence/{ev.pk}/url/"
        self.assertEqual(self.as_(self.other).get(url).status_code, 403)
        signed = self.as_(self.user).get(url).data["url"]
        self.assertEqual(self.c.get(signed.replace("http://testserver", "")).status_code, 200)
        self.assertEqual(self.c.get("/api/v1/files/?t=forged").status_code, 404)
        self.assertEqual(self.as_(self.mod).get(url).status_code, 200)

    def test_owner_sees_history_and_guest_can_track(self):
        d = self.submit(self.c, guest_email="g@example.com").data
        r = self.c.get(f"/api/v1/reports/track/?code={d['code']}&email=g@example.com")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["history"][0]["to_status"], "submitted")
        self.assertEqual(self.c.get(f"/api/v1/reports/track/?code={d['code']}&email=x@example.com").status_code, 404)

    def test_status_change_notifies_reporter(self):
        rid = self.submit(self.as_(self.user)).data["id"]
        self.as_(self.mod).post(f"/api/v1/admin/moderation/report/{rid}/", {"action": "reject", "note": "Missing details"},
                                format="json")
        n = self.as_(self.user).get("/api/v1/notifications/").data["results"]
        self.assertIn("Rejected", n[0]["title"])


class UploadValidationTests(APITest):
    def test_fake_image_rejected(self):
        bad = SimpleUploadedFile("x.png", b"MZ\x90\x00 not really a png", content_type="image/png")
        r = self.as_(self.user).post("/api/v1/reports/", {**self.report_payload(), "uploads": [bad]}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertIn("does not match", r.data["error"]["message"])

    def test_disallowed_extension_rejected(self):
        exe = SimpleUploadedFile("x.exe", b"MZ\x90\x00", content_type="application/octet-stream")
        r = self.as_(self.user).post("/api/v1/reports/", {**self.report_payload(), "uploads": [exe]}, format="multipart")
        self.assertEqual(r.status_code, 400)

    def test_oversize_rejected(self):
        with self.settings(UPLOAD_LIMITS_MB={"image": 0, "video": 0, "document": 0}):
            r = self.as_(self.user).post("/api/v1/reports/", {**self.report_payload(), "uploads": [png()]}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(ScamReport.objects.count(), 0)
