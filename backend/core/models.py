from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

VERIFY = [(x, x) for x in ["Draft", "Pending Review", "Approved", "Rejected", "Expired"]]
NON_NEGATIVE = [MinValueValidator(0)]
PERCENT = [MinValueValidator(0), MaxValueValidator(100)]


def money(digits=16, **kwargs):
    kwargs.setdefault("default", 0)
    return models.DecimalField(
        max_digits=digits, decimal_places=2, validators=NON_NEGATIVE, **kwargs
    )


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Profile(TimeStamped):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(
        max_length=24,
        choices=[("entrepreneur", "Entrepreneur"), ("owner", "Existing owner")],
        default="entrepreneur",
    )
    phone = models.CharField(max_length=32, blank=True)
    email_verified = models.BooleanField(default=False)
    consent_at = models.DateTimeField(null=True, blank=True)


class Business(TimeStamped):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="businesses")
    name = models.CharField(max_length=180)
    country = models.CharField(max_length=70, default="Nepal")
    province = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=80, blank=True)
    municipality = models.CharField(max_length=80, blank=True)
    location = models.CharField(max_length=180, blank=True)
    category = models.CharField(max_length=100, blank=True)
    industry = models.CharField(max_length=100, blank=True)
    business_type = models.CharField(max_length=100, blank=True)
    legal_structure = models.CharField(max_length=100, blank=True)
    stage = models.CharField(
        max_length=16, choices=[("new", "New"), ("existing", "Existing")], default="new"
    )
    investment_budget = money()
    available_capital = money()
    expected_employees = models.PositiveIntegerField(default=0)
    premises_type = models.CharField(
        max_length=16, choices=[("rented", "Rented"), ("owned", "Owned")], default="rented"
    )
    business_size = models.CharField(max_length=80, blank=True)
    objectives = models.TextField(blank=True)
    wizard_step = models.PositiveSmallIntegerField(default=1)

    def __str__(self):
        return self.name


class ReferenceSource(TimeStamped):
    title = models.CharField(max_length=255)
    url = models.URLField(blank=True)
    authority = models.CharField(max_length=150, blank=True)
    is_official = models.BooleanField(default=False)


class ImportBatch(TimeStamped):
    uploaded_by = models.ForeignKey(User, on_delete=models.PROTECT)
    filename = models.CharField(max_length=255)
    worksheets = models.JSONField(default=list)
    total_rows = models.PositiveIntegerField(default=0)
    warnings = models.JSONField(default=list)


class ReferenceRecord(TimeStamped):
    KIND = [(x, x) for x in ["Items", "Registration_fees", "Employment_rules", "Premises_rules"]]

    kind = models.CharField(max_length=40, choices=KIND)
    name = models.CharField(max_length=240)
    description = models.TextField(blank=True)
    authority = models.CharField(max_length=160, blank=True)
    jurisdiction = models.CharField(max_length=160, blank=True)
    business_type = models.CharField(max_length=100, blank=True)
    legal_structure = models.CharField(max_length=100, blank=True)
    location = models.CharField(max_length=180, blank=True)
    industry = models.CharField(max_length=100, blank=True)
    category = models.CharField(max_length=100, blank=True)
    # Four decimal places: statutory rates such as 8.33% must not be rounded away.
    minimum = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    typical = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    maximum = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    unit = models.CharField(max_length=60, blank=True)
    source = models.CharField(max_length=255, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    effective_date = models.DateField(null=True, blank=True)
    last_verified = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=VERIFY, default="Draft")
    worksheet = models.CharField(max_length=80, blank=True)
    row_number = models.PositiveIntegerField(default=0)
    original = models.JSONField(default=dict)
    external_key = models.CharField(max_length=300, blank=True, db_index=True)
    data_quality = models.CharField(max_length=100, blank=True)
    review_flags = models.CharField(max_length=255, blank=True)
    batch = models.ForeignKey(ImportBatch, on_delete=models.SET_NULL, null=True, blank=True)
    reviewer = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_records"
    )
    reviewer_comment = models.TextField(blank=True)

    class Meta:
        indexes = [models.Index(fields=["kind", "status", "location"])]


class Expense(TimeStamped):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="expenses")
    name = models.CharField(max_length=180)
    category = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    type = models.CharField(
        max_length=12, choices=[("startup", "Startup"), ("monthly", "Monthly")], default="startup"
    )
    quantity = money(14, default=1)
    minimum = money()
    typical = money(null=True, blank=True, default=None)
    maximum = money()
    unit = models.CharField(max_length=40, default="item")
    source = models.CharField(max_length=200, default="User-entered")
    reference = models.ForeignKey(
        ReferenceRecord, on_delete=models.SET_NULL, null=True, blank=True
    )


class StaffPlan(TimeStamped):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="staff")
    position = models.CharField(max_length=160)
    count = models.PositiveIntegerField(default=1)
    monthly_salary = money(14)
    benefits = money(14)
    overtime = money(14)
    note = models.TextField(blank=True)


class PremisesPlan(TimeStamped):
    business = models.OneToOneField(Business, on_delete=models.CASCADE, related_name="premises")
    monthly_rent = money(14)
    deposit_months = money(6)
    utilities = money(14)
    maintenance = money(14)
    annual_increase_percent = models.DecimalField(
        max_digits=6, decimal_places=2, default=0, validators=PERCENT
    )
    rental_tax = money(14)
    notes = models.TextField(blank=True)


class FinancialPlan(TimeStamped):
    business = models.OneToOneField(Business, on_delete=models.CASCADE, related_name="finance")
    revenue = money()
    variable_cost = money()
    contingency_percent = models.DecimalField(
        max_digits=6, decimal_places=2, default=0, validators=PERCENT
    )
    opening_cash = money()
    assumptions = models.JSONField(default=dict, blank=True)


class BusinessPlan(TimeStamped):
    business = models.OneToOneField(Business, on_delete=models.CASCADE, related_name="plan")
    sections = models.JSONField(default=dict)


class QuestionnaireResponse(TimeStamped):
    business = models.OneToOneField(
        Business, on_delete=models.CASCADE, related_name="questionnaire"
    )
    answers = models.JSONField(default=dict)
    completed_at = models.DateTimeField(null=True, blank=True)


class BusinessReport(TimeStamped):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="reports")
    version = models.PositiveIntegerField()
    kind = models.CharField(max_length=16)
    title = models.CharField(max_length=200)
    sections = models.JSONField(default=list)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "version"], name="unique_report_version")
        ]


class Conversation(TimeStamped):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="conversations")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="conversations")
    title = models.CharField(max_length=120)


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=10, choices=[("user", "User"), ("assistant", "Assistant")])
    content = models.TextField()
    references = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class AIUsage(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    model = models.CharField(max_length=80)
    outcome = models.CharField(max_length=32)
    latency_ms = models.PositiveIntegerField(default=0)
    prompt_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


class ComplianceTask(TimeStamped):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    due_date = models.DateField(null=True, blank=True)
    complete = models.BooleanField(default=False)
    reference = models.ForeignKey(
        ReferenceRecord, on_delete=models.SET_NULL, null=True, blank=True
    )


class Notification(TimeStamped):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.CharField(max_length=250)
    read = models.BooleanField(default=False)


class AuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=120)
    target = models.CharField(max_length=120)
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class DataReview(models.Model):
    record = models.ForeignKey(ReferenceRecord, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(User, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=VERIFY)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
