from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from . import models as m
from .finance import to_decimal
from .questionnaire import STRUCTURES
from .references import is_official

ASSUMPTION_KEYS = ("revenue_low", "revenue_high", "reported_monthly_expenses")


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, max_length=128)
    role = serializers.ChoiceField(choices=["entrepreneur", "owner"], write_only=True, default="entrepreneur")
    accept_terms = serializers.BooleanField(write_only=True, default=False)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password", "first_name", "last_name", "role", "accept_terms"]

    def validate_email(self, value):
        value = value.strip().lower()
        if value and User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("This email address is already registered.")
        return value

    def validate(self, data):
        if not data.get("accept_terms"):
            raise serializers.ValidationError({"accept_terms": "Accept the terms and privacy notice to continue."})
        user = User(username=data.get("username", ""), email=data.get("email", ""))
        try:
            validate_password(data["password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        return data

    @transaction.atomic
    def create(self, data):
        role = data.pop("role")
        data.pop("accept_terms")
        user = User.objects.create_user(password=data.pop("password"), **data)
        m.Profile.objects.create(user=user, role=role, consent_at=timezone.now())
        return user


class UserSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    email_verified = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "role", "email_verified"]
        read_only_fields = ["username"]

    def get_role(self, user):
        if user.is_staff:
            return "administrator"
        return m.Profile.objects.get_or_create(user=user)[0].role

    def get_email_verified(self, user):
        return m.Profile.objects.get_or_create(user=user)[0].email_verified

    def validate_email(self, value):
        value = value.strip().lower()
        if value and User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("This email address is already registered.")
        return value

    def update(self, user, data):
        if "email" in data and data["email"] != user.email:
            if not user.check_password(str(self.initial_data.get("current_password", ""))):
                raise serializers.ValidationError({"current_password": "Enter your password to change the email address."})
            m.Profile.objects.filter(user=user).update(email_verified=False)
        return super().update(user, data)


def build(model_class, readonly=()):
    meta = type("Meta", (), {"model": model_class, "fields": "__all__", "read_only_fields": readonly})
    return type(f"{model_class.__name__}Serializer", (serializers.ModelSerializer,), {"Meta": meta})


class ApprovedReferenceMixin:
    def validate_reference(self, value):
        if value is not None and value.status != "Approved":
            raise serializers.ValidationError("Only approved reference records can be linked.")
        return value


def source_label(reference, minimum, maximum):
    """Say where a cost figure came from."""
    if reference is None:
        return "User-entered"
    low = reference.minimum if reference.minimum is not None else reference.maximum
    high = reference.maximum if reference.maximum is not None else reference.minimum
    if low is not None and (minimum, maximum) == (low, high):
        return f"Approved reference #{reference.pk} ({reference.data_quality or 'confidence not stated'})"[:200]
    return f"User-entered, based on reference #{reference.pk}"


class ExpenseSerializer(ApprovedReferenceMixin, build(m.Expense, readonly=("source",))):
    def validate_quantity(self, value):
        if value > 1_000_000:
            raise serializers.ValidationError("Quantity must be 1,000,000 or less.")
        return value

    def create(self, data):
        data["source"] = source_label(data.get("reference"), data.get("minimum", 0), data.get("maximum", 0))
        return super().create(data)

    def update(self, instance, data):
        current = lambda key: data.get(key, getattr(instance, key))  # noqa: E731
        data["source"] = source_label(current("reference"), current("minimum"), current("maximum"))
        return super().update(instance, data)

    def validate(self, data):
        current = lambda key: data.get(key, getattr(self.instance, key, None))  # noqa: E731
        low, high, typical = current("minimum"), current("maximum"), current("typical")
        if low is not None and high is not None and low > high:
            raise serializers.ValidationError({"maximum": "Maximum cost must not be below the minimum."})
        if typical is not None and not (low or 0) <= typical <= (high or 0):
            raise serializers.ValidationError({"typical": "Typical cost must be between minimum and maximum."})
        return data


class TaskSerializer(ApprovedReferenceMixin, build(m.ComplianceTask)):
    pass


class BusinessSerializer(build(m.Business, readonly=("owner",))):
    def validate_legal_structure(self, value):
        # An older free-text value may be saved unchanged, but new values must come from the list.
        if value and value not in STRUCTURES and value != getattr(self.instance, "legal_structure", None):
            raise serializers.ValidationError("Choose one of the listed legal structures.")
        return value

StaffSerializer = build(m.StaffPlan)
PremisesSerializer = build(m.PremisesPlan)


class FinancialSerializer(build(m.FinancialPlan)):
    def validate_assumptions(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict) or len(value) > 20:
            raise serializers.ValidationError("Expected an object of named assumptions.")
        for key, item in value.items():
            if key not in ASSUMPTION_KEYS:
                raise serializers.ValidationError(f"Unknown assumption: {str(key)[:40]}")
            if item not in (None, "") and (isinstance(item, (dict, list, bool)) or to_decimal(item) is None
                                           or to_decimal(item) >= 10**12):
                raise serializers.ValidationError(f"{key} must be a number of zero or more.")
        return value


class PlanSerializer(build(m.BusinessPlan)):
    def validate_sections(self, value):
        valid = isinstance(value, dict) and len(value) <= 30 and all(
            isinstance(text, str) and len(text) <= 10000 and len(name) <= 100 for name, text in value.items())
        if not valid:
            raise serializers.ValidationError("Expected section names with text of up to 10,000 characters.")
        return value


BatchSerializer = build(m.ImportBatch)
NotificationSerializer = build(m.Notification)


class ReferenceSerializer(build(m.ReferenceRecord, readonly=("reviewer", "batch", "worksheet", "row_number", "original", "status"))):
    official = serializers.SerializerMethodField()

    def get_official(self, record):
        return is_official(record)

    def to_representation(self, record):
        data = super().to_representation(record)
        request = self.context.get("request")
        if not (request and request.user.is_staff):
            for key in ("original", "reviewer", "reviewer_comment", "batch", "external_key"):
                data.pop(key, None)
        return data


class ReportSerializer(build(m.BusinessReport)):
    pass


class ConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Conversation
        fields = ["id", "business", "title", "created_at", "updated_at"]


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = m.Message
        fields = ["id", "role", "content", "references", "created_at"]
