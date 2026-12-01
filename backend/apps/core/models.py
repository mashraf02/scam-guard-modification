import uuid

from django.db import models


class TimeStampedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class ContentStatus(models.TextChoices):
    """Shared lifecycle for reports and community posts (blueprint §8)."""

    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under review"
    COMMUNITY_REPORTED = "community_reported", "Community reported"
    VERIFIED = "verified", "Verified"
    DISPUTED = "disputed", "Disputed"
    REJECTED = "rejected", "Rejected"
    ARCHIVED = "archived", "Archived"


PUBLIC_STATUSES = (ContentStatus.COMMUNITY_REPORTED, ContentStatus.VERIFIED, ContentStatus.DISPUTED)
PENDING_STATUSES = (ContentStatus.SUBMITTED, ContentStatus.UNDER_REVIEW)


class ReviewStatus(models.TextChoices):
    """Lifecycle for automatically collected items (news, video, AI intelligence)."""

    PENDING = "pending", "Pending review"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class Channel(models.TextChoices):
    PHONE = "phone", "Phone call"
    SMS = "sms", "SMS"
    FACEBOOK = "facebook", "Facebook"
    MESSENGER = "messenger", "Messenger"
    WHATSAPP = "whatsapp", "WhatsApp / IMO"
    INSTAGRAM = "instagram", "Instagram"
    WEBSITE = "website", "Website"
    MARKETPLACE = "marketplace", "Marketplace / online shop"
    MFS = "mfs", "Mobile financial service app"
    EMAIL = "email", "Email"
    PHYSICAL = "physical", "Physical / offline"
    OTHER = "other", "Other"


DIVISIONS = [
    "Barishal", "Chattogram", "Dhaka", "Khulna", "Mymensingh", "Rajshahi", "Rangpur", "Sylhet",
]
