"""Time-limited signed URLs for private files (evidence, unpublished post media)."""
from django.conf import settings
from django.core import signing
from django.http import FileResponse, Http404
from django.urls import reverse

SALT = "scamguard.private-file"


def signed_url(request, kind: str, pk) -> str:
    """kind is 'evidence' or 'postmedia'. Caller must have checked permission already."""
    from apps.community.models import PostMedia
    from apps.reports.models import Evidence

    obj = {"evidence": Evidence, "postmedia": PostMedia}[kind].objects.get(pk=pk)
    if settings.USE_S3:  # S3 private bucket issues its own pre-signed, expiring URL
        return obj.file.url
    token = signing.dumps({"k": kind, "id": str(pk)}, salt=SALT)
    return request.build_absolute_uri(reverse("private-file") + f"?t={token}")


def download(request):
    from apps.community.models import PostMedia
    from apps.reports.models import Evidence

    try:
        data = signing.loads(request.GET.get("t", ""), salt=SALT, max_age=settings.EVIDENCE_URL_TTL_SECONDS)
    except signing.BadSignature:
        raise Http404("Link expired or invalid.")
    model = {"evidence": Evidence, "postmedia": PostMedia}.get(data.get("k"))
    obj = model.objects.filter(pk=data.get("id")).first() if model else None
    if not obj:
        raise Http404("File not found.")
    if obj.scan_status == "infected":
        raise Http404("File quarantined.")
    resp = FileResponse(obj.file.open("rb"), content_type=obj.mime)
    resp["Content-Disposition"] = "inline"
    resp["Cache-Control"] = "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp
