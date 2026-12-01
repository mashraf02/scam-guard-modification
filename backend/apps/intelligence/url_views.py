"""Suspicious website list (from threat feeds) and the 'Check a suspicious URL' tool."""
import hashlib
from urllib.parse import urlparse

import requests
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, viewsets
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from apps.ai_assistant.analyzer import url_signals
from apps.collector.connectors.apis import VirusTotalLookup
from apps.sources.credentials import get_credential

from .models import SuspiciousURL


class SuspiciousURLSerializer(serializers.ModelSerializer):
    defanged = serializers.CharField(read_only=True)

    class Meta:
        model = SuspiciousURL
        fields = ["id", "defanged", "domain", "threat_type", "target_brand", "bangladesh_related", "sources",
                  "first_seen", "last_seen", "is_online"]


class SuspiciousURLViewSet(viewsets.ReadOnlyModelViewSet):
    """Published, Bangladesh-related URLs listed by threat feeds. Shown defanged so they can't be clicked."""

    serializer_class = SuspiciousURLSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = SuspiciousURL.objects.filter(is_published=True, bangladesh_related=True)
        if t := self.request.query_params.get("threat_type"):
            qs = qs.filter(threat_type=t)
        if b := self.request.query_params.get("brand"):
            qs = qs.filter(target_brand__iexact=b)
        if q := self.request.query_params.get("q"):
            qs = qs.filter(domain__icontains=q.strip().lower())
        return qs.order_by("-first_seen")


class CheckThrottle(AnonRateThrottle):
    rate = "20/hour"


def _safe_browsing(url):
    key = get_credential("GOOGLE_SAFE_BROWSING_KEY")
    if not key:
        return {"service": "Google Safe Browsing", "status": "not_configured"}
    try:
        r = requests.post(f"https://safebrowsing.googleapis.com/v4/threatMatches:find?key={key}", timeout=10, json={
            "client": {"clientId": "scamguard", "clientVersion": "1.0"},
            "threatInfo": {"threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE"], "platformTypes": ["ANY_PLATFORM"],
                           "threatEntryTypes": ["URL"], "threatEntries": [{"url": url}]}})
        r.raise_for_status()
        matches = r.json().get("matches", [])
        return {"service": "Google Safe Browsing", "status": "flagged" if matches else "clean",
                "detail": sorted({m["threatType"] for m in matches})}
    except Exception as exc:
        return {"service": "Google Safe Browsing", "status": "error", "detail": str(exc)[:120]}


def _budget(name: str, per_minute: int, per_day: int) -> bool:
    """Shared (Redis) request budget so a free API key is never pushed past its published limits."""
    from django.core.cache import cache

    now = timezone.now()
    mk, dk = f"sg:budget:{name}:m:{now:%Y%m%d%H%M}", f"sg:budget:{name}:d:{now:%Y%m%d}"
    cache.add(mk, 0, 120)
    cache.add(dk, 0, 90000)
    if (cache.get(mk) or 0) >= per_minute or (cache.get(dk) or 0) >= per_day:
        return False
    try:
        cache.incr(mk)
        cache.incr(dk)
    except ValueError:
        pass
    return True


def _virustotal(url):
    key = get_credential("VIRUSTOTAL_API_KEY")
    if not key:
        return {"service": "VirusTotal", "status": "not_configured"}
    if not _budget("virustotal", 4, 480):
        return {"service": "VirusTotal", "status": "unknown", "detail": "Free daily/minute limit reached; try again shortly"}
    try:
        r = requests.get(f"https://www.virustotal.com/api/v3/urls/{VirusTotalLookup.url_id(url)}",
                         headers={"x-apikey": key}, timeout=10)
        if r.status_code == 404:
            return {"service": "VirusTotal", "status": "unknown", "detail": "Not previously scanned"}
        r.raise_for_status()
        st = r.json()["data"]["attributes"]["last_analysis_stats"]
        bad = st.get("malicious", 0) + st.get("suspicious", 0)
        return {"service": "VirusTotal", "status": "flagged" if bad else "clean", "detail": st}
    except Exception as exc:
        return {"service": "VirusTotal", "status": "error", "detail": str(exc)[:120]}


@extend_schema(request=inline_serializer("CheckURLIn", {"url": serializers.CharField()}),
               responses=inline_serializer("CheckURLOut", {"verdict": serializers.CharField()}))
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([CheckThrottle])
def check_url(request):
    raw = (request.data.get("url") or "").strip()[:1500]
    if not raw:
        return Response({"detail": "Enter a link to check."}, status=400)
    url = raw if "://" in raw else "http://" + raw
    host = (urlparse(url).hostname or "").lower()
    known = SuspiciousURL.objects.filter(url__in=[raw, url, url.rstrip("/")]).first()
    same_domain = SuspiciousURL.objects.filter(domain=host).exclude(pk=getattr(known, "pk", None)).count() if host else 0
    from django.core.cache import cache

    ck = f"sg:urlcheck:{hashlib.sha256(url.encode()).hexdigest()}"
    services = cache.get(ck)
    if services is None:
        services = [_safe_browsing(url) if _budget("safebrowsing", 60, 9000) else
                    {"service": "Google Safe Browsing", "status": "unknown", "detail": "Limit reached"}, _virustotal(url)]
        if all(s["status"] in ("clean", "flagged", "not_configured") for s in services):
            cache.set(ck, services, 3600)  # same link checked again within an hour: no extra API calls
    signals = url_signals(url)
    score = sum(s["weight"] for s in signals) + (60 if known else 0) + (25 if same_domain else 0) + \
        sum(50 for s in services if s["status"] == "flagged")
    verdict = "dangerous" if known or any(s["status"] == "flagged" for s in services) else \
        "suspicious" if score >= 30 else "no_known_threats"
    return Response({
        "url": url, "domain": host, "verdict": verdict, "score": min(score, 100), "checked_at": timezone.now(),
        "listed": SuspiciousURLSerializer(known).data if known else None, "same_domain_listed": same_domain,
        "signals": signals, "services": services,
        "note": "“No known threats” is not a guarantee. New scam sites appear every day: never share OTP, PIN or passwords.",
    })
