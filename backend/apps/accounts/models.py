import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    USER = "user", "Registered user"
    MODERATOR = "moderator", "Moderator"
    ANALYST = "analyst", "Research / analyst"
    ADMIN = "admin", "Administrator"


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.USER, db_index=True)
    email_verified = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False)
    # Profile
    display_name = models.CharField(max_length=60, blank=True)
    bio = models.CharField(max_length=280, blank=True)
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    division = models.CharField(max_length=30, blank=True)
    # Preferences
    email_notifications = models.BooleanField(default=True)

    REQUIRED_FIELDS = ["email"]

    @property
    def public_name(self):
        return self.display_name or self.username

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = Role.ADMIN
        super().save(*args, **kwargs)
