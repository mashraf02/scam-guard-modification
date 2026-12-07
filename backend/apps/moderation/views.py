"""Moderator queue and actions across reports, posts, comments, flags and automated items."""
from datetime import timedelta

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers as _s
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from apps.community.models import Comment, Post
from apps.community.services import publish_media, unpublish_media
from apps.core.models import PENDING_STATUSES, ContentStatus, ReviewStatus
from apps.core.permissions import IsAdminRole, IsModerator
from apps.core.redaction import redact
from apps.intelligence.models import ScamIntelligence
from apps.news.models import NewsArticle
from apps.notifications.models import notify
from apps.reports.models import Incident, ScamReport
from apps.reports.services import change_status, link_incident
from apps.scams.models import ScamPost
from apps.video.models import VideoItem

from .models import AuditLog, ContentFlag, TakedownRequest
from .services import audit, record

STATUS_ACTIONS = {
    "review": ContentStatus.UNDER_REVIEW,
    "approve": ContentStatus.COMMUNITY_REPORTED,
    "verify": ContentStatus.VERIFIED,
    "dispute": ContentStatus.DISPUTED,
    "reject": ContentStatus.REJECTED,
    "archive": ContentStatus.ARCHIVED,
}
REVIEW_ACTIONS = {"approve": ReviewStatus.APPROVED, "reject": ReviewStatus.REJECTED}


def _excerpt(text, n=220):
    t = " ".join((text or "").split())
    return t[:n] + ("…" if len(t) > n else "")


def _cat(c):
    return {"slug": c.slug, "name": c.name, "color": c.color} if c else None


def queue_items(kind, status_filter=None):
    if kind == "reports":
        statuses = [status_filter] if status_filter else list(PENDING_STATUSES)
        qs = ScamReport.objects.filter(status__in=statuses).select_related("category", "incident")[:100]
        return [{"type": "report", "id": str(r.pk), "ref": r.code, "title": r.title, "excerpt": _excerpt(r.description),
                 "category": _cat(r.category), "status": r.status, "pii_flags": r.pii_flags,
                 "consent_publish": r.consent_publish, "has_evidence": r.evidence.exists(),
                 "incident_code": r.incident.code if r.incident_id else None, "created_at": r.created_at} for r in qs]
    if kind == "posts":
        statuses = [status_filter] if status_filter else list(PENDING_STATUSES)
        qs = Post.objects.filter(status__in=statuses).select_related("category", "author")[:100]
        return [{"type": "post", "id": str(p.pk), "ref": p.kind, "title": p.title or _excerpt(p.body, 60),
                 "excerpt": _excerpt(p.body), "category": _cat(p.category), "status": p.status,
                 "pii_flags": p.pii_flags, "media_count": p.media.count(), "author": p.author.username,
                 "created_at": p.created_at} for p in qs]
    if kind == "flags":
        out = []
        for f in ContentFlag.objects.filter(resolved=False)[:100]:
            model = Post if f.target_type == "post" else Comment
            target = model.objects.filter(pk=f.target_id).first()
            body = getattr(target, "body", "") if target else "(deleted)"
            out.append({"type": "flag", "id": str(f.pk), "ref": f.target_type, "title": f.get_reason_display(),
                        "excerpt": _excerpt(body), "details": f.details, "target_id": f.target_id,
                        "status": "open", "created_at": f.created_at})
        return out
    if kind in ("news", "videos", "intelligence"):
        model = {"news": NewsArticle, "videos": VideoItem, "intelligence": ScamIntelligence}[kind]
        qs = model.objects.filter(review_status=status_filter or ReviewStatus.PENDING).select_related("category")[:100]
        items = []
        for o in qs:
            if kind == "intelligence":
                ref, url, text = o.get_source_type_display(), (o.source_refs[0].get("url", "") if o.source_refs else ""), o.summary
            elif kind == "news":
                ref, url, text = o.publisher, o.url, o.ai_summary or o.description
            else:
                ref, url, text = o.channel_title, o.url, o.ai_summary or o.description
            items.append({"type": {"news": "news", "videos": "video", "intelligence": "intelligence"}[kind],
                          "id": str(o.pk), "ref": ref, "title": o.title, "excerpt": _excerpt(text), "source_url": url,
                          "category": _cat(o.category), "status": o.review_status,
                          "is_scam_related": getattr(o, "is_scam_related", True), "created_at": o.created_at})
        return items
    raise ValidationError("Unknown queue.")


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([IsModerator])
def queue(request):
    return Response(queue_items(request.query_params.get("type", "reports"), request.query_params.get("status")))


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([IsModerator])
def counts(request):
    published = ScamPost.objects.filter(publication_status="published")
    return Response({
        "reports": ScamReport.objects.filter(status__in=PENDING_STATUSES).count(),
        "posts": Post.objects.filter(status__in=PENDING_STATUSES).count(),
        "flags": ContentFlag.objects.filter(resolved=False).count(),
        "news": NewsArticle.objects.filter(review_status=ReviewStatus.PENDING).count(),
        "videos": VideoItem.objects.filter(review_status=ReviewStatus.PENDING).count(),
        "intelligence": ScamIntelligence.objects.filter(review_status=ReviewStatus.PENDING).count(),
        "takedowns": TakedownRequest.objects.filter(status="open").count(),
        "collected": {
            "total": ScamPost.objects.count(),
            "published": published.count(),
            "held": ScamPost.objects.filter(publication_status="held").count(),
            "today": ScamPost.objects.filter(collected_at__gte=timezone.now() - timedelta(hours=24)).count(),
            "sources": published.exclude(connector=None).values("connector").distinct().count(),
        },
    })


def _act_post(post, action, data, request):
    note = str(data.get("note", ""))[:500]
    if action == "redact":
        post.body = data.get("body") or redact(post.body)
        post.title = redact(post.title)
        post.save(update_fields=["body", "title", "updated_at"])
        record(request.user, "post", post, "redact", note=note, request=request)
        return
    if action not in STATUS_ACTIONS:
        raise ValidationError("Unsupported action for posts.")
    old, new = post.status, STATUS_ACTIONS[action]
    post.status = new
    if new in (ContentStatus.COMMUNITY_REPORTED, ContentStatus.VERIFIED):
        post.published_at = post.published_at or timezone.now()
        post.save()
        publish_media(post)
    else:
        post.save()
        if new in (ContentStatus.REJECTED, ContentStatus.ARCHIVED):
            unpublish_media(post)
    record(request.user, "post", post, action, old, new, note, request)
    messages = {"approve": "Your post is now public.", "verify": "Your post was verified.",
                "reject": "Your post wasn't published.", "dispute": "Your post is marked disputed."}
    if action in messages:
        notify(post.author, "post_status", messages[action], note, f"/community/{post.pk}")


def _act_report(report, action, data, request):
    note = str(data.get("note", ""))[:500]
    if "public_summary" in data:
        report.public_summary = redact(str(data["public_summary"]))[:2000]
        report.save(update_fields=["public_summary", "updated_at"])
        record(request.user, "report", report, "redact", note="Public summary edited", request=request)
    if action == "link_incident":
        try:
            link_incident(report, data.get("incident") or "new", request.user, request)
        except Incident.DoesNotExist:
            raise ValidationError({"incident": ["No incident with that code."]})
        return
    if action == "redact":
        return
    if action not in STATUS_ACTIONS:
        raise ValidationError("Unsupported action for reports.")
    change_status(report, STATUS_ACTIONS[action], request.user, note, request, action)
    if action == "verify" and report.incident_id:
        inc = report.incident
        inc.status = ContentStatus.VERIFIED
        if data.get("confirmed_loss") not in (None, ""):
            inc.confirmed_loss = data["confirmed_loss"]
        inc.save()


def _act_review(obj, kind, action, data, request):
    if action not in REVIEW_ACTIONS:
        raise ValidationError("Use approve or reject.")
    old = obj.review_status
    if "summary" in data and hasattr(obj, "ai_summary"):
        obj.ai_summary = str(data["summary"])[:3000]
    if "summary" in data and kind == "intelligence":
        obj.summary = str(data["summary"])[:3000]
    obj.review_status = REVIEW_ACTIONS[action]
    if kind == "intelligence" and action == "approve":
        obj.published_at = timezone.now()
        from apps.notifications.models import Subscription
        for sub in Subscription.objects.filter(category=obj.category).select_related("user")[:500]:
            notify(sub.user, "intelligence", f"New {obj.category.name} alert", obj.title, f"/intelligence/{obj.pk}")
    obj.save()
    record(request.user, kind, obj, action, old, obj.review_status, str(data.get("note", "")), request)


@extend_schema(request=inline_serializer("ModerationAction", {"action": _s.CharField(), "note": _s.CharField(required=False), "incident": _s.CharField(required=False), "public_summary": _s.CharField(required=False), "body": _s.CharField(required=False), "summary": _s.CharField(required=False)}), responses=OpenApiTypes.OBJECT)
@api_view(["POST"])
@permission_classes([IsModerator])
def act(request, kind, pk):
    action = request.data.get("action")
    with transaction.atomic():
        if kind == "report":
            obj = ScamReport.objects.filter(pk=pk).first() or _404()
            _act_report(obj, action, request.data, request)
        elif kind == "post":
            obj = Post.objects.filter(pk=pk).first() or _404()
            _act_post(obj, action, request.data, request)
        elif kind == "comment":
            obj = Comment.objects.filter(pk=pk).first() or _404()
            obj.is_hidden = action == "hide"
            obj.save(update_fields=["is_hidden"])
            record(request.user, "comment", obj, "hide" if obj.is_hidden else "restore", request=request)
        elif kind == "flag":
            obj = ContentFlag.objects.filter(pk=pk).first() or _404()
            if action == "hide_target":
                model = Post if obj.target_type == "post" else Comment
                target = model.objects.filter(pk=obj.target_id).first()
                if isinstance(target, Post):
                    _act_post(target, "archive", {"note": "Removed after a community flag."}, request)
                elif target:
                    target.is_hidden = True
                    target.save(update_fields=["is_hidden"])
            obj.resolved = True
            obj.save(update_fields=["resolved"])
            record(request.user, "flag", obj, "resolve_flag", note=action or "", request=request)
        elif kind in ("news", "video", "intelligence"):
            model = {"news": NewsArticle, "video": VideoItem, "intelligence": ScamIntelligence}[kind]
            obj = model.objects.filter(pk=pk).first() or _404()
            _act_review(obj, kind, action, request.data, request)
        else:
            raise ValidationError("Unknown content type.")
    return Response({"ok": True})


def _404():
    raise NotFound()


class TakedownSerializer(serializers.ModelSerializer):
    class Meta:
        model = TakedownRequest
        fields = ["id", "name", "email", "content_url", "reason", "status", "response_note", "created_at"]
        read_only_fields = ["status", "response_note", "created_at"]


class TakedownViewSet(viewsets.ModelViewSet):
    serializer_class = TakedownSerializer
    queryset = TakedownRequest.objects.all()
    http_method_names = ["get", "post", "patch"]

    def get_permissions(self):
        return [permissions.AllowAny()] if self.action == "create" else [IsModerator()]

    def create(self, request, *args, **kwargs):
        super().create(request, *args, **kwargs)
        return Response({"received": True}, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        obj = self.get_object()
        obj.status = request.data.get("status", obj.status)
        obj.response_note = request.data.get("response_note", obj.response_note)
        obj.save()
        audit(request.user, "takedown.update", obj, request, status=obj.status)
        return Response(self.get_serializer(obj).data)


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([IsAdminRole])
def audit_log(request):
    """Newest first. ?q= searches action, target, actor and IP; ?limit=/?offset= page through."""
    qs = AuditLog.objects.select_related("actor")
    if q := (request.query_params.get("q") or "").strip():
        qs = qs.filter(Q(action__icontains=q) | Q(target_type__icontains=q) | Q(ip__icontains=q)
                       | Q(actor__username__icontains=q))
    try:
        limit = min(max(int(request.query_params.get("limit", 50)), 1), 200)
        offset = max(int(request.query_params.get("offset", 0)), 0)
    except (TypeError, ValueError):
        limit, offset = 50, 0
    rows = qs[offset:offset + limit]
    return Response({"count": qs.count(), "results": [
        {"at": a.at, "actor": a.actor.username if a.actor else None, "action": a.action,
         "target_type": a.target_type, "target_id": a.target_id, "meta": a.meta, "ip": a.ip}
        for a in rows]})
