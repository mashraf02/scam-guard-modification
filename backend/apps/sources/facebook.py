"""Facebook, the way Meta allows it.

1. Official public Pages are SHOWN with the Facebook Page Plugin (SocialEmbed): no token, no collection.
2. ScamGuard's top alerts are SHARED to ScamGuard's OWN Facebook Page with the Graph API, using a Page access token
   for a Page you administer (pages_manage_posts). For your own Page this works with the app in development mode,
   no app review. Capped per day so the Page never spams followers.
3. Reading other people's Pages needs Page Public Content Access (app review): see the meta_pages connector.
"""
import logging
from datetime import timedelta

import requests
from django.conf import settings
from django.utils import timezone

from apps.sources.credentials import get_credential

log = logging.getLogger("scamguard.facebook")
GRAPH = "https://graph.facebook.com/v21.0"


def configured() -> bool:
    return bool(get_credential("META_PAGE_ID") and get_credential("META_PAGE_ACCESS_TOKEN"))


def message_for(post) -> str:
    cat = f" · {post.category.name}" if post.category else ""
    summary = (post.ai_summary or "")[:400]
    label = "✔ Verified" if post.verification_status == "verified" else "Reported by " + post.source_name
    return (f"⚠️ Scam alert{cat}\n\n{post.generated_title}\n\n{summary}\n\n{label}. "
            f"Never share your PIN or OTP. Check suspicious links at ScamGuard before you tap.").strip()


def candidates(limit: int):
    from apps.scams.models import ScamPost

    since = timezone.now() - timedelta(hours=36)
    return (ScamPost.objects.filter(publication_status="published", is_demo=False, collected_at__gte=since,
                                    publish_label__in=["source", "verified"], relevance__gte=0.8, facebook_share__isnull=True)
            .order_by("-relevance", "-collected_at")[:limit])


def share_pending() -> int:
    """Called by Celery Beat. Shares up to the daily cap; returns how many were posted."""
    from .models import FacebookShare

    if not configured():
        return 0
    cap = int(getattr(settings, "META_PAGE_MAX_POSTS_PER_DAY", 6))
    today = timezone.now() - timedelta(hours=24)
    room = cap - FacebookShare.objects.filter(shared_at__gte=today, error="").count()
    if room <= 0:
        return 0
    page, token = get_credential("META_PAGE_ID"), get_credential("META_PAGE_ACCESS_TOKEN")
    done = 0
    for post in candidates(min(room, 2)):  # at most 2 per run, spread across the day
        link = f"{settings.FRONTEND_URL.rstrip('/')}/alerts/{post.pk}"
        try:
            r = requests.post(f"{GRAPH}/{page}/feed", timeout=20, data={"message": message_for(post), "link": link, "access_token": token})
            data = r.json() if r.content else {}
            if r.ok and data.get("id"):
                FacebookShare.objects.create(post=post, fb_post_id=data["id"])
                done += 1
            else:
                err = (data.get("error") or {}).get("message", f"HTTP {r.status_code}")
                FacebookShare.objects.create(post=post, error=err[:300])
                log.warning("Facebook share failed: %s", err)
                if r.status_code in (190, 400, 401, 403) or "token" in err.lower():
                    break  # bad/expired token: stop until an admin fixes it
        except requests.RequestException as exc:
            log.warning("Facebook share network error: %s", exc)
            break
    return done
