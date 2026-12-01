"""Credential lookup: environment variable first, then the encrypted admin-entered value. Never logged."""
import os

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _fernet() -> Fernet:
    key = settings.CREDENTIALS_ENCRYPTION_KEY
    if not key:
        raise ImproperlyConfigured(
            "Set CREDENTIALS_ENCRYPTION_KEY to store API keys from the admin, or put keys in environment variables."
        )
    return Fernet(key.encode() if isinstance(key, str) else key)


def can_store() -> bool:
    return bool(settings.CREDENTIALS_ENCRYPTION_KEY)


def set_credential(name: str, value: str, user=None):
    from .models import Credential

    token = _fernet().encrypt(value.strip().encode())
    Credential.objects.update_or_create(name=name, defaults={"encrypted_value": token, "updated_by": user})


def delete_credential(name: str):
    from .models import Credential

    Credential.objects.filter(name=name).delete()


def get_credential(name: str) -> str:
    if os.getenv(name):
        return os.getenv(name, "")
    from .models import Credential

    row = Credential.objects.filter(name=name).first()
    if not row or not settings.CREDENTIALS_ENCRYPTION_KEY:
        return ""
    try:
        return _fernet().decrypt(bytes(row.encrypted_value)).decode()
    except InvalidToken:
        return ""


def credential_source(name: str) -> str:
    """'env', 'admin' or '' (missing). Used for the admin status view — never returns the value."""
    if os.getenv(name):
        return "env"
    from .models import Credential

    return "admin" if Credential.objects.filter(name=name).exists() and get_credential(name) else ""
