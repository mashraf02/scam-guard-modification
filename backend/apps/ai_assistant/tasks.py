from celery import shared_task


@shared_task(autoretry_for=(Exception,), retry_backoff=60, max_retries=3)
def enrich_news_task(article_id):
    from apps.news.models import NewsArticle

    from .enrich import enrich_news

    a = NewsArticle.objects.filter(pk=article_id).first()
    if a:
        enrich_news(a)


@shared_task(autoretry_for=(Exception,), retry_backoff=60, max_retries=3)
def enrich_video_task(video_id):
    from apps.video.models import VideoItem

    from .enrich import enrich_video

    v = VideoItem.objects.filter(pk=video_id).first()
    if v:
        enrich_video(v)
