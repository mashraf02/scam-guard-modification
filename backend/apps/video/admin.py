from django.contrib import admin

from .models import VideoItem, YouTubeChannel

admin.site.register(YouTubeChannel)


@admin.register(VideoItem)
class VideoAdmin(admin.ModelAdmin):
    list_display = ["title", "channel_title", "review_status", "available", "embeddable"]
    list_filter = ["review_status", "available"]
