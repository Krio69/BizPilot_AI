from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from rest_framework.routers import DefaultRouter

from . import accounts as a
from . import admin_api as adm
from . import admin_dashboard as board
from . import spa
from . import views as v

router = DefaultRouter()
for name, view in [
    ("businesses", v.BusinessView), ("expenses", v.ExpenseView), ("staff", v.StaffView),
    ("premises", v.PremisesView), ("financial-plans", v.FinanceView), ("plans", v.PlanView),
    ("tasks", v.TaskView), ("references", v.ReferenceView), ("batches", v.BatchView),
]:
    router.register(name, view, basename=name)

auth = [
    path("register/", a.register), path("login/", a.login), path("logout/", a.logout), path("me/", a.me),
    path("password-reset/", a.password_reset), path("password-reset/confirm/", a.password_reset_confirm),
    path("change-password/", a.change_password), path("verify-email/", a.verify_email),
    path("resend-verification/", a.resend_verification), path("export/", a.export_data),
    path("delete-account/", a.delete_account),
]
business = [
    path("summary/", v.summary), path("dashboard/", v.business_dashboard),
    path("questionnaire/", v.questionnaire_view), path("starter-checklist/", v.starter_checklist),
    path("generate-plan/", v.generate_plan), path("plan.pdf", v.plan_pdf),
    path("reports/", v.report_list), path("advisor/", v.advisor),
    path("conversations/", v.conversations), path("conversations/<int:conversation_id>/", v.conversation_detail),
]
administration = [
    path("import/", adm.import_excel), path("review/bulk/", adm.bulk_review), path("review/<int:pk>/", adm.review),
    path("stats/", adm.stats), path("quality/", adm.quality), path("audit/", adm.audit_log),
    path("users/", board.users), path("users/<int:pk>/", board.user_detail),
    path("businesses/", board.businesses), path("businesses/<int:pk>/", board.business_detail),
    path("dashboard/overview/", board.overview), path("dashboard/user-growth/", board.user_growth),
    path("dashboard/user-distribution/", board.user_distribution),
    path("dashboard/business-distribution/", board.business_distribution),
    path("dashboard/platform-activity/", board.platform_activity), path("dashboard/activity/", board.activity),
    path("dashboard/data/", board.data_summary), path("dashboard/system/", board.system),
]

urlpatterns = [
    path("api/auth/", include(auth)),
    path("api/businesses/<int:pk>/", include(business)),
    path("api/reports/<int:pk>/", v.report_detail),
    path("api/reports/<int:pk>/report.pdf", v.report_pdf),
    path("api/admin/", include(administration)),
    path("api/health/", adm.health),
    path("api/notifications/", v.notifications),
    path("api/", include(router.urls)),
]

if settings.ADMIN_SITE_ENABLED:
    urlpatterns.insert(0, path("django-admin/", admin.site.urls))
if settings.SERVE_FRONTEND:
    urlpatterns.append(re_path(r"^(?!api/|django-admin/|static/|assets/).*$", spa.index))
