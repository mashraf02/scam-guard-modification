from django.contrib import admin

from .models import Comment, Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["__str__", "kind", "author", "status", "helpful_count", "created_at"]
    list_filter = ["status", "kind"]
    search_fields = ["title", "body"]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["post", "author", "is_hidden", "created_at"]
    list_filter = ["is_hidden"]
