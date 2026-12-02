from celery import shared_task


@shared_task(ignore_result=True)
def share_to_facebook():
    from .facebook import share_pending

    return share_pending()
