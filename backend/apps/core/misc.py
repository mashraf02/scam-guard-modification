"""Small infrastructure pieces kept in one module: pagination, errors, logging, request IDs, health."""
import logging
import uuid

from django.db import connection
from django.http import JsonResponse
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import exception_handler


class StandardPagination(PageNumberPagination):
    page_size_query_param = "page_size"
    max_page_size = 50


def api_exception_handler(exc, context):
    """Consistent error envelope: {"error": {"code", "message", "fields"}}."""
    response = exception_handler(exc, context)
    if response is None:
        logging.getLogger("scamguard.api").exception("Unhandled API error", exc_info=exc)
        return JsonResponse({"error": {"code": "server_error", "message": "Something went wrong."}}, status=500)
    data = response.data
    code = getattr(exc, "default_code", "error")
    if isinstance(data, dict) and "detail" in data and len(data) == 1:
        payload = {"code": getattr(data["detail"], "code", code), "message": str(data["detail"])}
    elif isinstance(data, list):
        payload = {"code": "invalid", "message": " ".join(str(x) for x in data)}
    else:
        fields = {k: [str(i) for i in (v if isinstance(v, list) else [v])] for k, v in data.items()}
        first = next(iter(fields.values()), [""])[0]
        payload = {"code": "invalid", "message": first or "Invalid input.", "fields": fields}
    response.data = {"error": payload}
    return response


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        return response


def health(request):
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        db = "ok"
    except Exception:
        db = "error"
    return JsonResponse({"status": "ok" if db == "ok" else "degraded", "database": db},
                        status=200 if db == "ok" else 503)


def client_ip(request) -> str:
    fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR", ""))[:45]
