import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import User

TMP = tempfile.mkdtemp()


def png(name="shot.png"):
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TMP + "/public", PRIVATE_MEDIA_ROOT=TMP + "/private",
                   STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage",
                                         "OPTIONS": {"location": TMP + "/public"}},
                             "private": {"BACKEND": "django.core.files.storage.FileSystemStorage",
                                         "OPTIONS": {"location": TMP + "/private", "base_url": None}},
                             "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}},
                   ANTHROPIC_API_KEY="", YOUTUBE_API_KEY="", CELERY_TASK_ALWAYS_EAGER=True,
                   CACHES={"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}})
class APITest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_scamguard", verbosity=0)
        cls.user = User.objects.create_user("alice", "alice@example.com", "Sup3r-secret!")
        cls.other = User.objects.create_user("bob", "bob@example.com", "Sup3r-secret!")
        cls.mod = User.objects.create_user("mod", "mod@example.com", "Sup3r-secret!", role="moderator")
        cls.admin = User.objects.create_user("root", "root@example.com", "Sup3r-secret!", role="admin")
        cls.analyst = User.objects.create_user("ana", "ana@example.com", "Sup3r-secret!", role="analyst")

    def setUp(self):
        self.c = APIClient()

    def as_(self, user):
        c = APIClient()
        if user:
            c.force_authenticate(user)
        return c

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def report_payload(self, **kw):
        data = {"category": "mfs-fraud", "title": "Fake bKash call", "channel": "phone",
                "description": "Caller asked for OTP. My number 01712345678 was used.", "consent_processing": True,
                "consent_publish": True, "indicator": "01899999999", "division": "Dhaka"}
        data.update(kw)
        return data
