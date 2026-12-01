"""Clearly labelled demo content for local design work. Refuses to run outside DEBUG."""
import random
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.community.models import Post
from apps.core.models import ContentStatus, ReviewStatus
from apps.intelligence.models import ScamCategory, ScamIntelligence
from apps.news.models import NewsArticle
from apps.reports.models import ScamReport

TAG = "[Demo] "
REPORTS = [
    ("mfs-fraud", "mfs", "Caller posing as bKash support asked for my OTP",
     "Someone said my account would be closed unless I verified it. A code arrived and I read it out. Within minutes "
     "my balance was gone.", "Dhaka", 12000),
    ("facebook-hacking", "messenger", "Lost my account after a 'page will be disabled' message",
     "A message from 'Meta Support' linked to a login page. After I logged in, my email was changed and friends got "
     "money requests.", "Chattogram", 0),
    ("street-molom-party", "physical", "Offered a drink on a long-distance bus",
     "A friendly passenger offered coconut water. I woke up hours later without my phone or wallet.", "Dhaka", 25000),
    ("online-shopping", "marketplace", "Paid advance delivery charge, nothing arrived",
     "A Facebook page selling phones at half price asked for an advance. After payment, the page blocked me.", "Sylhet", 3500),
    ("job-recruitment", "facebook", "Overseas job offer with a processing fee",
     "An agent promised a factory job abroad and asked for a processing fee, then stopped answering.", "Khulna", 80000),
    ("mfs-fraud", "sms", "'Money sent by mistake' message followed by a call",
     "I got an SMS that looked like a deposit, then a call asking me to send it back. My real balance hadn't changed.",
     "Rajshahi", 0),
]


class Command(BaseCommand):
    help = "Create labelled demo users, reports, posts, news and intelligence (development only)."

    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DEBUG=True. Demo data must never appear as real statistics.")
        admin, _ = User.objects.get_or_create(username="admin", defaults={"email": "admin@scamguard.local",
                                                                          "is_staff": True, "is_superuser": True})
        admin.set_password("ChangeMe!2026")
        admin.email_verified = True
        admin.save()
        mod, _ = User.objects.get_or_create(username="moderator", defaults={"email": "mod@scamguard.local", "role": "moderator"})
        mod.set_password("ChangeMe!2026")
        mod.save()
        demo, _ = User.objects.get_or_create(username="demo_user", defaults={"email": "demo@scamguard.local",
                                                                             "display_name": "Demo user"})
        demo.set_password("ChangeMe!2026")
        demo.save()
        now = timezone.now()
        statuses = [ContentStatus.COMMUNITY_REPORTED, ContentStatus.VERIFIED, ContentStatus.UNDER_REVIEW,
                    ContentStatus.SUBMITTED, ContentStatus.COMMUNITY_REPORTED]
        for i in range(18):
            slug, ch, title, body, div, amt = REPORTS[i % len(REPORTS)]
            r = ScamReport.objects.create(
                reporter=demo, category=ScamCategory.objects.get(slug=slug), title=TAG + title, description=body,
                division=div, channel=ch, amount_lost=amt or None, consent_publish=True, consent_processing=True,
                status=statuses[i % len(statuses)], public_summary=body)
            ScamReport.objects.filter(pk=r.pk).update(created_at=now - timedelta(days=random.randint(0, 80)))
        for i, (slug, _, title, body, _, _) in enumerate(REPORTS[:4]):
            p = Post.objects.create(author=demo, kind="story" if i % 2 else "post",
                                    category=ScamCategory.objects.get(slug=slug), title=TAG + title, body=body,
                                    status=ContentStatus.COMMUNITY_REPORTED, published_at=now - timedelta(hours=i * 7),
                                    is_anonymous=i == 1, helpful_count=random.randint(0, 40))
        for i, (pub, title, slug) in enumerate([
                ("Demo Daily", "Police arrest gang accused of drugging bus passengers", "street-molom-party"),
                ("Demo Tribune", "Warning issued over fake mobile wallet support calls", "mfs-fraud"),
                ("Demo Times", "Fake overseas recruitment ring targets job seekers", "job-recruitment")]):
            NewsArticle.objects.get_or_create(url=f"https://example.com/demo-news-{i}", defaults=dict(
                publisher=pub, title=TAG + title, description="Demo excerpt for layout testing only.",
                published_at=now - timedelta(hours=i * 9), fingerprint=f"demo{i}", is_scam_related=True,
                category=ScamCategory.objects.get(slug=slug), review_status=ReviewStatus.APPROVED,
                ai_summary="Demo summary. Real summaries are generated only from the publisher's own excerpt."))
        ScamIntelligence.objects.get_or_create(title=TAG + "Wallet 'support' calls ask for OTPs", defaults=dict(
            summary="Demo intelligence record showing how reviewed, source-linked summaries appear.",
            category=ScamCategory.objects.get(slug="mfs-fraud"), source_type="editorial",
            warning_signs=["Requests for OTP or PIN"], prevention=["Call 16247 / 16167 yourself"],
            review_status=ReviewStatus.APPROVED, published_at=now))
        self.stdout.write(self.style.WARNING("Demo data created. Logins: admin / moderator / demo_user, password ChangeMe!2026"))
