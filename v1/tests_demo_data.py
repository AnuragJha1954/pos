import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from v1.management.commands.reset_demo_data import Command, DEMO_PASSWORD
from v1.models import (
    Category,
    Company,
    Employee,
    Menu,
    Order,
    Outlet,
    Product,
    Table,
)
from v1.order_status import KITCHEN_STATUSES
from qr.models import SpecialMenu

User = get_user_model()

TEST_CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
}


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class DemoDataCommandTests(TestCase):
    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_media.cleanup)
        self.media_override = override_settings(MEDIA_ROOT=self.temp_media.name)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)
        self.client = APIClient()
        self.cmd = Command()

    def test_1_self_check_with_and_without_live_orders(self):
        self.cmd.seed_database(no_live_orders=False)
        self.assertEqual(Company.objects.count(), 1)
        self.assertEqual(Outlet.objects.count(), 1)
        self.assertEqual(Employee.objects.count(), 8)
        self.assertEqual(Product.objects.count(), 130)
        self.assertEqual(Category.objects.count(), 13)
        self.assertEqual(Menu.objects.count(), 3)
        self.assertEqual(SpecialMenu.objects.count(), 3)
        self.assertEqual(Table.objects.count(), 15)
        self.assertEqual(Order.objects.filter(status__in=KITCHEN_STATUSES).count(), 8)

        self.cmd.seed_database(no_live_orders=True)
        self.assertEqual(Order.objects.filter(status__in=KITCHEN_STATUSES).count(), 0)
        self.assertTrue(all(t.status == "empty" and t.current_order is None for t in Table.objects.all()))

    def test_2_running_twice_creates_no_duplicates(self):
        self.cmd.seed_database(no_live_orders=False)
        self.cmd.seed_database(no_live_orders=False)
        self.assertEqual(Company.objects.count(), 1)
        self.assertEqual(Outlet.objects.count(), 1)
        self.assertEqual(Employee.objects.count(), 8)
        self.assertEqual(Product.objects.count(), 130)
        self.assertEqual(Category.objects.count(), 13)
        self.assertEqual(Table.objects.count(), 15)

    def test_3_forced_error_rolls_back_leaving_old_data_intact(self):
        Company.objects.create(name="Existing Company", gst_in="29EXIST0000A1Z1")
        with patch.object(Command, "_run_self_checks", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.cmd.seed_database(no_live_orders=False)

        self.assertEqual(Company.objects.count(), 1)
        self.assertEqual(Company.objects.first().name, "Existing Company")

    def test_4_manager_login_ultra_free_and_deactivated_employee_blocked(self):
        summary = self.cmd.seed_database(no_live_orders=False)
        logins_by_email = {email: (role, pw, active) for role, email, _, pw, active in summary["logins"]}

        active_count = 0
        for role, email, _, pw, is_active in summary["logins"]:
            self.assertEqual(pw, DEMO_PASSWORD)
            if is_active:
                active_count += 1
                res = self.client.post(
                    "/v1/auth/login/",
                    {"username": email, "password": DEMO_PASSWORD, "role": role},
                    format="json",
                )
                self.assertEqual(res.status_code, 200, f"Login failed for {email}: {res.content}")
                if email == "owner@mantrademo.in":
                    self.assertEqual(res.json()["plans"][0]["name"], "Ultra Free")

        self.assertEqual(active_count, 7)

        deact_role, deact_pw, deact_active = logins_by_email["waiter3@mantrademo.in"]
        self.assertFalse(deact_active)
        res_deact = self.client.post(
            "/v1/auth/login/",
            {"username": "waiter3@mantrademo.in", "password": deact_pw, "role": deact_role},
            format="json",
        )
        self.assertEqual(res_deact.status_code, 403)
        self.assertEqual(res_deact.json()["code"], "EMPLOYEE_INACTIVE")

    def test_5_all_key_endpoints_return_200_and_non_empty(self):
        summary = self.cmd.seed_database(no_live_orders=False)
        mgr_pw = next(pw for _, email, _, pw, _ in summary["logins"] if email == "owner@mantrademo.in")
        login_res = self.client.post(
            "/v1/auth/login/",
            {"username": "owner@mantrademo.in", "password": mgr_pw, "role": "manager"},
            format="json",
        )
        self.assertEqual(login_res.status_code, 200)
        token = login_res.json()["token"]
        user_id = login_res.json()["user_details"]["id"]
        company_id = summary["company_id"]
        outlet_id = summary["outlet_id"]
        hdr = f"Bearer {token}"

        end_d = timezone.localdate().isoformat()
        start_d = (timezone.localdate() - timedelta(days=30)).isoformat()

        urls = [
            f"/v1/panel/api/dashboard/{company_id}/",
            f"/v1/panel/api/get-orders-list/{company_id}/",
            f"/v1/panel/api/get-customers/{company_id}/",
            f"/v1/kot/api/orders/{outlet_id}/",
            f"/v1/counter/api/{outlet_id}/products/",
            f"/v1/counter/api/outlet/{outlet_id}/tables/",
            f"/v1/panel/api/get_outlet_menus/{outlet_id}/{user_id}/",
            f"/v1/qr/api/special-menu/{outlet_id}/",
            f"/v1/qr/api/get-banners/{outlet_id}/banners/",
            f"/v1/qr/api/get-coupons/{outlet_id}/",
            f"/v1/qr/api/get-qr-customization/{outlet_id}/",
            f"/v1/inventory/api/outlets/{outlet_id}/suppliers/",
            f"/v1/inventory/api/outlets/{outlet_id}/items/",
            f"/v1/panel/api/expenses/{outlet_id}/",
            f"/v1/panel/api/stock-requests/{user_id}/{outlet_id}/pending/",
            f"/v1/helpdesk/api/tickets/{outlet_id}/",
            f"/v1/panel/api/get-employees/{user_id}/",
        ]
        for url in urls:
            res = self.client.get(url, HTTP_AUTHORIZATION=hdr)
            self.assertEqual(res.status_code, 200, f"GET {url} failed: {res.content}")
            self.assertTrue(bool(res.json()), f"GET {url} returned empty payload")

        report_slugs = [
            "sales", "menu", "kitchen", "tables", "customers",
            "payments", "expenses", "staff", "inventory", "discounts",
        ]
        for slug in report_slugs:
            r_url = f"/v1/panel/api/reports/{slug}/{outlet_id}/?start_date={start_d}&end_date={end_d}"
            t_url = f"/v1/panel/api/reports/{slug}/{outlet_id}/tabular/?start_date={start_d}&end_date={end_d}"
            r_res = self.client.get(r_url, HTTP_AUTHORIZATION=hdr)
            t_res = self.client.get(t_url, HTTP_AUTHORIZATION=hdr)
            self.assertEqual(r_res.status_code, 200, f"{r_url}: {r_res.content}")
            self.assertEqual(t_res.status_code, 200, f"{t_url}: {t_res.content}")
            self.assertTrue(bool(r_res.json()))
            self.assertTrue(bool(t_res.json()))

            if slug == "inventory":
                self.assertIn("stock", r_res.content.decode("utf-8").lower())
            if slug == "discounts":
                self.assertIn("coupon", r_res.content.decode("utf-8").lower())

    def test_6_live_dine_in_order_kot_complete_and_settle_updates_table(self):
        summary = self.cmd.seed_database(no_live_orders=False)
        mgr_pw = next(pw for _, email, _, pw, _ in summary["logins"] if email == "owner@mantrademo.in")
        login_res = self.client.post(
            "/v1/auth/login/",
            {"username": "owner@mantrademo.in", "password": mgr_pw, "role": "manager"},
            format="json",
        )
        token = login_res.json()["token"]
        hdr = f"Token {token}"

        table = Table.objects.filter(status="running_kot", current_order__status="pending").first()
        self.assertIsNotNone(table)
        order = table.current_order

        res_complete = self.client.patch(
            f"/v1/kot/api/orders/{order.id}/status/complete/",
            {},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_complete.status_code, 200, res_complete.content)

        res_settle = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"payment_mode": "cash", "amount": str(order.total_price)}]},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_settle.status_code, 200, res_settle.content)

        table.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(order.status, "settled")
        self.assertEqual(table.status, "paid")
        self.assertIsNone(table.current_order)
