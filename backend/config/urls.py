from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.accounts.urls import user_urlpatterns
from apps.ai_assistant import views as ai
from apps.analytics import views as stats
from apps.awareness.views import AwarenessViewSet
from apps.community.views import CommentViewSet, PostViewSet
from apps.core.misc import health
from apps.core.search import search
from apps.core.signing import download
from apps.integrations import views as integ
from apps.intelligence import url_views
from apps.intelligence.views import CategoryViewSet, IntelligenceViewSet
from apps.moderation import views as mod
from apps.news.views import NewsViewSet
from apps.notifications.views import NotificationViewSet
from apps.recovery.views import RecoveryViewSet
from apps.reports.views import ReportViewSet
from apps.scams import submission_views as subs
from apps.scams import views as scams
from apps.sources import views as src
from apps.video.views import VideoViewSet

admin.site.site_header = "ScamGuard internal admin"

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("intelligence", IntelligenceViewSet, basename="intelligence")
router.register("reports", ReportViewSet, basename="report")
router.register("posts", PostViewSet, basename="post")
router.register("comments", CommentViewSet, basename="comment")
router.register("news", NewsViewSet, basename="news")
router.register("videos", VideoViewSet, basename="video")
router.register("awareness", AwarenessViewSet, basename="awareness")
router.register("recovery", RecoveryViewSet, basename="recovery")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("takedown", mod.TakedownViewSet, basename="takedown")
router.register("feed", scams.FeedViewSet, basename="feed")
router.register("suspicious-urls", url_views.SuspiciousURLViewSet, basename="suspicious-url")

admin_router = DefaultRouter()
admin_router.register("jobs", integ.JobViewSet, basename="job")
admin_router.register("news-sources", integ.NewsSourceViewSet, basename="news-source")
admin_router.register("youtube-channels", integ.ChannelViewSet, basename="youtube-channel")
admin_router.register("connectors", src.ConnectorViewSet, basename="connector")
admin_router.register("platforms", src.PlatformViewSet, basename="platform")
admin_router.register("social-embeds", src.SocialEmbedViewSet, basename="social-embed")
admin_router.register("collector-tasks", src.TaskViewSet, basename="collector-task")
admin_router.register("keywords", src.KeywordViewSet, basename="keyword")
admin_router.register("review", scams.ReviewViewSet, basename="review")
admin_router.register("submissions", subs.SubmissionViewSet, basename="submission")

api_v1 = [
    path("auth/", include("apps.accounts.urls")),
    path("users/", include(user_urlpatterns)),
    path("site-config/", include("apps.site_config.urls")),
    path("statistics/", stats.statistics),
    path("statistics/trends/", stats.statistics_trends),
    path("statistics/export.csv", stats.export_csv),
    path("search/", search),
    path("ai/status/", ai.status_view),
    path("ai/analyze/", ai.analyze_view),
    path("assistant/", ai.assistant_view),
    path("files/", download, name="private-file"),
    path("admin/moderation/queue/", mod.queue),
    path("admin/moderation/counts/", mod.counts),
    path("admin/moderation/<str:kind>/<str:pk>/", mod.act),
    path("admin/audit/", mod.audit_log),
    path("admin/integrations/status/", integ.connector_status),
    path("feed-home/", scams.feed_home),
    path("feed-stats/", scams.feed_stats),
    path("check-url/", url_views.check_url),
    path("sources/", src.public_sources),
    path("social-embeds/", src.public_embeds),
    path("admin/facebook/", src.facebook_status),
    path("link-submissions/", subs.submit_link),
    path("link-submissions/track/", subs.track_link),
    path("admin/connector-types/", src.connector_types),
    path("admin/credentials/", src.credentials_view),
    path("admin/publishing-policy/", src.publishing_policy),
    path("admin/resolve-youtube/", src.resolve_youtube),
    path("admin/classifier/", src.classifier_view),
    path("admin/system-health/", src.system_health),
    path("admin/", include(admin_router.urls)),
    path("", include(router.urls)),
]

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("health/", health),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    path("api/v1/", include(api_v1)),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
