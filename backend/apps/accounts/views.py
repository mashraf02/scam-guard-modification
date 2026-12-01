"""Auth: short-lived access token in the response body, refresh token in an httpOnly cookie."""
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import (
    EmailSerializer, LoginSerializer, MeSerializer, RegisterSerializer, ResetConfirmSerializer, TokenSerializer,
)

User = get_user_model()


class AuthThrottleMixin:
    throttle_scope = "auth"

    def get_throttles(self):
        from rest_framework.throttling import ScopedRateThrottle
        return [ScopedRateThrottle()]


def _set_refresh(response, refresh):
    c = settings.REFRESH_COOKIE
    response.set_cookie(c["key"], str(refresh), max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
                        path=c["path"], httponly=c["httponly"], samesite=c["samesite"], secure=c["secure"])


def _session(user, status_code=200):
    refresh = RefreshToken.for_user(user)
    resp = Response({"access": str(refresh.access_token), "user": MeSerializer(user).data}, status=status_code)
    _set_refresh(resp, refresh)
    return resp


def _uid(user):
    return urlsafe_base64_encode(force_bytes(user.pk))


def _user_from(uid, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)))
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        return None
    return user if default_token_generator.check_token(user, token) else None


def send_verification(user):
    link = f"{settings.FRONTEND_URL}/verify-email?uid={_uid(user)}&token={default_token_generator.make_token(user)}"
    send_mail("Verify your ScamGuard email", f"Confirm your email address:\n{link}\n", None, [user.email])


class RegisterView(AuthThrottleMixin, APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=RegisterSerializer, responses={201: MeSerializer})
    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = s.save()
        send_verification(user)
        return _session(user, 201)


class LoginView(AuthThrottleMixin, APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=LoginSerializer, responses={200: MeSerializer})
    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        login = s.validated_data["login"]
        if "@" in login:
            u = User.objects.filter(email__iexact=login).first()
            login = u.username if u else login
        user = authenticate(request, username=login, password=s.validated_data["password"])
        if not user:
            raise AuthenticationFailed("Incorrect username/email or password.")
        if user.is_suspended:
            raise AuthenticationFailed("This account is suspended.")
        return _session(user)


class RefreshView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(request=None, responses=MeSerializer)
    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE["key"])
        try:
            if not raw:
                raise TokenError("missing")
            old = RefreshToken(raw)
            user = User.objects.get(pk=old["user_id"], is_active=True, is_suspended=False)
            old.blacklist()
        except (TokenError, User.DoesNotExist):
            resp = Response({"error": {"code": "not_authenticated", "message": "Session expired. Sign in again."}},
                            status=status.HTTP_401_UNAUTHORIZED)
            resp.delete_cookie(settings.REFRESH_COOKIE["key"], path=settings.REFRESH_COOKIE["path"])
            return resp
        return _session(user)


class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE["key"])
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass
        resp = Response(status=status.HTTP_204_NO_CONTENT)
        resp.delete_cookie(settings.REFRESH_COOKIE["key"], path=settings.REFRESH_COOKIE["path"])
        return resp


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = MeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class VerifyEmailView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=TokenSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        s = TokenSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = _user_from(s.validated_data["uid"], s.validated_data["token"])
        if not user:
            raise ValidationError("This verification link is invalid or has expired.")
        user.email_verified = True
        user.save(update_fields=["email_verified"])
        return Response({"verified": True})


class ResendVerificationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        if not request.user.email_verified:
            send_verification(request.user)
        return Response({"sent": True})


class PasswordResetView(AuthThrottleMixin, APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=EmailSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        s = EmailSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=s.validated_data["email"], is_active=True).first()
        if user:
            link = f"{settings.FRONTEND_URL}/reset-password?uid={_uid(user)}&token={default_token_generator.make_token(user)}"
            send_mail("Reset your ScamGuard password", f"Choose a new password:\n{link}\n", None, [user.email])
        # Same response either way so the endpoint can't be used to discover accounts.
        return Response({"sent": True})


class PasswordResetConfirmView(AuthThrottleMixin, APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=ResetConfirmSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        s = ResetConfirmSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = _user_from(s.validated_data["uid"], s.validated_data["token"])
        if not user:
            raise ValidationError("This reset link is invalid or has expired.")
        validate_password(s.validated_data["password"], user)
        user.set_password(s.validated_data["password"])
        user.save()
        return Response({"reset": True})
