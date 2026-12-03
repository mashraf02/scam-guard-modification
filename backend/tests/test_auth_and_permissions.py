import re

from django.core import mail

from apps.accounts.models import User

from .base import APITest


class AuthTests(APITest):
    def test_register_sets_refresh_cookie_and_sends_verification(self):
        r = self.c.post("/api/v1/auth/register/", {"username": "newbie", "email": "N@Example.com",
                                                   "password": "Another-g00d-pass", "role": "admin"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertIn("access", r.data)
        self.assertTrue(r.cookies["sg_refresh"]["httponly"])
        self.assertEqual(r.data["user"]["email"], "n@example.com")
        self.assertEqual(r.data["user"]["role"], "user")
        self.assertEqual(len(mail.outbox), 1)

    def test_admin_can_create_moderator_and_analyst_accounts(self):
        admin = User.objects.create_superuser("site-admin", "site-admin@example.com", "Admin-pass-123!")
        self.c.force_login(admin)

        response = self.c.get("/django-admin/accounts/user/")
        self.assertEqual(response.status_code, 200)

        for role in ("moderator", "analyst"):
            username = f"new-{role}"
            response = self.c.post("/django-admin/accounts/user/add/", {
                "username": username,
                "email": f"{username}@example.com",
                "role": role,
                "password1": "Create-account-123!",
                "password2": "Create-account-123!",
            })

            self.assertEqual(response.status_code, 302)
            created = User.objects.get(username=username)
            self.assertEqual(created.role, role)
            self.assertTrue(created.check_password("Create-account-123!"))

    def test_weak_password_rejected(self):
        r = self.c.post("/api/v1/auth/register/", {"username": "x1", "email": "x1@e.com", "password": "password"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("error", r.data)

    def test_login_with_email_refresh_rotation_and_logout(self):
        r = self.c.post("/api/v1/auth/login/", {"login": "alice@example.com", "password": "Sup3r-secret!"}, format="json")
        self.assertEqual(r.status_code, 200)
        old = r.cookies["sg_refresh"].value
        r2 = self.c.post("/api/v1/auth/refresh/")
        self.assertEqual(r2.status_code, 200)
        self.assertNotEqual(r2.cookies["sg_refresh"].value, old)
        self.c.cookies["sg_refresh"] = old  # replay of a rotated token must fail
        self.assertEqual(self.c.post("/api/v1/auth/refresh/").status_code, 401)

    def test_wrong_password(self):
        r = self.c.post("/api/v1/auth/login/", {"login": "alice", "password": "nope"}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_password_reset_flow(self):
        self.c.post("/api/v1/auth/password-reset/", {"email": "alice@example.com"}, format="json")
        link = re.search(r"uid=([^&]+)&token=(\S+)", mail.outbox[-1].body)
        r = self.c.post("/api/v1/auth/password-reset/confirm/", {"uid": link.group(1), "token": link.group(2),
                                                                  "password": "Brand-new-pass-77"}, format="json")
        self.assertEqual(r.status_code, 200)
        r = self.c.post("/api/v1/auth/login/", {"login": "alice", "password": "Brand-new-pass-77"}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_reset_for_unknown_email_looks_identical(self):
        r = self.c.post("/api/v1/auth/password-reset/", {"email": "ghost@example.com"}, format="json")
        self.assertEqual(r.data, {"sent": True})
        self.assertEqual(len(mail.outbox), 0)

    def test_me_requires_auth(self):
        self.assertEqual(self.c.get("/api/v1/users/me/").status_code, 401)
        r = self.as_(self.user).patch("/api/v1/users/me/", {"display_name": "Alice", "role": "admin"}, format="json")
        self.assertEqual(r.data["display_name"], "Alice")
        self.assertEqual(r.data["role"], "user")  # role is read-only


class PermissionTests(APITest):
    ADMIN_ONLY = ["/api/v1/admin/jobs/", "/api/v1/site-config/themes/", "/api/v1/admin/audit/",
                  "/api/v1/site-config/homepage/", "/api/v1/admin/integrations/status/", "/api/v1/admin/news-sources/"]

    def test_admin_endpoints_block_users_and_moderators(self):
        for url in self.ADMIN_ONLY:
            self.assertEqual(self.as_(self.user).get(url).status_code, 403, url)
            self.assertEqual(self.as_(self.mod).get(url).status_code, 403, url)
            self.assertEqual(self.as_(self.admin).get(url).status_code, 200, url)

    def test_moderation_queue_requires_moderator(self):
        self.assertEqual(self.as_(self.user).get("/api/v1/admin/moderation/queue/").status_code, 403)
        self.assertEqual(self.as_(self.mod).get("/api/v1/admin/moderation/queue/").status_code, 200)

    def test_csv_export_for_analyst_only(self):
        self.assertEqual(self.as_(self.user).get("/api/v1/statistics/export.csv").status_code, 403)
        r = self.as_(self.analyst).get("/api/v1/statistics/export.csv")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"date,category"))
