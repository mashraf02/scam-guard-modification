from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers as _s
import secrets

from rest_framework import parsers, permissions, status
from rest_framework.decorators import api_view, parser_classes, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.core.uploads import validate_upload

from . import ocr
from .analyzer import analyze
from .cyberaid import answer
from .models import Conversation, Message
from .providers import get_provider

MAX_INPUT = 5000


class AIThrottle(ScopedRateThrottle):
    scope = "ai"

    def get_cache_key(self, request, view):
        ident = request.user.pk if request.user.is_authenticated else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def status_view(request):
    p = get_provider()
    return Response({"ai_available": p.available, "provider": p.name if p.available else None,
                     "ocr_available": ocr.is_available()})


@extend_schema(request=inline_serializer("AnalyzeRequest", {"input_type": _s.ChoiceField(["text", "url", "email", "screenshot"]), "content": _s.CharField(required=False), "file": _s.FileField(required=False)}), responses=OpenApiTypes.OBJECT)
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@throttle_classes([AIThrottle])
@parser_classes([parsers.MultiPartParser, parsers.FormParser, parsers.JSONParser])
def analyze_view(request):
    input_type = request.data.get("input_type", "text")
    if input_type not in ("text", "url", "email", "screenshot"):
        raise ValidationError({"input_type": ["Choose text, url, email or screenshot."]})
    if input_type == "screenshot":
        f = request.FILES.get("file")
        if not f:
            raise ValidationError({"file": ["Attach a screenshot."]})
        validate_upload(f, ("image",))
        if not ocr.is_available():
            return Response({"error": {"code": "ocr_unavailable",
                                       "message": "Screenshot reading isn't set up yet. Paste the message text instead."}},
                            status=status.HTTP_501_NOT_IMPLEMENTED)
        text = ocr.extract_text(f)
        if not text.strip():
            raise ValidationError({"file": ["We couldn't read any text in that image."]})
        result = analyze(text, "text", request.user)
        result["extracted_text"] = text
        return Response(result)
    text = str(request.data.get("content", "")).strip()
    if not text:
        raise ValidationError({"content": ["Paste a message, email or link to analyse."]})
    if len(text) > MAX_INPUT:
        raise ValidationError({"content": [f"Keep it under {MAX_INPUT} characters."]})
    if input_type == "url" and (" " in text or "." not in text):
        raise ValidationError({"content": ["That doesn't look like a web address."]})
    return Response(analyze(text, input_type, request.user))


@extend_schema(request=inline_serializer("AssistantRequest", {"message": _s.CharField(), "conversation": _s.UUIDField(required=False), "session_key": _s.CharField(required=False)}), responses=OpenApiTypes.OBJECT)
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@throttle_classes([AIThrottle])
def assistant_view(request):
    q = str(request.data.get("message", "")).strip()
    if not q:
        raise ValidationError({"message": ["Ask a question first."]})
    if len(q) > 1500:
        raise ValidationError({"message": ["Keep questions under 1,500 characters."]})
    conv = None
    cid = request.data.get("conversation")
    if cid:
        conv = Conversation.objects.filter(pk=cid).first()
        if conv and conv.user_id and (not request.user.is_authenticated or conv.user_id != request.user.id):
            conv = None
        if conv and not conv.user_id and conv.session_key != request.data.get("session_key"):
            conv = None
    if not conv:
        conv = Conversation.objects.create(user=request.user if request.user.is_authenticated else None,
                                           session_key=secrets.token_hex(16), title=q[:120])
    history = [{"role": m.role, "content": m.content} for m in conv.messages.all()]
    Message.objects.create(conversation=conv, role="user", content=q)
    result = answer(q, history)
    Message.objects.create(conversation=conv, role="assistant", content=result["answer"], sources=result["sources"],
                           grounded=result["grounded"], provider=result["provider"])
    return Response({**result, "conversation": str(conv.pk), "session_key": conv.session_key})
