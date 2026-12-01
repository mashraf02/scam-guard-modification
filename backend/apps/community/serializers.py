import re

from django.utils import timezone
from rest_framework import serializers

from apps.core.models import ContentStatus
from apps.core.permissions import is_moderator
from apps.core.redaction import detect, redact
from apps.core.signing import signed_url
from apps.core.uploads import scan_field, validate_upload
from apps.intelligence.models import ScamCategory
from apps.intelligence.views import CategoryMiniSerializer
from apps.reports.models import ScamReport
from apps.site_config.models import SiteSettings

from .models import Comment, Post, PostMedia

YT = re.compile(r"(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)([\w-]{11})")
MAX_MEDIA = 4


class CommentSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = ["id", "parent", "author", "body", "is_mine", "created_at"]
        read_only_fields = ["id", "author", "is_mine", "created_at"]

    def get_author(self, o):
        return {"name": o.author.public_name, "avatar": o.author.avatar.url if o.author.avatar else None}

    def get_is_mine(self, o):
        u = self.context["request"].user
        return u.is_authenticated and o.author_id == u.id

    def validate_body(self, v):
        if not v.strip():
            raise serializers.ValidationError("Write something first.")
        return v.strip()

    def to_representation(self, o):
        data = super().to_representation(o)
        data["body"] = redact(o.body)
        return data


class PostSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(slug_field="slug", queryset=ScamCategory.objects.filter(is_active=True),
                                            required=False, allow_null=True)
    category_detail = CategoryMiniSerializer(source="category", read_only=True)
    uploads = serializers.ListField(child=serializers.FileField(), write_only=True, required=False, max_length=MAX_MEDIA)
    linked_report = serializers.PrimaryKeyRelatedField(queryset=ScamReport.objects.all(), required=False, allow_null=True)
    author = serializers.SerializerMethodField()
    media = serializers.SerializerMethodField()
    is_helpful = serializers.SerializerMethodField()
    is_saved = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    linked_report_code = serializers.CharField(source="linked_report.code", read_only=True, default=None)

    class Meta:
        model = Post
        fields = ["id", "kind", "category", "category_detail", "title", "body", "external_url", "youtube_id",
                  "is_anonymous", "sensitive", "status", "status_label", "author", "media", "uploads",
                  "helpful_count", "comment_count", "is_helpful", "is_saved", "is_mine", "linked_report",
                  "linked_report_code", "pii_flags", "published_at", "created_at"]
        read_only_fields = ["youtube_id", "status", "helpful_count", "comment_count", "pii_flags", "published_at"]

    # ---- validation
    def validate(self, attrs):
        kind = attrs.get("kind", getattr(self.instance, "kind", "post"))
        if kind == "story" and not (attrs.get("title") or getattr(self.instance, "title", "")):
            raise serializers.ValidationError({"title": ["Stories need a title."]})
        url = attrs.get("external_url")
        if url:
            m = YT.search(url)
            attrs["youtube_id"] = m.group(1) if m else ""
        rep = attrs.get("linked_report")
        user = self.context["request"].user
        if rep and rep.reporter_id != user.id:
            raise serializers.ValidationError({"linked_report": ["You can only link your own reports."]})
        return attrs

    def validate_uploads(self, files):
        self._checked = [(f, validate_upload(f, ("image", "video"))) for f in files]
        return files

    def _status_for_new(self):
        return ContentStatus.COMMUNITY_REPORTED if SiteSettings.load().auto_publish_posts else ContentStatus.UNDER_REVIEW

    def create(self, data):
        data.pop("uploads", None)
        status = self._status_for_new()
        post = Post.objects.create(author=self.context["request"].user, status=status,
                                   pii_flags=detect(data.get("body", "") + " " + data.get("title", "")),
                                   published_at=timezone.now() if status == ContentStatus.COMMUNITY_REPORTED else None,
                                   **data)
        for i, (f, meta) in enumerate(getattr(self, "_checked", [])):
            m = PostMedia.objects.create(post=post, file=f, kind=meta.kind, mime=meta.mime, size=meta.size,
                                         sha256=meta.sha256, order=i)
            m.scan_status = scan_field(m.file)
            m.save(update_fields=["scan_status"])
        if status == ContentStatus.COMMUNITY_REPORTED:
            from .services import publish_media
            publish_media(post)
        return post

    def update(self, instance, data):
        data.pop("uploads", None)
        for k, v in data.items():
            setattr(instance, k, v)
        instance.pii_flags = detect(instance.body + " " + instance.title)
        if not SiteSettings.load().auto_publish_posts and not is_moderator(self.context["request"].user):
            instance.status = ContentStatus.UNDER_REVIEW  # edits go back through review
        instance.save()
        return instance

    # ---- output
    def _user(self):
        u = self.context["request"].user
        return u if u.is_authenticated else None

    def get_author(self, o):
        if o.is_anonymous:
            return {"name": "Anonymous", "avatar": None, "anonymous": True}
        return {"name": o.author.public_name, "avatar": o.author.avatar.url if o.author.avatar else None,
                "anonymous": False}

    def get_media(self, o):
        req = self.context["request"]
        can_private = self._user() and (o.author_id == req.user.id or is_moderator(req.user))
        out = []
        for m in o.media.all():
            if m.scan_status == "infected":
                continue
            if m.public_file:
                url = req.build_absolute_uri(m.public_file.url)
            elif can_private:
                url = signed_url(req, "postmedia", m.pk)
            else:
                continue
            out.append({"id": str(m.pk), "kind": m.kind, "url": url, "pending": not bool(m.public_file)})
        return out

    def get_is_helpful(self, o):
        u = self._user()
        return bool(u and o.reactions.filter(user=u).exists())

    def get_is_saved(self, o):
        u = self._user()
        return bool(u and o.saves.filter(user=u).exists())

    def get_is_mine(self, o):
        u = self._user()
        return bool(u and o.author_id == u.id)

    def to_representation(self, o):
        data = super().to_representation(o)
        data["body"] = redact(o.body)
        data["title"] = redact(o.title)
        if not is_moderator(self.context["request"].user):
            data.pop("pii_flags", None)
        return data
