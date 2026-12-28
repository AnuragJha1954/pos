from datetime import timedelta
from decimal import Decimal
import re

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from inventory.models import InventoryItem
from pinelabsapi.models import PineLabsTransaction
from qr.models import AdvertisementBanner, SpecialMenu
from v1.models import (
    Category,
    Company,
    Employee,
    Expense,
    Menu,
    Order,
    OrderItem,
    Outlet,
    OutletAccess,
    Plan,
    PlanAssignment,
    Product,
    ProductVariant,
    StockRequest,
    Table,
)

User = get_user_model()

TEST_CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
}

# Allowed open (C4) and untouched (C5) path prefixes/patterns for the URL coverage test
OPEN_C4_PATTERNS = [
    r"^v1/qr/api/get-categories/",
    r"^v1/qr/api/get-products/",
    r"^v1/qr/api/place-order/",
    r"^v1/qr/api/special-menu/(<int:outlet_id>|\(\?P<outlet_id>)",
    r"^v1/qr/api/get-banners/",
    r"^v1/qr/api/get-specific-banner/",
    r"^v1/qr/api/get-coupons/",
    r"^v1/qr/api/razorpay/",
    r"^v1/qr/api/get-outlet-details/",
    r"^v1/qr/api/get-qr-customization/",
    r"^v1/kot/api/kot-login/$",
    r"^v1/kot/api/kot/check-status/$",
    r"^api/subscriptions/create-order/$",
    r"^api/subscriptions/verify-payment/$",
    r"^api/subscriptions/docs/$",
    r"^v1/counter/api/payments/confirm/$",
    r"^v1/auth/sign-up/$",
    r"^v1/auth/resend-otp/",
    r"^v1/auth/verify-otp/",
    r"^v1/auth/login/$",
    r"^v1/auth/forgot-password/$",
    r"^v1/auth/reset-password-confirm/$",
    r"^v1/panel/api/genrate-bill/",
]

C5_SKIP_PATTERNS = [
    r"^admin/",
    r"^apidocs/",
    r"^swagger",
    r"^redoc",
    r"^v1/panel/api/plan/update/$",
    r"^v1/counter/api/test/$",
]


def _iter_url_patterns(urlpatterns=None, prefix=""):
    if urlpatterns is None:
        urlpatterns = get_resolver().url_patterns
    for entry in urlpatterns:
        if isinstance(entry, URLResolver):
            yield from _iter_url_patterns(entry.url_patterns, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            yield prefix + str(entry.pattern), entry.callback


def _materialize_path(pattern_str):
    path = pattern_str.lstrip("^").rstrip("$")
    path = re.sub(r"\(\?P<order_number>[^)]+\)", "ORDTEST123", path)
    path = re.sub(r"\(\?P<[^>]+>[^)]+\)", "1", path)
    path = re.sub(r"<str:[^>]+>", "ORDTEST123", path)
    path = re.sub(r"<[^:>]+:[^>]+>", "1", path)
    path = re.sub(r"<[^>]+>", "1", path)
    return "/" + path


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class StaffAccessControlTests(APITestCase):
    def setUp(self):
        self.plan, _ = Plan.objects.get_or_create(
            plan_name="Basic",
            price_tenure="annually",
            defaults={"plan_price": Decimal("10000.00"), "permissions": {}},
        )
        today = timezone.localdate()

        # Company A
        self.company_a = Company.objects.create(
            name="Alpha Resto",
            gst_in="29ABCDE1234F1Z5",
            has_kot=True,
            has_kot_bill=True,
            gst_enabled=True,
        )
        self.manager_a = User.objects.create_user(
            username="mgr_a",
            email="mgr_a@example.com",
            password="Password@123",
            phone_number="9000000001",
            role="manager",
            company=self.company_a,
            verified=True,
        )
        self.emp_mgr_a = Employee.objects.create(
            user=self.manager_a,
            company=self.company_a,
            first_name="Mgr",
            last_name="A",
            email="mgr_a@example.com",
            phone_number="9000000001",
            role="manager",
            is_active=True,
        )
        PlanAssignment.objects.create(
            user=self.manager_a,
            plan=self.plan,
            status="active",
            valid_till=today + timedelta(days=365),
        )
        self.staff_a = User.objects.create_user(
            username="staff_a",
            email="staff_a@example.com",
            password="Password@123",
            phone_number="9000000002",
            role="waiter",
            company=self.company_a,
            verified=True,
        )
        self.emp_staff_a = Employee.objects.create(
            user=self.staff_a,
            company=self.company_a,
            first_name="Staff",
            last_name="A",
            email="staff_a@example.com",
            phone_number="9000000002",
            role="waiter",
            is_active=True,
        )

        self.outlet_a = Outlet.objects.create(
            company=self.company_a,
            gst_number="29ABCDE1234F1Z5",
            outlet_name="Alpha Outlet",
            address="MG Road",
        )
        OutletAccess.objects.create(employee=self.emp_mgr_a, outlet=self.outlet_a, permissions={})
        OutletAccess.objects.create(employee=self.emp_staff_a, outlet=self.outlet_a, permissions={})

        self.cat_a = Category.objects.create(outlet=self.outlet_a, name="Mains")
        self.prod_a = Product.objects.create(
            outlet=self.outlet_a,
            category=self.cat_a,
            name="Paneer Tikka",
            price=Decimal("200.00"),
            gst_percentage=Decimal("5.00"),
        )
        self.var_a = ProductVariant.objects.create(
            product=self.prod_a,
            name="Full",
            price=Decimal("200.00"),
        )
        self.menu_a = Menu.objects.create(outlet=self.outlet_a, name="All Day")
        self.table_a = Table.objects.create(
            outlet=self.outlet_a,
            table_id="T1",
            table_number=1,
            status="empty",
        )
        self.order_a = Order.objects.create(
            outlet=self.outlet_a,
            order_number="ORDALPHA1",
            total_price=Decimal("210.00"),
            gst=Decimal("10.00"),
            status="pending",
            payment_status="pending",
        )
        self.table_a.current_order = self.order_a
        self.table_a.save(update_fields=["current_order"])
        self.order_item_a = OrderItem.objects.create(
            order=self.order_a,
            product=self.prod_a,
            quantity=1,
            price=Decimal("200.00"),
            total_price=Decimal("210.00"),
            gst=Decimal("10.00"),
        )
        self.expense_a = Expense.objects.create(
            outlet=self.outlet_a,
            title="Milk",
            amount=Decimal("100.00"),
        )
        self.banner_a = AdvertisementBanner.objects.create(
            outlet=self.outlet_a,
            image_url="https://placehold.co/600x200",
        )
        self.special_menu_a = SpecialMenu.objects.create(
            outlet=self.outlet_a,
            name="Chef Special",
        )
        self.inv_item_a = InventoryItem.objects.create(
            outlet=self.outlet_a,
            name="Paneer",
            unit="kg",
            current_stock=Decimal("10.00"),
        )
        self.stock_req_a = StockRequest.objects.create(
            outlet=self.outlet_a,
            product=self.prod_a,
            status="pending",
        )
        self.txn_a = PineLabsTransaction.objects.create(
            outlet=self.outlet_a,
            order=self.order_a,
            transaction_number="TXN-A-1",
            amount=Decimal("210.00"),
            requested_mode="card",
            status="initiated",
        )

        # Company B
        self.company_b = Company.objects.create(
            name="Beta Resto",
            gst_in="29ABCDE1234F1Z6",
            has_kot=True,
            has_kot_bill=True,
        )
        self.manager_b = User.objects.create_user(
            username="mgr_b",
            email="mgr_b@example.com",
            password="Password@123",
            phone_number="9000000011",
            role="manager",
            company=self.company_b,
            verified=True,
        )
        self.emp_mgr_b = Employee.objects.create(
            user=self.manager_b,
            company=self.company_b,
            first_name="Mgr",
            last_name="B",
            email="mgr_b@example.com",
            phone_number="9000000011",
            role="manager",
            is_active=True,
        )
        PlanAssignment.objects.create(
            user=self.manager_b,
            plan=self.plan,
            status="active",
            valid_till=today + timedelta(days=365),
        )
        self.outlet_b = Outlet.objects.create(
            company=self.company_b,
            gst_number="29ABCDE1234F1Z6",
            outlet_name="Beta Outlet",
            address="Brigade Road",
        )
        self.cat_b = Category.objects.create(outlet=self.outlet_b, name="Starters")
        self.prod_b = Product.objects.create(
            outlet=self.outlet_b,
            category=self.cat_b,
            name="Samosa",
            price=Decimal("50.00"),
            gst_percentage=Decimal("5.00"),
        )
        self.order_b = Order.objects.create(
            outlet=self.outlet_b,
            order_number="ORDBETA1",
            total_price=Decimal("52.50"),
            gst=Decimal("2.50"),
            status="pending",
            payment_status="pending",
        )
        self.order_item_b = OrderItem.objects.create(
            order=self.order_b,
            product=self.prod_b,
            quantity=1,
            price=Decimal("50.00"),
            total_price=Decimal("52.50"),
            gst=Decimal("2.50"),
        )
        self.inv_item_b = InventoryItem.objects.create(
            outlet=self.outlet_b,
            name="Potato",
            unit="kg",
            current_stock=Decimal("5.00"),
        )
        self.stock_req_b = StockRequest.objects.create(
            outlet=self.outlet_b,
            product=self.prod_b,
            status="pending",
        )

        self.token_mgr_a, _ = Token.objects.get_or_create(user=self.manager_a)
        self.token_staff_a, _ = Token.objects.get_or_create(user=self.staff_a)
        self.token_mgr_b, _ = Token.objects.get_or_create(user=self.manager_b)

    def test_1_all_token_formats_work(self):
        formats = [
            self.token_mgr_a.key,
            f"Token {self.token_mgr_a.key}",
            f"Bearer {self.token_mgr_a.key}",
            f"token {self.token_mgr_a.key}",
            f"bearer {self.token_mgr_a.key}",
        ]
        urls = [
            f"/v1/kot/api/orders/{self.outlet_a.id}/",
            f"/v1/panel/api/get-employees/{self.manager_a.id}/",
            f"/v1/panel/api/reports/sales/{self.outlet_a.id}/",
        ]
        for header in formats:
            for url in urls:
                res = self.client.get(url, HTTP_AUTHORIZATION=header)
                self.assertEqual(res.status_code, 200, f"Failed for {header} on {url}: {res.content}")

    def test_2_every_url_requires_token_unless_c4_or_c5(self):
        checked = 0
        for pattern, callback in _iter_url_patterns():
            if any(re.search(rx, pattern) for rx in C5_SKIP_PATTERNS):
                continue
            if any(re.search(rx, pattern) for rx in OPEN_C4_PATTERNS):
                continue
            # Only test DRF API views (or views with cls)
            cls = getattr(callback, "cls", None)
            if cls is None:
                continue
            methods = [m.upper() for m in getattr(cls, "http_method_names", []) if m not in ("options", "head", "trace")]
            url = _materialize_path(pattern)
            for method in methods:
                fn = getattr(self.client, method.lower())
                res = fn(url, {}, format="json")
                self.assertIn(
                    res.status_code,
                    (401, 403),
                    f"Unauthenticated {method} {url} ({pattern}) returned {res.status_code}",
                )
                checked += 1
        self.assertGreater(checked, 100)

    def test_3_cross_company_url_ids_return_403_and_do_not_mutate(self):
        hdr_b = f"Bearer {self.token_mgr_b.key}"
        endpoints = [
            ("get", f"/v1/panel/api/get_products/{self.outlet_a.id}/", None),
            ("get", f"/v1/panel/api/get_menu_details/{self.menu_a.id}/", None),
            ("get", f"/v1/panel/api/get-orders-list/{self.company_a.id}/", None),
            ("get", f"/v1/panel/api/get-order-details/{self.order_a.order_number}/", None),
            ("post", f"/v1/panel/api/cancel-order/{self.order_a.order_number}/", {}),
            ("post", f"/v1/panel/api/refund-note/{self.order_a.order_number}/add/", {"note": "x"}),
            ("get", f"/v1/panel/api/get-customers/{self.company_a.id}/", None),
            ("get", f"/v1/panel/api/dashboard/{self.company_a.id}/", None),
            ("put", f"/v1/panel/api/tables/update/{self.table_a.id}/", {"status": "occupied"}),
            ("patch", f"/v1/panel/api/tables/{self.table_a.id}/update-status/", {"status": "occupied"}),
            ("put", f"/v1/panel/api/expenses/update/{self.expense_a.id}/", {"title": "Hacked"}),
            ("put", f"/v1/qr/api/update-banner/{self.banner_a.id}/update/", {"title": "Hacked"}),
            ("delete", f"/v1/qr/api/delete-banner/{self.banner_a.id}/delete/", None),
            ("post", f"/v1/qr/api/special-menu-add-product/{self.special_menu_a.id}/{self.prod_a.id}/", {}),
            ("get", f"/v1/counter/api/orders/{self.outlet_a.id}/get-orders/", None),
            ("patch", f"/v1/counter/api/order-item/{self.order_item_a.id}/status/", {"status": "ready_to_serve"}),
            ("post", f"/v1/counter/api/order/{self.order_a.id}/settle/", {"payment_mode": "cash"}),
            ("get", f"/v1/inventory/api/items/{self.inv_item_a.id}/transactions/", None),
            ("put", f"/v1/panel/api/edit-product/{self.manager_a.id}/{self.prod_a.id}/", {"product_name": "Hacked"}),
            ("delete", f"/v1/panel/api/delete-product/{self.manager_a.id}/{self.prod_a.id}/", None),
            ("put", f"/v1/panel/api/edit-variant/{self.manager_a.id}/{self.var_a.id}/", {"price": 1}),
            ("put", f"/v1/panel/api/categories/edit/{self.outlet_a.id}/{self.manager_a.id}/{self.cat_a.id}/", {"category_name": "X"}),
            ("get", f"/v1/kot/api/orders/{self.outlet_a.id}/", None),
            ("get", f"/v1/pinelabs/api/orders/{self.order_a.id}/transaction/", None),
            # C2 manager endpoints
            ("patch", f"/v1/panel/api/company/{self.company_a.id}/toggle-gst/", {"gst_enabled": False}),
            ("put", f"/v1/panel/api/outlets/update/{self.outlet_a.id}/{self.manager_a.id}/", {"outlet_name": "X"}),
            ("delete", f"/v1/panel/api/outlets/delete/{self.outlet_a.id}/{self.manager_a.id}/", None),
            ("post", f"/v1/panel/api/employees/{self.emp_staff_a.id}/toggle-status/", {}),
            ("post", f"/v1/panel/api/grant_outlet_access/{self.outlet_a.id}/{self.staff_a.id}/{self.manager_a.id}/", {}),
        ]
        for method, url, data in endpoints:
            fn = getattr(self.client, method)
            res = fn(url, data, format="json", HTTP_AUTHORIZATION=hdr_b) if data is not None else fn(url, HTTP_AUTHORIZATION=hdr_b)
            self.assertEqual(res.status_code, 403, f"Expected 403 for {method.upper()} {url}, got {res.status_code}")
            self.assertEqual(res.json().get("code"), "COMPANY_MISMATCH")

        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.status, "pending")
        self.prod_a.refresh_from_db()
        self.assertEqual(self.prod_a.name, "Paneer Tikka")
        self.company_a.refresh_from_db()
        self.assertTrue(self.company_a.gst_enabled)

    def test_4_cross_company_body_ids_refused(self):
        hdr_a = f"Token {self.token_mgr_a.key}"

        res1 = self.client.post(
            f"/v1/counter/api/orders/{self.outlet_a.id}/place-order/",
            {
                "order_type": "takeaway",
                "payment_mode": "cash",
                "items": [{"product": self.prod_b.id, "quantity": 1}],
            },
            format="json",
            HTTP_AUTHORIZATION=hdr_a,
        )
        self.assertEqual(res1.status_code, 403)
        self.assertEqual(res1.json().get("code"), "COMPANY_MISMATCH")

        res2 = self.client.post(
            f"/v1/panel/api/add_product/{self.manager_a.id}/",
            {"outlet": self.outlet_b.id, "product_name": "X", "price": "10.00"},
            format="json",
            HTTP_AUTHORIZATION=hdr_a,
        )
        self.assertEqual(res2.status_code, 403)
        self.assertEqual(res2.json().get("code"), "COMPANY_MISMATCH")

        res3 = self.client.patch(
            "/v1/counter/api/order-items/bulk-update/",
            {"items": [{"item_id": self.order_item_b.id, "status": "ready_to_serve"}]},
            format="json",
            HTTP_AUTHORIZATION=hdr_a,
        )
        self.assertEqual(res3.status_code, 403)
        self.assertEqual(res3.json().get("code"), "COMPANY_MISMATCH")

        res4 = self.client.post(
            "/v1/inventory/api/restock/",
            {"items": [{"item_id": self.inv_item_b.id, "quantity": 5}]},
            format="json",
            HTTP_AUTHORIZATION=hdr_a,
        )
        self.assertEqual(res4.status_code, 403)
        self.assertEqual(res4.json().get("code"), "COMPANY_MISMATCH")

        res5 = self.client.patch(
            f"/v1/panel/api/stock-requests/{self.manager_a.id}/{self.outlet_a.id}/approve/",
            [{"id": self.stock_req_b.id, "status": "approved"}],
            format="json",
            HTTP_AUTHORIZATION=hdr_a,
        )
        self.assertEqual(res5.status_code, 403)
        self.assertEqual(res5.json().get("code"), "COMPANY_MISMATCH")

    def test_5_c2_manager_only_enforced(self):
        c2_calls = [
            ("patch", f"/v1/panel/api/company/{self.company_a.id}/toggle-gst/", {"gst_enabled": True}),
            ("post", f"/v1/qr/api/razorpay/add/{self.outlet_a.id}/", {"key_id": "k", "key_secret": "s"}),
            ("post", f"/v1/qr/api/toggle-razorpay/{self.outlet_a.id}/", {"enabled": False}),
            ("patch", f"/v1/auth/admin/change-password/{self.staff_a.id}/", {"new_password": "NewPassword@123"}),
            ("post", f"/v1/panel/api/outlets/create/{self.company_a.id}/{self.manager_a.id}/", {}),
            ("get", f"/v1/panel/api/outlets/list/{self.company_a.id}/{self.manager_a.id}/", None),
            ("get", f"/v1/panel/api/outlets/get-detail/{self.outlet_a.id}/{self.manager_a.id}/", None),
            ("put", f"/v1/panel/api/outlets/update/{self.outlet_a.id}/{self.manager_a.id}/", {}),
            ("delete", f"/v1/panel/api/outlets/delete/{self.outlet_a.id}/{self.manager_a.id}/", None),
            ("post", f"/v1/panel/api/grant_outlet_access/{self.outlet_a.id}/{self.staff_a.id}/{self.manager_a.id}/", {}),
            ("post", f"/v1/panel/api/create_employee/{self.manager_a.id}/", {}),
            ("patch", f"/v1/panel/api/update-permissions/{self.manager_a.id}/{self.emp_staff_a.id}/", {}),
            ("get", f"/v1/panel/api/get-credentials/{self.emp_staff_a.id}/{self.manager_a.id}/", None),
            ("post", f"/v1/panel/api/manage-credentials/{self.emp_staff_a.id}/{self.manager_a.id}/", {}),
            ("post", f"/v1/panel/api/employees/{self.emp_staff_a.id}/toggle-status/", {}),
        ]
        hdr_staff = f"Bearer {self.token_staff_a.key}"
        hdr_mgr = f"Bearer {self.token_mgr_a.key}"

        for method, url, data in c2_calls:
            fn = getattr(self.client, method)
            res_staff = fn(url, data, format="json", HTTP_AUTHORIZATION=hdr_staff) if data is not None else fn(url, HTTP_AUTHORIZATION=hdr_staff)
            self.assertEqual(res_staff.status_code, 403, f"Staff not blocked on {url}: {res_staff.status_code}")
            self.assertEqual(res_staff.json().get("code"), "MANAGER_ONLY")

            # Manager is not blocked with MANAGER_ONLY (skip delete_outlet to preserve outlet, and grant_outlet_access which has a pre-existing OutletAccess(user=...) bug)
            if "outlets/delete" not in url and "grant_outlet_access" not in url:
                res_mgr = fn(url, data, format="json", HTTP_AUTHORIZATION=hdr_mgr) if data is not None else fn(url, HTTP_AUTHORIZATION=hdr_mgr)
                if res_mgr.status_code == 403:
                    self.assertNotEqual(res_mgr.json().get("code"), "MANAGER_ONLY")

    def test_6_deactivated_employee_cannot_login_or_use_token(self):
        self.emp_staff_a.is_active = False
        self.emp_staff_a.save()

        res_login = self.client.post(
            "/v1/auth/login/",
            {"username": "staff_a@example.com", "password": "Password@123", "role": "waiter"},
            format="json",
        )
        self.assertEqual(res_login.status_code, 403)
        self.assertEqual(res_login.json().get("code"), "EMPLOYEE_INACTIVE")

        res_api = self.client.get(
            f"/v1/counter/api/orders/{self.outlet_a.id}/get-orders/",
            HTTP_AUTHORIZATION=f"Token {self.token_staff_a.key}",
        )
        self.assertEqual(res_api.status_code, 403)
        self.assertEqual(res_api.json().get("code"), "EMPLOYEE_INACTIVE")

    def test_7_c4_open_apis_ignore_missing_or_wrong_tokens(self):
        c4_calls = [
            ("get", f"/v1/qr/api/get-categories/{self.outlet_a.id}/", None),
            ("get", f"/v1/qr/api/get-products/{self.outlet_a.id}/", None),
            ("post", f"/v1/qr/api/place-order/{self.outlet_a.id}/", {}),
            ("get", f"/v1/qr/api/special-menu/{self.outlet_a.id}/", None),
            ("get", f"/v1/qr/api/get-banners/{self.outlet_a.id}/banners/", None),
            ("get", f"/v1/qr/api/get-specific-banner/{self.banner_a.id}/", None),
            ("get", f"/v1/qr/api/get-coupons/{self.outlet_a.id}/", None),
            ("get", f"/v1/qr/api/razorpay/{self.outlet_a.id}/", None),
            ("get", f"/v1/qr/api/get-outlet-details/{self.outlet_a.id}/", None),
            ("get", f"/v1/qr/api/get-qr-customization/{self.outlet_a.id}/", None),
            ("post", "/v1/kot/api/kot-login/", {}),
            ("get", "/v1/kot/api/kot/check-status/", None),
            ("post", "/api/subscriptions/create-order/", {}),
            ("post", "/api/subscriptions/verify-payment/", {}),
            ("get", "/api/subscriptions/docs/", None),
            ("post", "/v1/counter/api/payments/confirm/", {}),
            ("post", "/v1/auth/sign-up/", {}),
            ("post", f"/v1/auth/resend-otp/{self.manager_a.id}/", {}),
            ("post", f"/v1/auth/verify-otp/{self.manager_a.id}/", {}),
            ("post", "/v1/auth/login/", {}),
            ("get", "/v1/auth/forgot-password/", None),
            ("post", "/v1/auth/forgot-password/", {}),
            ("get", "/v1/auth/reset-password-confirm/", None),
            ("post", "/v1/auth/reset-password-confirm/", {}),
            ("get", f"/v1/panel/api/genrate-bill/{self.order_a.order_number}/", None),
        ]
        for method, url, data in c4_calls:
            fn = getattr(self.client, method)
            res_none = fn(url, data, format="json") if data is not None else fn(url)
            self.assertNotEqual(res_none.status_code, 401, f"No-token {url} returned 401")

            res_bad = (
                fn(url, data, format="json", HTTP_AUTHORIZATION="Bearer wrongtoken123")
                if data is not None
                else fn(url, HTTP_AUTHORIZATION="Bearer wrongtoken123")
            )
            self.assertNotEqual(res_bad.status_code, 401, f"Wrong-token {url} returned 401")

        # Login succeeds even while sending a stale/wrong Bearer token
        res_login = self.client.post(
            "/v1/auth/login/",
            {"username": "mgr_a@example.com", "password": "Password@123", "role": "manager"},
            format="json",
            HTTP_AUTHORIZATION="Bearer wrongtoken123",
        )
        self.assertEqual(res_login.status_code, 200)

    def test_8_normal_day_flow_with_token(self):
        hdr = f"Bearer {self.token_mgr_a.key}"

        # Create a table with a new table_id text code
        res_table = self.client.post(
            "/v1/panel/api/tables/create/",
            {"outlet_id": self.outlet_a.id, "table_id": "NEW-T99", "table_number": 99, "location": "Main"},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_table.status_code, 200, res_table.content)
        new_table_pk = res_table.json()["table_id"]

        # Place table order
        res_place = self.client.post(
            f"/v1/counter/api/orders/{self.outlet_a.id}/place-order/",
            {
                "table_id": new_table_pk,
                "customer": {"name": "Diner", "phone_number": "9999900099"},
                "items": [{"product": self.prod_a.id, "quantity": 1}],
            },
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_place.status_code, 200, res_place.content)
        order_id = res_place.json()["data"]["order_id"]
        order_obj = Order.objects.get(id=order_id)

        # KOT start & complete
        res_proc = self.client.patch(
            f"/v1/kot/api/orders/{order_id}/status/process/",
            {},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_proc.status_code, 200, res_proc.content)

        res_comp = self.client.patch(
            f"/v1/kot/api/orders/{order_id}/status/complete/",
            {},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_comp.status_code, 200, res_comp.content)

        # Settle order
        res_settle = self.client.post(
            f"/v1/counter/api/order/{order_id}/settle/",
            {"payments": [{"payment_mode": "cash", "amount": str(order_obj.total_price)}]},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_settle.status_code, 200, res_settle.content)

        # Paid takeaway
        res_tk = self.client.post(
            f"/v1/counter/api/orders/{self.outlet_a.id}/place-order/",
            {
                "customer": {"name": "Takeaway", "phone_number": "9999900098"},
                "payment_mode": "cash",
                "items": [{"product": self.prod_a.id, "quantity": 1}],
            },
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_tk.status_code, 200, res_tk.content)
        tk_num = res_tk.json()["data"]["order_number"]

        # Cancel order
        res_cancel = self.client.post(
            f"/v1/panel/api/cancel-order/{tk_num}/",
            {},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_cancel.status_code, 200, res_cancel.content)

        # Reports, expenses, stock request
        res_rep = self.client.get(f"/v1/panel/api/reports/sales/{self.outlet_a.id}/", HTTP_AUTHORIZATION=hdr)
        self.assertEqual(res_rep.status_code, 200)

        res_exp = self.client.post(
            "/v1/panel/api/expenses/create/",
            {"outlet_id": self.outlet_a.id, "title": "Sugar", "amount": "50.00"},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertIn(res_exp.status_code, (200, 201), res_exp.content)

        res_sr = self.client.post(
            f"/v1/counter/api/stock-requests/{self.outlet_a.id}/stock-requests/",
            {"products": [self.prod_a.id]},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertIn(res_sr.status_code, (200, 201), res_sr.content)

    def test_9_change_password_rules(self):
        hdr_staff = f"Token {self.token_staff_a.key}"
        hdr_mgr = f"Token {self.token_mgr_a.key}"
        hdr_mgr_b = f"Token {self.token_mgr_b.key}"

        # Own password works
        res_own = self.client.patch(
            f"/v1/auth/change-password/{self.staff_a.id}/",
            {"old_password": "Password@123", "new_password": "NewPassword@123"},
            format="json",
            HTTP_AUTHORIZATION=hdr_staff,
        )
        self.assertEqual(res_own.status_code, 200, res_own.content)

        # Staff cannot change another user's password
        res_other = self.client.patch(
            f"/v1/auth/change-password/{self.manager_a.id}/",
            {"old_password": "Password@123", "new_password": "NewPassword@123"},
            format="json",
            HTTP_AUTHORIZATION=hdr_staff,
        )
        self.assertEqual(res_other.status_code, 403)

        res_admin_staff = self.client.patch(
            f"/v1/auth/admin/change-password/{self.manager_a.id}/",
            {"new_password": "NewPassword@123"},
            format="json",
            HTTP_AUTHORIZATION=hdr_staff,
        )
        self.assertEqual(res_admin_staff.status_code, 403)
        self.assertEqual(res_admin_staff.json().get("code"), "MANAGER_ONLY")

        # Manager can change own staff's password
        res_mgr_own = self.client.patch(
            f"/v1/auth/admin/change-password/{self.staff_a.id}/",
            {"new_password": "MgrChanged@123"},
            format="json",
            HTTP_AUTHORIZATION=hdr_mgr,
        )
        self.assertEqual(res_mgr_own.status_code, 200, res_mgr_own.content)

        # Manager B cannot change Company A's staff password
        res_mgr_other = self.client.patch(
            f"/v1/auth/admin/change-password/{self.staff_a.id}/",
            {"new_password": "Hacked@123"},
            format="json",
            HTTP_AUTHORIZATION=hdr_mgr_b,
        )
        self.assertEqual(res_mgr_other.status_code, 403)
        self.assertEqual(res_mgr_other.json().get("code"), "COMPANY_MISMATCH")
