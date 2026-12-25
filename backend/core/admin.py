from django.contrib import admin

from . import models as m

for model in [
    m.Profile, m.Business, m.ReferenceSource, m.ImportBatch, m.Expense, m.StaffPlan,
    m.PremisesPlan, m.FinancialPlan, m.BusinessPlan, m.ComplianceTask, m.Notification,
    m.QuestionnaireResponse, m.BusinessReport,
]:
    admin.site.register(model)


@admin.register(m.ReferenceRecord)
class ReferenceRecordAdmin(admin.ModelAdmin):
    """Approval happens only through the review screen, which checks sources and records who decided."""

    list_display = ("name", "kind", "status", "location", "last_verified")
    list_filter = ("status", "kind")
    search_fields = ("name", "category")
    workflow_fields = ("status", "reviewer", "reviewer_comment", "last_verified", "original", "external_key")

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.status == "Approved":
            return [field.name for field in self.model._meta.fields]
        return self.workflow_fields


@admin.register(m.AuditLog, m.DataReview, m.AIUsage)
class ReadOnlyAdmin(admin.ModelAdmin):
    """History records must not be edited or removed through the admin."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
