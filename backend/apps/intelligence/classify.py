"""Keyword classification used when AI is unavailable, and as a pre-filter before AI enrichment."""
import re

SCAM_TERMS = [
    "প্রতারণা", "প্রতারক", "প্রতারিত", "স্ক্যাম", "হ্যাক", "মলম পার্টি", "অজ্ঞান পার্টি", "ভুয়া", "জালিয়াতি",
    "ব্ল্যাকমেইল", "হুমকি", "চাঁদা", "ফাঁদ", "হাতিয়ে", "সাইবার",
    "fraud", "scam", "scammer", "hacked", "hacking", "phishing", "swindl", "cheat", "blackmail", "extortion",
    "impersonat", "fake", "ponzi", "deepfake", "cyber crime", "cybercrime", "otp",
]


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower())


def is_scam_related(text: str) -> bool:
    t = normalise(text)
    return any(term in t for term in SCAM_TERMS)


def classify(text: str, categories=None):
    from .models import ScamCategory

    t = normalise(text)
    best, best_hits = None, 0
    for cat in categories if categories is not None else ScamCategory.objects.filter(is_active=True):
        hits = sum(1 for k in cat.keywords if k and k.lower() in t)
        if hits > best_hits:
            best, best_hits = cat, hits
    return best
