"""YouTube Data API v3 connector. Stores metadata only; playback uses YouTube's own embedded player."""
import requests
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.core.models import ReviewStatus
from apps.intelligence.classify import is_scam_related
from apps.news.connectors import NotConfigured

from .models import VideoItem

API = "https://www.googleapis.com/youtube/v3"
# Approximate quota cost per call (units), tracked so admins can see daily usage.
COST = {"channels": 1, "playlistItems": 1, "videos": 1}


class YouTube:
    def __init__(self):
        if not settings.YOUTUBE_API_KEY:
            raise NotConfigured("YOUTUBE_API_KEY is not set.")
        self.units = 0

    def get(self, path, **params):
        params["key"] = settings.YOUTUBE_API_KEY
        r = requests.get(f"{API}/{path}", params=params, timeout=20)
        self.units += COST.get(path, 1)
        if r.status_code == 403 and "quota" in r.text.lower():
            raise RuntimeError("YouTube API quota exceeded.")
        r.raise_for_status()
        return r.json()


def discover(channel) -> tuple[int, int]:
    """Read the channel's uploads playlist (cheaper than search). Returns (created, quota_units)."""
    from apps.ai_assistant.tasks import enrich_video_task

    yt = YouTube()
    info = yt.get("channels", part="snippet,contentDetails", id=channel.channel_id).get("items", [])
    if not info:
        raise ValueError(f"Channel {channel.channel_id} not found.")
    channel.title = channel.title or info[0]["snippet"]["title"]
    uploads = info[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items = yt.get("playlistItems", part="snippet", playlistId=uploads, maxResults=25).get("items", [])
    ids = [i["snippet"]["resourceId"]["videoId"] for i in items if i["snippet"].get("resourceId", {}).get("videoId")]
    new_ids = [v for v in ids if not VideoItem.objects.filter(video_id=v).exists()]
    created = 0
    if new_ids:
        details = yt.get("videos", part="snippet,status", id=",".join(new_ids)).get("items", [])
        for d in details:
            sn, st = d["snippet"], d.get("status", {})
            text = f"{sn.get('title', '')} {sn.get('description', '')}"
            if channel.scam_filter and not is_scam_related(text):
                continue
            thumbs = sn.get("thumbnails", {})
            v = VideoItem.objects.create(
                channel=channel, video_id=d["id"], title=sn.get("title", "")[:300],
                channel_title=sn.get("channelTitle", "")[:160], description=sn.get("description", "")[:5000],
                thumbnail=(thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url", ""),
                published_at=parse_datetime(sn["publishedAt"]) if sn.get("publishedAt") else None,
                embeddable=st.get("embeddable", True), available=st.get("privacyStatus", "public") == "public",
                last_checked_at=timezone.now(),
                review_status=ReviewStatus.APPROVED if channel.auto_publish else ReviewStatus.PENDING,
            )
            created += 1
            enrich_video_task.delay(str(v.pk))
    channel.last_run_at, channel.last_error = timezone.now(), ""
    channel.save(update_fields=["title", "last_run_at", "last_error"])
    return created, yt.units


def check_availability(limit=200) -> tuple[int, int]:
    """Mark deleted, private or non-embeddable videos so the UI can fall back to a link."""
    yt = YouTube()
    vids = list(VideoItem.objects.order_by("last_checked_at")[:limit])
    changed = 0
    for i in range(0, len(vids), 50):
        batch = vids[i:i + 50]
        found = {d["id"]: d for d in yt.get("videos", part="status", id=",".join(v.video_id for v in batch)).get("items", [])}
        for v in batch:
            d = found.get(v.video_id)
            available = bool(d) and d["status"].get("privacyStatus") in ("public", "unlisted")
            embeddable = bool(d) and d["status"].get("embeddable", False)
            if (available, embeddable) != (v.available, v.embeddable):
                changed += 1
            v.available, v.embeddable, v.last_checked_at = available, embeddable, timezone.now()
            v.save(update_fields=["available", "embeddable", "last_checked_at"])
    return changed, yt.units
