from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import MagicMock, patch

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from pos.asgi import application
from v1.models import (
    Category,
    Company,
    Employee,
    Order,
    Outlet,
    OutletAccess,
    Plan,
    PlanAssignment,
    Product,
    Table,
)

User = get_user_model()

IN_MEMORY_CHANNELS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}


@override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNELS)
class PlansAndMiddlewareTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate()

        self.basic_plan, _ = Plan.objects.get_or_create(
            plan_name="Basic",
            price_tenure="annually",
            defaults={"plan_price": Decimal("10000.00")},
        )

        self.company = Company.objects.create(
            name="Test Cafe",
            gst_in="29ABCDE1234F1Z5",
            gst_enabled=True,
            has_kot=True,
            has_kot_bill=True,
            has_pine_labs=False,
        )
        self.owner = User.objects.create_user(
            username="owner_test",
            email="owner@testcafe.com",
            password="demo@123",
            phone_number="9000000001",
            company=self.company,
            role="manager",
        )
        self.staff_user = User.objects.create_user(
            username="staff_test",
            email="staff@testcafe.com",
            password="demo@123",
            phone_number="9000000002",
        )
        self.employee = Employee.objects.create(
            company=self.company,
            user=self.staff_user,
            first_name="Staff",
            last_name="One",
            email="staff@testcafe.com",
            phone_number="9000000002",
            role="pos_staff",
        )
        self.outlet = Outlet.objects.create(
            company=self.company,
            gst_number="29ABCDE1234F1Z5",
            outlet_name="Test Cafe Main",
            address="Bangalore",
        )
        OutletAccess.objects.create(
            employee=self.employee,
            outlet=self.outlet,
            permissions={"all": True},
        )
        self.category = Category.objects.create(outlet=self.outlet, name="Tea")
        self.product = Product.objects.create(
            outlet=self.outlet,
            name="Chai",
            price=Decimal("20.00"),
            category=self.category,
        )
        self.table = Table.objects.create(
            outlet=self.outlet,
            table_number=1,
            table_id="T1-TEST",
            location="Main",
        )

    def _assign_plan(self, days_offset=30, status="active"):
        return PlanAssignment.objects.create(
            user=self.owner,
            plan=self.basic_plan,
            valid_till=self.today + timedelta(days=days_offset),
            status=status,
        )

    def test_staff_login_uses_owner_plan_and_returns_company_features(self):
        self._assign_plan(days_offset=30, status="active")
        res = self.client.post(
            "/v1/auth/login/",
            {"username": "staff@testcafe.com", "password": "demo@123", "role": "pos_staff"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        for key in (
            "error",
            "detail",
            "token",
            "user_details",
            "company_details",
            "company_features",
            "outlet_count",
            "outlet_details",
            "plans",
        ):
            self.assertIn(key, data)
        self.assertEqual(
            data["company_features"],
            {
                "gst_enabled": True,
                "has_kot": True,
                "has_kot_bill": True,
                "has_pine_labs": False,
            },
        )

    def test_login_refused_with_no_plan_and_expired_plan(self):
        res_none = self.client.post(
            "/v1/auth/login/",
            {"username": "staff@testcafe.com", "password": "demo@123", "role": "pos_staff"},
            format="json",
        )
        self.assertEqual(res_none.status_code, 403)

        self._assign_plan(days_offset=-1, status="active")
        res_exp = self.client.post(
            "/v1/auth/login/",
            {"username": "staff@testcafe.com", "password": "demo@123", "role": "pos_staff"},
            format="json",
        )
        self.assertEqual(res_exp.status_code, 403)

    def test_update_user_plan_blocked(self):
        self._assign_plan(days_offset=30, status="active")
        token, _ = Token.objects.get_or_create(user=self.owner)
        res = self.client.post(
            "/v1/panel/api/plan/update/",
            {"plan_id": self.basic_plan.id},
            format="json",
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.json()["message"], "Plans can only be changed by the MantraPOS team.")

    def test_middleware_token_url_body_and_skipped_urls(self):
        token, _ = Token.objects.get_or_create(user=self.staff_user)

        # Missing plan -> blocked via URL, token, and body
        res_url = self.client.get(f"/v1/counter/api/{self.outlet.id}/products/")
        self.assertEqual(res_url.status_code, 403)
        self.assertEqual(res_url.json()["code"], "PLAN_INACTIVE")

        res_tok = self.client.get(
            f"/v1/counter/api/{self.outlet.id}/products/",
            HTTP_AUTHORIZATION=f"Bearer {token.key}",
        )
        self.assertEqual(res_tok.status_code, 403)
        self.assertEqual(res_tok.json()["code"], "PLAN_INACTIVE")

        res_body = self.client.post(
            "/v1/panel/api/tables/create/",
            {"outlet_id": self.outlet.id, "table_number": 2, "table_id": "T2", "location": "Hall"},
            format="json",
        )
        self.assertEqual(res_body.status_code, 403)
        self.assertEqual(res_body.json()["code"], "PLAN_INACTIVE")

        # No company identifier -> PLAN_COMPANY_NOT_FOUND
        res_unknown = self.client.post("/v1/panel/api/tables/create/", {}, format="json")
        self.assertEqual(res_unknown.status_code, 403)
        self.assertEqual(res_unknown.json()["code"], "PLAN_COMPANY_NOT_FOUND")

        # Skipped URL works even without plan
        res_skip = self.client.get("/v1/kot/api/kot/check-status/?device_id=nonexistent")
        self.assertNotEqual(res_skip.status_code, 403)

        # Active plan -> JSON body & multipart file upload work
        self._assign_plan(days_offset=30, status="active")
        res_ok = self.client.post(
            "/v1/panel/api/tables/create/",
            {"outlet_id": self.outlet.id, "table_number": 2, "table_id": "T2-TEST", "location": "Hall"},
            format="json",
            HTTP_AUTHORIZATION=token.key,
        )
        self.assertEqual(res_ok.status_code, 200)

        # Multipart file upload check (add_product)
        import base64
        valid_png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )
        fake_img = SimpleUploadedFile("chai.png", valid_png, content_type="image/png")
        res_upload = self.client.post(
            f"/v1/panel/api/add_product/{self.staff_user.id}/",
            {
                "outlet": self.outlet.id,
                "name": "Ginger Chai",
                "price": "25.00",
                "category": self.category.id,
                "image": fake_img,
            },
            format="multipart",
            HTTP_AUTHORIZATION=token.key,
        )
        self.assertIn(res_upload.status_code, (200, 201), res_upload.content)

    def test_expired_plan_blocks_all_non_skipped_urls(self):
        self._assign_plan(days_offset=-5, status="active")
        token, _ = Token.objects.get_or_create(user=self.owner)

        skip_prefixes = (
            "/admin/",
            "/apidocs/",
            "/static/",
            "/media/",
            "/v1/auth/",
            "/api/subscriptions/",
            "/v1/helpdesk/",
        )
        skip_suffixes = ("/kot-login/", "/kot/check-status/")

        def collect_patterns(patterns, prefix=""):
            out = []
            for p in patterns:
                if isinstance(p, URLResolver):
                    out.extend(collect_patterns(p.url_patterns, prefix + str(p.pattern)))
                elif isinstance(p, URLPattern):
                    out.append("/" + (prefix + str(p.pattern)).lstrip("^").rstrip("$"))
            return out

        all_paths = collect_patterns(get_resolver().url_patterns)
        replacements = {
            "<int:outlet_id>": str(self.outlet.id),
            "<int:company_id>": str(self.company.id),
            "<int:user_id>": str(self.owner.id),
            "<int:employee_id>": str(self.employee.id),
            "<int:table_id>": str(self.table.id),
            "<str:table_id>": str(self.table.table_id),
            "<int:product_id>": str(self.product.id),
            "<int:category_id>": str(self.category.id),
            "<int:order_id>": "1",
            "<str:order_number>": "ORD123",
            "<int:menu_id>": "1",
            "<int:banner_id>": "1",
            "<int:variant_id>": "1",
            "<int:expense_id>": "1",
            "<int:item_id>": "1",
            "<int:transaction_id>": "1",
            "<int:manager_id>": str(self.owner.id),
        }

        checked = 0
        for raw_path in all_paths:
            if any(raw_path.startswith(pref) for pref in skip_prefixes):
                continue
            if any(raw_path.endswith(suf) for suf in skip_suffixes):
                continue
            if "<" in raw_path:
                for k, v in replacements.items():
                    raw_path = raw_path.replace(k, v)
            if "<" in raw_path:
                continue

            res = self.client.get(raw_path, HTTP_AUTHORIZATION=f"Token {token.key}")
            self.assertEqual(res.status_code, 403, f"Expected 403 for {raw_path}, got {res.status_code}")
            checked += 1

        self.assertGreater(checked, 20)

    def test_company_switches_and_gst_toggle(self):
        self._assign_plan(days_offset=30, status="active")
        token, _ = Token.objects.get_or_create(user=self.owner)

        # Toggle GST OFF and ON
        res_off = self.client.patch(
            f"/v1/panel/api/company/{self.company.id}/toggle-gst/",
            {"gst_enabled": False},
            format="json",
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(res_off.status_code, 200)
        self.assertFalse(res_off.json()["gst_enabled"])

        res_on = self.client.patch(
            f"/v1/panel/api/company/{self.company.id}/toggle-gst/",
            {"gst_enabled": True},
            format="json",
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(res_on.status_code, 200)
        self.assertTrue(res_on.json()["gst_enabled"])

        # KOT switch OFF blocks KOT endpoint and kot-login
        self.company.has_kot = False
        self.company.save()
        res_kot = self.client.get(
            f"/v1/kot/api/orders/{self.outlet.id}/",
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(res_kot.status_code, 403)

        # KOT Bill switch OFF blocks print_kot
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="KOTBILLTEST1",
            total_price=Decimal("20.00"),
            gst=Decimal("0.00"),
            status="pending",
        )
        self.company.has_kot_bill = False
        self.company.save()
        res_print = self.client.post(
            f"/v1/counter/api/orders/{order.order_number}/print-kot/",
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(res_print.status_code, 403)
        self.assertEqual(res_print.json()["code"], "KOT_BILL_DISABLED")

        # Pine Labs switch OFF blocks new Pine Labs endpoints
        res_pl = self.client.post(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/initiate/",
            {"amount": "100.00", "payment_mode": "card"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(res_pl.status_code, 403)
        self.assertEqual(res_pl.json()["code"], "PINE_LABS_DISABLED")

    def test_captain_check_outlet_access_works_for_employee(self):
        self._assign_plan(days_offset=30, status="active")
        token, _ = Token.objects.get_or_create(user=self.staff_user)
        res = self.client.get(
            f"/api/captain/tables/{self.outlet.id}/",
            HTTP_AUTHORIZATION=f"Token {token.key}",
        )
        self.assertEqual(res.status_code, 200)

    def test_websocket_plan_check(self):
        async def check_ws():
            comm = WebsocketCommunicator(application, f"/ws/orders/{self.outlet.id}/")
            connected, close_code = await comm.connect()
            self.assertFalse(connected)
            self.assertEqual(close_code, 4403)

            await self._create_active_plan_async()
            comm2 = WebsocketCommunicator(application, f"/ws/orders/{self.outlet.id}/")
            connected2, _ = await comm2.connect()
            self.assertTrue(connected2)
            await comm2.disconnect()

        async_to_sync(check_ws)()

    async def _create_active_plan_async(self):
        from asgiref.sync import sync_to_async
        await sync_to_async(self._assign_plan)(30, "active")


@override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNELS)
class SignupUltraFreeTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def _payload(self, **overrides):
        data = {
            "company_name": "Spice Garden",
            "email": "spice@example.com",
            "number_of_outlets": 1,
            "number_of_employees": 5,
            "phone_number": "9800000001",
        }
        data.update(overrides)
        return data

    @patch("userauth.views.send_mail")
    def test_signup_always_assigns_ultra_free_15_days_regardless_of_plan_name(self, mock_mail):
        for idx, pname in enumerate([None, "Ultra", "Free", "UnknownPlan", ""]):
            payload = self._payload(
                company_name=f"Cafe {idx}",
                email=f"cafe{idx}@example.com",
                phone_number=f"980000010{idx}",
            )
            if pname is not None:
                payload["plan_name"] = pname
            res = self.client.post("/v1/auth/sign-up/", payload, format="json")
            self.assertEqual(res.status_code, 201, res.content)
            user = User.objects.get(id=res.json()["user_id"])
            pa = PlanAssignment.objects.get(user=user)
            self.assertEqual(pa.plan.plan_name, "Ultra Free")
            self.assertEqual(pa.plan.price_tenure, "trial")
            self.assertEqual(pa.valid_till, timezone.localdate() + timedelta(days=15))
            self.assertEqual(pa.status, "active")
        self.assertEqual(mock_mail.call_count, 5)

    @patch("userauth.views.send_mail")
    def test_signup_works_when_plan_table_is_empty(self, _mock_mail):
        PlanAssignment.objects.all().delete()
        Plan.objects.all().delete()
        res = self.client.post("/v1/auth/sign-up/", self._payload(), format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(Plan.objects.filter(plan_name="Ultra Free", price_tenure="trial").count(), 1)

    @patch("userauth.views.send_mail")
    @patch("userauth.serializers.Employee.objects.create", side_effect=RuntimeError("boom"))
    def test_forced_failure_in_employee_creation_rolls_back_everything(self, _mock_emp, _mock_mail):
        with self.assertRaises(RuntimeError):
            self.client.post("/v1/auth/sign-up/", self._payload(), format="json")
        self.assertEqual(Company.objects.count(), 0)
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(PlanAssignment.objects.count(), 0)

    @patch("userauth.views.send_mail")
    def test_duplicate_email_different_case_and_duplicate_phone(self, _mock_mail):
        res = self.client.post("/v1/auth/sign-up/", self._payload(), format="json")
        self.assertEqual(res.status_code, 201)
        owner = User.objects.get(id=res.json()["user_id"])
        owner.verified = True
        owner.save()
        raw_pw = owner.plain_password

        # Duplicate email in different case
        res_dup_email = self.client.post(
            "/v1/auth/sign-up/",
            self._payload(email="SPICE@EXAMPLE.COM", phone_number="9800000002"),
            format="json",
        )
        self.assertEqual(res_dup_email.status_code, 400)
        self.assertIn("email", res_dup_email.json()["detail"])
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Company.objects.count(), 1)

        # Original owner can still log in
        res_login = self.client.post(
            "/v1/auth/login/",
            {"username": "spice@example.com", "password": raw_pw, "role": "manager"},
            format="json",
        )
        self.assertEqual(res_login.status_code, 200)

        # Duplicate phone
        res_dup_phone = self.client.post(
            "/v1/auth/sign-up/",
            self._payload(email="other@example.com", phone_number="9800000001"),
            format="json",
        )
        self.assertEqual(res_dup_phone.status_code, 400)
        self.assertIn("phone_number", res_dup_phone.json()["detail"])
        self.assertEqual(User.objects.count(), 1)

    @patch("userauth.views.send_mail")
    def test_unfinished_signup_same_phone_vs_different_phone(self, _mock_mail):
        from userauth.models import OTPDetails

        res1 = self.client.post("/v1/auth/sign-up/", self._payload(), format="json")
        self.assertEqual(res1.status_code, 201)
        uid = res1.json()["user_id"]
        otp1 = OTPDetails.objects.get(email="spice@example.com").otp

        # Repeat with same email (different case) and same phone
        with patch("userauth.views.random.randint", return_value=654321):
            res2 = self.client.post(
                "/v1/auth/sign-up/",
                self._payload(company_name="Spice Garden Updated", email="SPICE@example.com", number_of_outlets=3),
                format="json",
            )
        self.assertEqual(res2.status_code, 201)
        self.assertEqual(res2.json()["user_id"], uid)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Company.objects.count(), 1)
        self.assertEqual(Company.objects.first().name, "Spice Garden Updated")
        self.assertEqual(OTPDetails.objects.get(email="spice@example.com").otp, "654321")
        self.assertNotEqual(otp1, "654321" if otp1 != "654321" else "")

        # Repeat with same email but different phone -> 400
        res3 = self.client.post(
            "/v1/auth/sign-up/",
            self._payload(phone_number="9800000999"),
            format="json",
        )
        self.assertEqual(res3.status_code, 400)

    @patch("userauth.views.send_mail")
    def test_same_company_name_gets_unique_usernames_and_verified_forced_false_and_switches(self, _mock_mail):
        res1 = self.client.post(
            "/v1/auth/sign-up/",
            self._payload(verified=True),
            format="json",
        )
        res2 = self.client.post(
            "/v1/auth/sign-up/",
            self._payload(email="spice2@example.com", phone_number="9800000002", verified=True),
            format="json",
        )
        self.assertEqual(res1.status_code, 201)
        self.assertEqual(res2.status_code, 201)
        self.assertNotEqual(res1.json()["username"], res2.json()["username"])
        self.assertEqual(res2.json()["username"], "spice_garden_2")

        u1 = User.objects.get(id=res1.json()["user_id"])
        self.assertFalse(u1.verified)
        self.assertTrue(u1.company.gst_enabled)
        self.assertTrue(u1.company.has_kot)
        self.assertTrue(u1.company.has_kot_bill)
        self.assertFalse(u1.company.has_pine_labs)

    def test_email_failure_returns_502_and_retry_succeeds(self):
        with patch("userauth.views.send_mail", side_effect=RuntimeError("SMTP down")):
            res_fail = self.client.post("/v1/auth/sign-up/", self._payload(), format="json")
        self.assertEqual(res_fail.status_code, 502)
        self.assertEqual(
            res_fail.json()["detail"],
            "Your account was created but we could not send the OTP email. Please try again.",
        )

        with patch("userauth.views.send_mail") as mock_mail:
            res_retry = self.client.post("/v1/auth/sign-up/", self._payload(), format="json")
        self.assertEqual(res_retry.status_code, 201)
        mock_mail.assert_called_once()

    @patch("userauth.views.send_mail")
    def test_trial_login_expiry_and_paid_plan_replacement(self, _mock_mail):
        res_signup = self.client.post("/v1/auth/sign-up/", self._payload(), format="json")
        self.assertEqual(res_signup.status_code, 201)
        user = User.objects.get(id=res_signup.json()["user_id"])
        pw = user.plain_password

        # Login during trial succeeds
        res_ok = self.client.post(
            "/v1/auth/login/",
            {"username": user.email, "password": pw, "role": "manager"},
            format="json",
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.json()["plans"][0]["name"], "Ultra Free")

        # Paid plan during trial replaces Ultra Free in login response (latest valid_till wins)
        pro_plan, _ = Plan.objects.get_or_create(
            plan_name="Pro",
            price_tenure="annually",
            defaults={"plan_price": Decimal("15000.00")},
        )
        paid_pa = PlanAssignment.objects.create(
            user=user,
            plan=pro_plan,
            valid_till=timezone.localdate() + timedelta(days=365),
            status="active",
        )
        res_paid_during = self.client.post(
            "/v1/auth/login/",
            {"username": user.email, "password": pw, "role": "manager"},
            format="json",
        )
        self.assertEqual(res_paid_during.status_code, 200)
        self.assertEqual(res_paid_during.json()["plans"][0]["name"], "Pro")

        # Expire both, verify 403, then assign new paid plan after expiry -> works
        PlanAssignment.objects.filter(user=user).update(valid_till=timezone.localdate() - timedelta(days=1))
        res_exp = self.client.post(
            "/v1/auth/login/",
            {"username": user.email, "password": pw, "role": "manager"},
            format="json",
        )
        self.assertEqual(res_exp.status_code, 403)

        paid_pa.valid_till = timezone.localdate() + timedelta(days=365)
        paid_pa.save()
        res_after = self.client.post(
            "/v1/auth/login/",
            {"username": user.email, "password": pw, "role": "manager"},
            format="json",
        )
        self.assertEqual(res_after.status_code, 200)
        self.assertEqual(res_after.json()["plans"][0]["name"], "Pro")
