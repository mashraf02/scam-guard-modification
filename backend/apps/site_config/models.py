from django.conf import settings
from django.db import models

MIDNIGHT_TOKENS = {
    "mode": "dark",
    "background": "#0B1120",
    "surface": "#111B2C",
    "surface_2": "#172437",
    "border": "#22314A",
    "primary": "#B8FF65",
    "secondary": "#69D6B0",
    "text": "#F5F7FA",
    "text_muted": "#A6B2C5",
    "danger": "#FF626D",
    "warning": "#FFBF69",
    "font": "geist",
    "radius": "md",
    "density": "compact",
}
LIGHT_TOKENS = {
    **MIDNIGHT_TOKENS,
    "mode": "light", "background": "#F4F7FB", "surface": "#FFFFFF", "surface_2": "#EEF2F8", "border": "#D8E0EB",
    "primary": "#3F7D0C", "secondary": "#0F7A5E", "text": "#0B1120", "text_muted": "#4A5872",
    "danger": "#C9303B", "warning": "#9A5B00",
}
# Default since v4: light neutral canvas, violet + pink accents, expressive display type.
WAVE_TOKENS = {
    "mode": "light", "background": "#F7F5FB", "surface": "#FFFFFF", "surface_2": "#F0ECF8", "border": "#E2DCEF",
    "primary": "#6A3DE8", "secondary": "#C42A6F", "text": "#160F2E", "text_muted": "#5D5675",
    "danger": "#C8283F", "warning": "#9A5200", "font": "wave", "radius": "lg", "density": "compact",
}
DEFAULT_TOKENS = WAVE_TOKENS
PRESETS = {"wave": WAVE_TOKENS, "dark": MIDNIGHT_TOKENS, "light": LIGHT_TOKENS}
COLOR_TOKENS = ["background", "surface", "surface_2", "border", "primary", "secondary", "text", "text_muted",
                "danger", "warning"]
CHOICE_TOKENS = {
    "mode": ["dark", "light"],
    "font": ["wave", "geist", "manrope", "inter", "editorial"],
    "radius": ["sm", "md", "lg"],
    "density": ["compact", "comfortable"],
}


class ThemeConfiguration(models.Model):
    STATUS = [("draft", "Draft"), ("published", "Published"), ("archived", "Archived")]
    version = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=60, default="Untitled theme")
    status = models.CharField(max_length=10, choices=STATUS, default="draft", db_index=True)
    tokens = models.JSONField(default=dict)
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-version"]

    def save(self, *args, **kwargs):
        if not self.version:
            last = ThemeConfiguration.objects.order_by("-version").first()
            self.version = (last.version + 1) if last else 1
        super().save(*args, **kwargs)

    @classmethod
    def current_tokens(cls):
        live = cls.objects.filter(status="published").first()
        return {**DEFAULT_TOKENS, **(live.tokens if live else {})}


SECTION_KEYS = [
    ("hero", "Hero and search"),
    ("sources_marquee", "Sources being watched"),
    ("story", "Story: how ScamGuard keeps you safe"),
    ("how_it_works", "Watch, understand, warn"),
    ("source_network", "Live source network (3D)"),
    ("quick_stats", "Quick statistics"),
    ("latest_alerts", "Latest collected scam alerts"),
    ("trending_categories", "Trending scam categories"),
    ("ai_detected", "Recently detected by AI"),
    ("news", "Traditional news"),
    ("videos", "YouTube news videos"),
    ("social", "Social media scam feed"),
    ("source_wise", "Content by source"),
    ("most_reported", "Most reported scam types"),
    ("suspicious_urls", "Recent suspicious URLs"),
    ("recent_reports", "Recent community reports"),
    ("victim_stories", "Featured victim stories"),
    ("guides", "Bangladesh scam awareness"),
    ("recovery", "Account recovery"),
    ("assistant", "CyberAid assistant"),
    ("final_cta", "Closing call to action"),
]


class HomepageSection(models.Model):
    """Draft homepage configuration; the public site reads the published snapshot in SiteSettings."""

    key = models.CharField(max_length=30, choices=SECTION_KEYS, unique=True)
    title = models.CharField(max_length=80)
    description = models.CharField(max_length=200, blank=True)
    is_enabled = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)
    config = models.JSONField(default=dict, blank=True, help_text="e.g. {\"featured_ids\": [...], \"limit\": 6}")

    class Meta:
        ordering = ["order"]

    def as_dict(self):
        return {"key": self.key, "title": self.title, "description": self.description,
                "is_enabled": self.is_enabled, "order": self.order, "config": self.config}


class SiteSettings(models.Model):
    site_name = models.CharField(max_length=40, default="ScamGuard")
    tagline = models.CharField(max_length=120, default="See the scam. Understand the trick. Protect the next person.")
    contact_email = models.EmailField(default="hello@scamguard.local")
    footer_note = models.CharField(max_length=300, blank=True,
                                   default="ScamGuard provides awareness and guidance. It is not a bank, the police or a court.")
    auto_publish_posts = models.BooleanField(default=False, help_text="Publish community posts without review")
    stats_disclosure = models.CharField(
        max_length=300,
        default="Figures come from reports submitted to ScamGuard. Losses are self-reported unless marked confirmed.",
    )
    homepage_published = models.JSONField(default=list, blank=True)
    homepage_published_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Site settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]
