from .base import *  # noqa: F401,F403
from .base import env_bool

DEBUG = True
SECRET_KEY = SECRET_KEY or "dev-only-insecure-key-change-me-0123456789abcdefghijklmnop"  # noqa: F405
ALLOWED_HOSTS = ["*"]
# Without Redis running locally, background jobs execute inline.
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", True)
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {k: "1000/min" for k in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]}  # noqa: F405
