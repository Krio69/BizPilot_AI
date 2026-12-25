"""Role separation and the administrator dashboard APIs."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework.test import APIClient

from . import models as m
from .test_platform import PASSWORD, Base

ADMIN_GETS = [
    "dashboard/overview/", "dashboard/user-growth/", "dashboard/user-distribution/",
    "dashboard/business-distribution/", "dashboard/platform-activity/", "dashboard/activity/",
    "dashboard/data/", "dashboard/system/", "users/", "businesses/",
]


class AccessTests(Base):
    def paths(self):
        return ADMIN_GETS + [f"users/{self.other.pk}/", f"businesses/{self.business.pk}/"]

    def test_normal_users_get_403_and_anonymous_401(self):
        for path in self.paths():
            self.assertEqual(self.client.get(f"/api/admin/{path}").status_code, 403, path)
        response = self.client.patch(f"/api/admin/users/{self.other.pk}/", {"role": "administrator"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.get(pk=self.other.pk).is_staff)
        for path in self.paths():
            self.assertEqual(APIClient().get(f"/api/admin/{path}").status_code, 401, path)

    def test_administrators_can_read_everything(self):
        self.client.force_authenticate(self.admin)
        for path in self.paths():
            self.assertEqual(self.client.get(f"/api/admin/{path}").status_code, 200, path)

    def test_login_reports_the_server_side_role(self):
        for username, role in (("root", "administrator"), ("asha", "entrepreneur")):
            data = APIClient().post("/api/auth/login/", {"username": username, "password": PASSWORD}).data
            self.assertEqual(data["user"]["role"], role)


class AnalyticsTests(Base):
    def get(self, path, **params):
        self.client.force_authenticate(self.admin)
        return self.client.get(f"/api/admin/{path}", params).data

    def test_counts_come_from_the_database(self):
        User.objects.filter(pk=self.other.pk).update(is_active=False, date_joined=timezone.now() - timedelta(days=400))
        m.Profile.objects.create(user=self.owner, role="owner")
        self.business.industry, self.business.district = "Hospitality", "Lalitpur"
        self.business.save()
        m.Business.objects.create(owner=self.owner, name="Two", industry="hospitality ")
        m.QuestionnaireResponse.objects.create(business=self.business, completed_at=timezone.now())

        data = self.get("dashboard/overview/")
        self.assertEqual(data["users"], {"total": 3, "active": 2, "inactive": 1, "administrators": 1,
                                         "new_today": 2, "new_week": 2, "new_month": 2})
        self.assertEqual((data["businesses"], data["completed_setups"]), (2, 1))
        spread = self.get("dashboard/business-distribution/")
        self.assertEqual([x["count"] for x in spread["industry"]], [2])
        self.assertEqual({x["name"] for x in spread["district"]}, {"Lalitpur", "Not specified"})
        self.assertEqual({x["name"]: x["count"] for x in self.get("dashboard/user-distribution/")},
                         {"Entrepreneurs": 1, "Existing business owners": 1, "Administrators": 1})
        for period, size in (("day", 30), ("week", 12), ("month", 12)):
            growth = self.get("dashboard/user-growth/", period=period)
            self.assertEqual(len(growth["points"]), size, period)
            self.assertEqual((growth["new_in_range"], growth["points"][-1]["total"]), (2, 3), period)
        kinds = {event["type"] for event in self.get("dashboard/activity/", limit=50)}
        self.assertLessEqual({"User registration", "Business profile created", "Business setup completed"}, kinds)

    def test_empty_platform_reports_nothing_rather_than_inventing(self):
        m.Business.objects.all().delete()
        self.assertEqual(self.get("dashboard/business-distribution/")["industry"], [])
        self.assertEqual(self.get("dashboard/platform-activity/"), [])
        self.assertEqual(self.get("dashboard/data/")["total"], 0)

    def test_bad_parameters_are_rejected(self):
        self.client.force_authenticate(self.admin)
        for path in ("dashboard/user-growth/?period=year", "dashboard/activity/?limit=x", "users/?role=x",
                     "users/?joined_from=yesterday", "businesses/?setup=x"):
            self.assertEqual(self.client.get(f"/api/admin/{path}").status_code, 400, path)

    def test_user_and_business_filters(self):
        User.objects.filter(pk=self.other.pk).update(first_name="Bishnu", is_active=False)
        self.assertEqual(self.get("users/", search="bish")["count"], 1)
        self.assertEqual(self.get("users/", role="administrator")["results"][0]["username"], "root")
        self.assertEqual(self.get("users/", status="inactive")["count"], 1)
        tomorrow = str(timezone.localdate() + timedelta(days=1))
        self.assertEqual(self.get("users/", joined_from=tomorrow)["count"], 0)
        self.assertEqual(self.get("businesses/", search="momo", setup="incomplete")["count"], 1)
        detail = self.get(f"users/{self.owner.pk}/")
        self.assertEqual(detail["businesses"][0]["name"], "Momo House")
        self.assertIn("setup_progress", detail["businesses"][0])

    def test_user_list_does_not_query_per_row(self):
        self.client.force_authenticate(self.admin)
        with self.assertNumQueries(2):
            self.client.get("/api/admin/users/")
        with self.assertNumQueries(2):
            self.client.get("/api/admin/businesses/")


class RoleChangeTests(Base):
    def patch(self, user, **data):
        return self.client.patch(f"/api/admin/users/{user.pk}/", data, format="json")

    def test_superuser_can_promote_and_demote_and_it_is_logged(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.patch(self.other, role="administrator").data["role"], "administrator")
        self.assertEqual(self.patch(self.other, role="owner").data["role"], "owner")
        self.assertEqual(m.AuditLog.objects.filter(action="user.role").count(), 2)

    def test_nobody_can_change_their_own_access(self):
        self.client.force_authenticate(self.admin)
        for data in ({"role": "entrepreneur"}, {"is_active": False}):
            self.assertEqual(self.patch(self.admin, **data).status_code, 403)
        self.assertTrue(User.objects.get(pk=self.admin.pk).is_staff)

    def test_ordinary_staff_cannot_grant_or_remove_administrator_access(self):
        staff = User.objects.create_user("helper", password=PASSWORD, is_staff=True)
        self.client.force_authenticate(staff)
        self.assertEqual(self.patch(self.other, role="administrator").status_code, 403)
        self.assertEqual(self.patch(self.admin, is_active=False).status_code, 403)
        self.assertEqual(self.patch(self.other, role="owner").status_code, 200)

    def test_former_reviewer_cannot_crash_account_deletion(self):
        m.ImportBatch.objects.create(uploaded_by=self.other, filename="x.xlsx")
        self.client.force_authenticate(self.other)
        response = self.client.post("/api/auth/delete-account/", {"password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(User.objects.filter(pk=self.other.pk).exists())


class OwnerDashboardTests(Base):
    def test_shows_only_the_owners_own_progress(self):
        m.ComplianceTask.objects.create(business=self.business, title="Register", complete=True)
        data = self.client.get(self.url("dashboard/")).data
        self.assertEqual(data["compliance"], {"total": 1, "done": 1})
        self.assertFalse(data["setup"]["completed"])
        self.assertIn("Completed: Register", [x["text"] for x in data["activity"]])
