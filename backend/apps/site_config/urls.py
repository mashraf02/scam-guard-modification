from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("themes", views.ThemeViewSet, basename="theme")

urlpatterns = [
    path("", views.site_config),
    path("homepage/", views.HomepageView.as_view()),
    path("homepage/publish/", views.publish_homepage),
    path("settings/", views.SettingsView.as_view()),
] + router.urls
