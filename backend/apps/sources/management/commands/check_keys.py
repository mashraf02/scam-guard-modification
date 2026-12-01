"""Verify every configured API key with one cheap request each. Never prints the keys.

  python manage.py check_keys
"""
import requests
from django.core.management.base import BaseCommand

from apps.sources.credentials import credential_source, get_credential

UA = {"User-Agent": "ScamGuardBot/1.0 (key check)"}


def youtube(k):
    r = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "id", "id": "jNQXAC9IVRw", "key": k}, timeout=15, headers=UA)
    return r.ok and bool(r.json().get("items")), f"HTTP {r.status_code}" + ("" if r.ok else f" {r.json().get('error', {}).get('message', '')[:120]}")


def urlhaus(k):
    r = requests.get("https://urlhaus-api.abuse.ch/v1/urls/recent/limit/1/", headers={**UA, "Auth-Key": k}, timeout=20)
    return r.ok and r.json().get("query_status") == "ok", f"HTTP {r.status_code} {r.text[:80] if not r.ok else ''}"


def safe_browsing(k):
    test = "http://malware.testing.google.test/testing/malware/"  # Google's official test URL
    r = requests.post(f"https://safebrowsing.googleapis.com/v4/threatMatches:find?key={k}", timeout=15, headers=UA, json={
        "client": {"clientId": "scamguard", "clientVersion": "1.0"},
        "threatInfo": {"threatTypes": ["MALWARE"], "platformTypes": ["ANY_PLATFORM"], "threatEntryTypes": ["URL"], "threatEntries": [{"url": test}]}})
    return r.ok and bool(r.json().get("matches")), f"HTTP {r.status_code}" + ("" if r.ok else f" {r.text[:120]}")


def virustotal(k):
    r = requests.get("https://www.virustotal.com/api/v3/domains/example.com", headers={**UA, "x-apikey": k}, timeout=15)
    return r.ok, f"HTTP {r.status_code}"


CHECKS = [("YOUTUBE_API_KEY", "YouTube Data API v3", youtube), ("URLHAUS_AUTH_KEY", "abuse.ch (URLhaus + ThreatFox)", urlhaus),
          ("GOOGLE_SAFE_BROWSING_KEY", "Google Safe Browsing", safe_browsing), ("VIRUSTOTAL_API_KEY", "VirusTotal", virustotal)]


class Command(BaseCommand):
    help = "Test each configured API key with one cheap request"

    def handle(self, *args, **opts):
        for name, label, fn in CHECKS:
            key = get_credential(name)
            if not key:
                self.stdout.write(f"  -   {label:34} not set")
                continue
            try:
                ok, detail = fn(key)
            except Exception as exc:
                ok, detail = False, f"{type(exc).__name__}: {str(exc)[:100]}"
            mark = self.style.SUCCESS(" OK ") if ok else self.style.ERROR("FAIL")
            self.stdout.write(f"{mark} {label:34} ({credential_source(name)}) {'' if ok else detail}")
