from django.db import IntegrityError, transaction
from django.db.models import F, Q
from rest_framework import parsers, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.core.models import PUBLIC_STATUSES, ContentStatus
from apps.core.permissions import IsOwnerOrModerator, is_moderator
from apps.moderation.models import ContentFlag
from apps.notifications.models import notify

from .models import Comment, Post, Reaction, SavedPost
from .serializers import CommentSerializer, PostSerializer


class PostViewSet(viewsets.ModelViewSet):
    serializer_class = PostSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrModerator]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser, parsers.JSONParser]
    filterset_fields = ["kind"]
    search_fields = ["title", "body"]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        u = self.request.user
        p = self.request.query_params
        qs = Post.objects.select_related("author", "category", "linked_report").prefetch_related("media")
        if p.get("mine") == "1" and u.is_authenticated:
            qs = qs.filter(author=u)
        elif self.action == "list":
            qs = qs.filter(status__in=PUBLIC_STATUSES)
        else:
            visible = Q(status__in=PUBLIC_STATUSES)
            if u.is_authenticated:
                visible |= Q(author=u)
            if not is_moderator(u):
                qs = qs.filter(visible)
        if c := p.get("category"):
            qs = qs.filter(category__slug=c)
        if p.get("sort") == "helpful":
            return qs.order_by("-helpful_count", "-published_at")
        return qs.order_by(F("published_at").desc(nulls_last=True), "-created_at")

    def perform_destroy(self, post):
        post.status = ContentStatus.ARCHIVED
        post.save(update_fields=["status", "updated_at"])

    @action(detail=False, permission_classes=[permissions.IsAuthenticated])
    def saved(self, request):
        ids = SavedPost.objects.filter(user=request.user).values_list("post_id", flat=True)
        qs = Post.objects.filter(pk__in=ids, status__in=PUBLIC_STATUSES).prefetch_related("media")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def _public_post(self, pk):
        post = Post.objects.filter(pk=pk, status__in=PUBLIC_STATUSES).first()
        if not post:
            raise NotFound()
        return post

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def helpful(self, request, pk=None):
        post = self._public_post(pk)
        with transaction.atomic():
            r = Reaction.objects.filter(post=post, user=request.user).first()
            if r:
                r.delete()
                Post.objects.filter(pk=post.pk).update(helpful_count=F("helpful_count") - 1)
                on = False
            else:
                try:
                    Reaction.objects.create(post=post, user=request.user)
                except IntegrityError:
                    pass
                Post.objects.filter(pk=post.pk).update(helpful_count=F("helpful_count") + 1)
                on = True
        post.refresh_from_db(fields=["helpful_count"])
        return Response({"is_helpful": on, "helpful_count": post.helpful_count})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def save(self, request, pk=None):
        post = self._public_post(pk)
        s, created = SavedPost.objects.get_or_create(post=post, user=request.user)
        if not created:
            s.delete()
        return Response({"is_saved": created})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def flag(self, request, pk=None):
        post = self._public_post(pk)
        reason = request.data.get("reason")
        if reason not in dict(ContentFlag.REASONS):
            raise ValidationError({"reason": ["Choose a reason."]})
        ContentFlag.objects.create(target_type="post", target_id=str(post.pk), reason=reason,
                                   details=str(request.data.get("details", ""))[:500], reporter=request.user)
        return Response({"flagged": True}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], permission_classes=[permissions.IsAuthenticatedOrReadOnly])
    def comments(self, request, pk=None):
        post = self._public_post(pk)
        if request.method == "GET":
            qs = post.comments.filter(is_hidden=False).select_related("author")
            return Response(CommentSerializer(qs, many=True, context={"request": request}).data)
        s = CommentSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        parent = s.validated_data.get("parent")
        if parent and parent.post_id != post.pk:
            raise ValidationError({"parent": ["Reply must belong to the same post."]})
        c = s.save(post=post, author=request.user)
        Post.objects.filter(pk=post.pk).update(comment_count=F("comment_count") + 1)
        target = parent.author if parent else post.author
        if target.pk != request.user.pk:
            notify(target, "reply", f"{request.user.public_name} replied", c.body[:140], f"/community/{post.pk}")
        return Response(CommentSerializer(c, context={"request": request}).data, status=201)


class CommentViewSet(viewsets.GenericViewSet):
    queryset = Comment.objects.all()
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def destroy(self, request, pk=None):
        c = self.get_object()
        if c.author_id != request.user.id and not is_moderator(request.user):
            raise PermissionDenied()
        c.is_hidden = True
        c.save(update_fields=["is_hidden"])
        Post.objects.filter(pk=c.post_id).update(comment_count=F("comment_count") - 1)
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def flag(self, request, pk=None):
        c = self.get_object()
        reason = request.data.get("reason")
        if reason not in dict(ContentFlag.REASONS):
            raise ValidationError({"reason": ["Choose a reason."]})
        ContentFlag.objects.create(target_type="comment", target_id=str(c.pk), reason=reason, reporter=request.user)
        return Response({"flagged": True}, status=201)
