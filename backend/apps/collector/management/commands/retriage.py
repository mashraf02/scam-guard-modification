"""Re-apply the publishing rules to items that are already live.

Used after changing the classifier or the publishing policy: anything that would no longer be published today is
moved back to 'held' so it goes to the review queue instead of the public feed. Nothing is deleted.
"""
from django.core.management.base import BaseCommand

from apps.classifier import engine
from apps.collector.pipeline import decide, policy
from apps.scams.models import PublishedContent, ScamPost


class Command(BaseCommand):
    help = "Re-check published items against the current rules and hold the ones that no longer qualify."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report what would change without writing.")
        parser.add_argument("--show", type=int, default=10, help="How many held titles to print (default 10).")

    def handle(self, *args, **options):
        pol = policy()
        dry = options["dry_run"]
        checked = held = 0
        held_titles = []
        for post in ScamPost.objects.filter(publication_status="published").select_related("connector").iterator():
            if post.connector is None:  # user submissions follow their own path
                continue
            checked += 1
            signals = engine.fraud_signal(f"{post.original_title} {post.original_description}")
            status, label, rule, _ = decide(post.connector, post.relevance, (post.attributes or {}).get("country", ""), pol, signals)
            if status == "published":
                continue
            held += 1
            held_titles.append(post.original_title[:80])
            if not dry:
                post.publication_status = "held"
                post.publish_label = ""
                post.save(update_fields=["publication_status", "publish_label"])
                PublishedContent.objects.filter(post=post).delete()
        self.stdout.write(f"{'Would hold' if dry else 'Held'} {held} of {checked} published items.")
        for title in held_titles[: options["show"]]:
            self.stdout.write(f"  - {title}")
