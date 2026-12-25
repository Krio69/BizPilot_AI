"""Registration, sessions, email verification, password reset, export and deletion."""
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User, update_last_login
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import ProtectedError
from django.forms.models import model_to_dict
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import permissions, status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

from . import models as m
from . import serializers as s

logger = logging.getLogger(__name__)


class AuthThrottle(SimpleRateThrottle):
    """Limits credential and email endpoints per client address."""
    scope = "auth"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class VerificationTokens(PasswordResetTokenGenerator):
    key_salt = "bizpilot.verify-email"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}{user.email}{timestamp}"


verification_tokens = VerificationTokens()


def public_endpoint(view):
    view = permission_classes([permissions.AllowAny])(view)
    view = authentication_classes([])(view)
    return throttle_classes([AuthThrottle])(view)


def issue_token(user):
    token = Token.objects.filter(user=user).first()
    if token and timezone.now() - token.created > timedelta(hours=settings.TOKEN_TTL_HOURS):
        token.delete()
        token = None
    return token or Token.objects.create(user=user)


def session_response(user, code=status.HTTP_200_OK):
    update_last_login(None, user)
    return Response({"token": issue_token(user).key, "user": s.UserSerializer(user).data}, status=code)


def email_link(user, path, generator, subject, intro):
    if not user.email:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    link = f"{settings.FRONTEND_URL}/{path}?uid={uid}&token={generator.make_token(user)}"
    try:
        send_mail(subject, f"{intro}\n\n{link}\n\nIf you did not request this, ignore this email.",
                  settings.DEFAULT_FROM_EMAIL, [user.email])
    except Exception:  # mail problems must not break registration or reveal accounts
        logger.exception("Could not send email")


def user_from_link(data, generator):
    try:
        user = User.objects.get(pk=urlsafe_base64_decode(str(data.get("uid", ""))).decode(), is_active=True)
    except (ValueError, TypeError, OverflowError, User.DoesNotExist):
        user = None
    if not user or not generator.check_token(user, str(data.get("token", ""))):
        raise ValidationError({"detail": "This link is invalid or has expired."})
    return user


def send_verification(user):
    email_link(user, "verify-email", verification_tokens, "Confirm your BizPilot email", "Confirm your email address:")


@api_view(["POST"])
@public_endpoint
def register(request):
    serializer = s.RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    send_verification(user)
    return session_response(user, status.HTTP_201_CREATED)


@api_view(["POST"])
@public_endpoint
def login(request):
    user = authenticate(username=str(request.data.get("username", "")), password=str(request.data.get("password", "")))
    if user is None:
        return Response({"detail": "Invalid credentials"}, status=status.HTTP_400_BAD_REQUEST)
    return session_response(user)


@api_view(["POST"])
def logout(request):
    if isinstance(request.auth, Token):
        request.auth.delete()
    return Response({"ok": True})


@api_view(["GET", "PATCH"])
def me(request):
    if request.method == "GET":
        return Response(s.UserSerializer(request.user).data)
    serializer = s.UserSerializer(request.user, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(["POST"])
@public_endpoint
def password_reset(request):
    email = str(request.data.get("email", "")).strip()
    if email:
        for user in User.objects.filter(email__iexact=email, is_active=True):
            email_link(user, "reset-password", default_token_generator, "Reset your BizPilot password",
                       f"Choose a new password for '{user.username}':")
    return Response({"detail": "If that address has an account, a reset link has been sent."})


def set_new_password(user, password):
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise ValidationError({"password": exc.messages})
    user.set_password(password)
    user.save(update_fields=["password"])
    Token.objects.filter(user=user).delete()


@api_view(["POST"])
@public_endpoint
def password_reset_confirm(request):
    user = user_from_link(request.data, default_token_generator)
    set_new_password(user, str(request.data.get("password", "")))
    return Response({"detail": "Password changed. Sign in with the new password."})


@api_view(["POST"])
@throttle_classes([AuthThrottle])
def change_password(request):
    if not request.user.check_password(str(request.data.get("current_password", ""))):
        raise ValidationError({"current_password": "Incorrect password."})
    set_new_password(request.user, str(request.data.get("password", "")))
    return session_response(request.user)


@api_view(["POST"])
@public_endpoint
def verify_email(request):
    user = user_from_link(request.data, verification_tokens)
    m.Profile.objects.update_or_create(user=user, defaults={"email_verified": True})
    return Response({"detail": "Email address confirmed."})


@api_view(["POST"])
@throttle_classes([AuthThrottle])
def resend_verification(request):
    send_verification(request.user)
    return Response({"detail": "Verification email sent if an address is on your profile."})


def rows(queryset):
    return [model_to_dict(item) | {"created_at": getattr(item, "created_at", None)} for item in queryset]


@api_view(["GET"])
def export_data(request):
    user = request.user
    businesses = []
    for business in m.Business.objects.filter(owner=user):
        businesses.append({
            "business": model_to_dict(business),
            "questionnaire": rows(m.QuestionnaireResponse.objects.filter(business=business)),
            "expenses": rows(business.expenses.all()),
            "staff": rows(business.staff.all()),
            "premises": rows(m.PremisesPlan.objects.filter(business=business)),
            "financial": rows(m.FinancialPlan.objects.filter(business=business)),
            "tasks": rows(business.tasks.all()),
            "plan": rows(m.BusinessPlan.objects.filter(business=business)),
            "reports": rows(business.reports.all()),
            "conversations": [
                {"title": c.title, "messages": list(c.messages.values("role", "content", "created_at"))}
                for c in business.conversations.filter(user=user)
            ],
        })
    response = Response({"account": s.UserSerializer(user).data, "businesses": businesses})
    response["Content-Disposition"] = 'attachment; filename="bizpilot-data.json"'
    return response


@api_view(["POST"])
@throttle_classes([AuthThrottle])
def delete_account(request):
    user = request.user
    if user.is_staff:
        raise ValidationError({"detail": "Administrator accounts must be removed by another administrator."})
    if not user.check_password(str(request.data.get("password", ""))):
        raise ValidationError({"password": "Incorrect password."})
    try:
        with transaction.atomic():
            m.AuditLog.objects.create(actor=None, action="account.delete", target=str(user.pk), detail={})
            user.delete()
    except ProtectedError:  # a former administrator whose imports or reviews must stay attributable
        raise ValidationError({"detail": "This account has data-review history. Ask an administrator to deactivate it."})
    return Response(status=status.HTTP_204_NO_CONTENT)
