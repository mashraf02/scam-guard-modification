"""Upload validation: extension, declared MIME, file signature, size and (where possible) duration.

Malware scanning uses ClamAV (clamd INSTREAM) when CLAMAV_HOST is configured. Without it, files
are marked ``skipped`` and remain unpublished until a moderator approves the parent content.
"""
import hashlib
import json
import shutil
import socket
import struct
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from rest_framework.exceptions import ValidationError

KINDS = {
    "image": {
        "ext": {".jpg", ".jpeg", ".png", ".webp", ".gif"},
        "mime": {"image/jpeg", "image/png", "image/webp", "image/gif"},
    },
    "video": {"ext": {".mp4", ".webm", ".mov"}, "mime": {"video/mp4", "video/webm", "video/quicktime"}},
    "document": {"ext": {".pdf"}, "mime": {"application/pdf"}},
}


def _signature_kind(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff") or head.startswith(b"\x89PNG\r\n\x1a\n") or head[:6] in (b"GIF87a", b"GIF89a"):
        return "image"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image"
    if head[4:8] == b"ftyp":
        return "video"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "video"
    if head.startswith(b"%PDF-"):
        return "document"
    return None


@dataclass
class CheckedFile:
    kind: str
    mime: str
    size: int
    sha256: str
    duration: float | None


def _video_duration(f) -> float | None:
    if not shutil.which("ffprobe"):
        return None
    with tempfile.NamedTemporaryFile(suffix=".bin") as tmp:
        for chunk in f.chunks():
            tmp.write(chunk)
        tmp.flush()
        try:
            out = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", tmp.name],
                capture_output=True, text=True, timeout=20,
            )
            return float(json.loads(out.stdout)["format"]["duration"])
        except Exception:
            return None
        finally:
            f.seek(0)


def validate_upload(f, allowed=("image", "video")) -> CheckedFile:
    ext = Path(f.name).suffix.lower()
    mime = getattr(f, "content_type", "") or ""
    head = f.read(16)
    f.seek(0)
    sig = _signature_kind(head)
    kind = next((k for k in allowed if ext in KINDS[k]["ext"]), None)
    if not kind:
        raise ValidationError(f"{f.name}: file type not allowed.")
    if mime not in KINDS[kind]["mime"]:
        raise ValidationError(f"{f.name}: declared type {mime or 'unknown'} does not match the extension.")
    if sig != kind:
        raise ValidationError(f"{f.name}: file content does not match its type.")
    limit = settings.UPLOAD_LIMITS_MB[kind] * 1024 * 1024
    if f.size > limit:
        raise ValidationError(f"{f.name}: larger than {settings.UPLOAD_LIMITS_MB[kind]} MB.")
    duration = None
    if kind == "video":
        duration = _video_duration(f)
        if duration and duration > settings.VIDEO_MAX_SECONDS:
            raise ValidationError(f"{f.name}: videos must be {settings.VIDEO_MAX_SECONDS} seconds or shorter.")
    h = hashlib.sha256()
    for chunk in f.chunks():
        h.update(chunk)
    f.seek(0)
    return CheckedFile(kind=kind, mime=mime, size=f.size, sha256=h.hexdigest(), duration=duration)


def scan_file(path_or_file) -> str:
    """Return 'clean', 'infected', 'error' or 'skipped'."""
    if not settings.CLAMAV_HOST:
        return "skipped"
    try:
        with socket.create_connection((settings.CLAMAV_HOST, settings.CLAMAV_PORT), timeout=30) as s:
            s.sendall(b"zINSTREAM\0")
            fh = open(path_or_file, "rb") if isinstance(path_or_file, (str, Path)) else path_or_file
            try:
                for chunk in iter(lambda: fh.read(8192), b""):
                    s.sendall(struct.pack("!L", len(chunk)) + chunk)
            finally:
                if isinstance(path_or_file, (str, Path)):
                    fh.close()
            s.sendall(struct.pack("!L", 0))
            reply = s.recv(4096).decode(errors="ignore")
        return "infected" if "FOUND" in reply else "clean"
    except OSError:
        return "error"


def scan_field(fieldfile) -> str:
    """Scan a stored FileField regardless of storage backend."""
    with fieldfile.open("rb") as fh:
        return scan_file(fh)
