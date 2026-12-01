"""Demo items for local development ONLY. Every item has is_demo=True, a [DEMO] title prefix, an example.org URL,
and the site shows a 'Demo data' badge. Remove with --clear. Never run in production."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.intelligence.models import ScamCategory
from apps.scams.models import PublishedContent, ScamPost

DEMO = [
    ("bkash-scam", "news", "caller posing as bKash agent asks for OTP", "bn"),
    ("job-recruitment", "news", "fake recruitment circular charges application fee", "en"),
    ("courier-scam", "social", "SMS says parcel is held until a fee is paid", "en"),
    ("investment", "video", "app promising daily profit stops withdrawals", "bn"),
    ("phishing", "government", "look-alike bank login page reported", "en"),
    ("facebook-marketplace", "social", "seller demands advance payment, then blocks buyer", "en"),
]


class Command(BaseCommand):
    help = "Create clearly-labelled demo feed items for UI development"

    def add_arguments(self, p):
        p.add_argument("--clear", action="store_true")

    def handle(self, *args, clear=False, **opts):
        if not settings.DEBUG and not clear:
            raise CommandError("Demo data is only allowed with DEBUG=True.")
        ScamPost.objects.filter(is_demo=True).delete()
        if clear:
            return
        now = timezone.now()
        for i, (slug, st, title, lang) in enumerate(DEMO):
            p = ScamPost.objects.create(
                source_name="ScamGuard demo data", source_type=st, source_platform="demo", original_title=f"[DEMO] {title}",
                generated_title=f"[DEMO] {title}", ai_summary="This is sample data for testing the interface. It is not a real incident.",
                summary_method="demo", original_url=f"https://example.org/scamguard-demo/{i}", canonical_url=f"https://example.org/scamguard-demo/{i}",
                content_fingerprint=f"demo{i}", published_at=now - timezone.timedelta(hours=i * 3),
                category=ScamCategory.objects.filter(slug=slug).first(), language=lang, relevance=0.9, confidence=0.7,
                attributes={"country": "Bangladesh", "platform": [], "method": [], "warning_signs": []},
                publication_status="published", publish_label="ai_detected" if i % 2 else "source", is_demo=True)
            PublishedContent.objects.create(post=p, rule="manual", label=p.publish_label)
        if opts["verbosity"]:
            self.stdout.write(self.style.WARNING(f"{len(DEMO)} DEMO items created (is_demo=True). Remove with --clear."))
