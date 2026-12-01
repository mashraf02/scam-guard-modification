from django.core.files.base import ContentFile

from .models import Post


def publish_media(post: Post):
    """Copy approved, non-infected media from private storage to public storage."""
    for m in post.media.all():
        if m.public_file or m.scan_status in ("infected", "error"):
            continue
        with m.file.open("rb") as fh:
            name = m.file.name.rsplit("/", 1)[-1]
            m.public_file.save(name, ContentFile(fh.read()), save=True)


def unpublish_media(post: Post):
    for m in post.media.all():
        if m.public_file:
            m.public_file.delete(save=True)
