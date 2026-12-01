from django.core.management.base import BaseCommand

from apps.classifier import engine


class Command(BaseCommand):
    help = "Train the Bangla/English scam classifier from the seed corpus plus admin corrections"

    def handle(self, *args, **opts):
        b = engine.train(save=True)
        self.stdout.write(self.style.SUCCESS(f"Model {b.version} trained: {b.metrics}"))
