import tempfile
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from pinelabsapi.models import PineLabsTransaction
from userauth.models import OTPDetails
from v1.models import (
    KOT,
    Category,
    Company,
    Customer,
    Employee,
    Order,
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


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class Prompt8Tests(APITestCase):
    def setUp(self):
        self.plan, _ = Plan.objects.get_or_create(
            plan_name="Basic",
            price_tenure="annually",
            defaults={"plan_price": Decimal("10000.00"), "permissions": {}},
        )
        self.company = Company.objects.create(
            name="Prompt8 Cafe",
            gst_in="29PROM80000A1Z1",
            gst_enabled=True,
            has_kot=True,
            has_kot_bill=True,
            has_pine_labs=False,
        )
        self.manager = User.objects.create_user(
            username="p8_mgr",
            email="p8_mgr@example.com",
            password="Password@123",
            phone_number="9100000001",
            role="manager",
            company=self.company,
            verified=True,
        )
        self.emp_mgr = Employee.objects.create(
            company=self.company,
            user=self.manager,
            first_name="P8",
            last_name="Manager",
            email="p8_mgr@example.com",
            phone_number="9100000001",
            role="manager",
            is_active=True,
        )
        PlanAssignment.objects.create(
            user=self.manager,
            plan=self.plan,
            status="active",
            valid_till=timezone.localdate() + timedelta(days=365),
        )
        self.outlet = Outlet.objects.create(
            company=self.company,
            gst_number="29PROM80000A1Z1",
            outlet_name="Prompt8 Main",
            address="MG Road",
            is_active=True,
        )
        OutletAccess.objects.create(employee=self.emp_mgr, outlet=self.outlet, permissions={"all": True})
        self.token, _ = Token.objects.get_or_create(user=self.manager)
        self.hdr = f"Token {self.token.key}"

        self.cat = Category.objects.create(outlet=self.outlet, name="Mains")
        self.prod_excl = Product.objects.create(
            outlet=self.outlet,
            category=self.cat,
            name="Excl Dish",
            price=Decimal("100.00"),
            gst_percentage=Decimal("5.00"),
            is_gst_inclusive=False,
        )
        self.prod_incl = Product.objects.create(
            outlet=self.outlet,
            category=self.cat,
            name="Incl Dish",
            price=Decimal("105.00"),
            gst_percentage=Decimal("5.00"),
            is_gst_inclusive=True,
        )
        self.prod_null_gst = Product.objects.create(
            outlet=self.outlet,
            category=self.cat,
            name="Null GST Dish",
            price=Decimal("100.00"),
            gst_percentage=None,
            is_gst_inclusive=False,
        )
        self.table = Table.objects.create(
            outlet=self.outlet,
            table_number=1,
            table_id="P8-T1",
            location="Main",
            status="empty",
        )

    def _login(self, email="p8_mgr@example.com", password="Password@123", role="manager"):
        return self.client.post(
            "/v1/auth/login/",
            {"username": email, "password": password, "role": role},
            format="json",
        )

    def test_switches_on_off_on_and_login_features(self):
        # Verify initial login features
        res_login = self._login()
        self.assertEqual(res_login.status_code, 200)
        self.assertEqual(
            res_login.json()["company_features"],
            {"gst_enabled": True, "has_kot": True, "has_kot_bill": True, "has_pine_labs": False},
        )

        # GST ON: counter order + add_items + QR + self_order
        res_c = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "table_id": self.table.id,
                "customer": {"name": "Cust", "phone_number": "9900000001"},
                "items": [
                    {"product": self.prod_excl.id, "quantity": 1},
                    {"product": self.prod_incl.id, "quantity": 1},
                    {"product": self.prod_null_gst.id, "quantity": 1},
                ],
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_c.status_code, 200, res_c.content)
        order_id = res_c.json()["data"]["order_id"]
        order = Order.objects.get(id=order_id)
        self.assertEqual(order.gst, Decimal("10.00"))
        self.assertEqual(order.total_price, Decimal("310.00"))

        res_add = self.client.post(
            f"/v1/counter/api/order/{order_id}/add-items/",
            {"items": [{"product": self.prod_excl.id, "quantity": 1}]},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_add.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.gst, Decimal("15.00"))

        # Toggle GST OFF
        res_gst_off = self.client.patch(
            f"/v1/panel/api/company/{self.company.id}/toggle-gst/",
            {"gst_enabled": False},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_gst_off.status_code, 200)
        self.assertFalse(self._login().json()["company_features"]["gst_enabled"])

        # Counter takeaway with GST OFF -> 0 GST
        res_tk_off = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "customer": {"name": "TK", "phone_number": "9900000002"},
                "payment_mode": "cash",
                "items": [
                    {"product": self.prod_excl.id, "quantity": 1},
                    {"product": self.prod_incl.id, "quantity": 1},
                ],
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_tk_off.status_code, 200)
        tk_off = Order.objects.get(id=res_tk_off.json()["data"]["order_id"])
        self.assertEqual(tk_off.gst, Decimal("0.00"))
        self.assertEqual(tk_off.total_price, Decimal("205.00"))

        # QR & self order with GST OFF -> 0 GST
        res_qr_off = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {
                "customer": {"name": "QR", "phone_number": "9900000003"},
                "items": [{"product": self.prod_excl.id, "quantity": 1}, {"product": self.prod_null_gst.id, "quantity": 1}],
                "mode": "cash",
                "table_number": self.table.id,
            },
            format="json",
        )
        self.assertEqual(res_qr_off.status_code, 201, res_qr_off.content)
        self.assertEqual(Decimal(str(res_qr_off.json()["gst"])), Decimal("0.00"))

        res_self_off = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {
                "customer": {"name": "Self", "phone_number": "9900000004"},
                "items": [{"product": self.prod_excl.id, "quantity": 1}],
                "mode": "upi",
                "self_order": True,
            },
            format="json",
        )
        self.assertEqual(res_self_off.status_code, 201, res_self_off.content)
        self.assertEqual(Decimal(str(res_self_off.json()["gst"])), Decimal("0.00"))

        # Toggle GST back ON
        self.client.patch(
            f"/v1/panel/api/company/{self.company.id}/toggle-gst/",
            {"gst_enabled": True},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertTrue(self._login().json()["company_features"]["gst_enabled"])

        # KOT ON -> shows table, takeaway, QR orders
        res_kot_on = self.client.get(f"/v1/kot/api/orders/{self.outlet.id}/", HTTP_AUTHORIZATION=self.hdr)
        self.assertEqual(res_kot_on.status_code, 200)
        self.assertGreaterEqual(len(res_kot_on.json()), 3)

        # KOT OFF
        self.company.has_kot = False
        self.company.save()
        self.assertFalse(self._login().json()["company_features"]["has_kot"])
        res_kot_off = self.client.get(f"/v1/kot/api/orders/{self.outlet.id}/", HTTP_AUTHORIZATION=self.hdr)
        self.assertEqual(res_kot_off.status_code, 403)

        res_tk_nokot = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "customer": {"name": "NoKOT", "phone_number": "9900000005"},
                "payment_mode": "cash",
                "items": [{"product": self.prod_excl.id, "quantity": 1}],
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_tk_nokot.json()["data"]["status"], "settled")

        # Table order can still be completed & settled at counter when KOT OFF
        t2 = Table.objects.create(outlet=self.outlet, table_number=2, table_id="P8-T2", location="Main", status="empty")
        res_t2 = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "table_id": t2.id,
                "customer": {"name": "D2", "phone_number": "9900000006"},
                "items": [{"product": self.prod_excl.id, "quantity": 1}],
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        o2_id = res_t2.json()["data"]["order_id"]
        res_comp = self.client.patch(
            f"/v1/counter/api/orders/{o2_id}/status/",
            {"status": "completed"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_comp.status_code, 200)
        res_set = self.client.post(
            f"/v1/counter/api/order/{o2_id}/settle/",
            {"payments": [{"payment_mode": "cash", "amount": "105.00"}]},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_set.status_code, 200)

        # KOT back ON
        self.company.has_kot = True
        self.company.save()
        self.assertTrue(self._login().json()["company_features"]["has_kot"])

        # KOT bill ON -> print_kot works; OFF -> 403; ON -> works
        res_pk_on = self.client.post(
            f"/v1/counter/api/orders/{order.order_number}/print-kot/",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_pk_on.status_code, 200)

        self.company.has_kot_bill = False
        self.company.save()
        self.assertFalse(self._login().json()["company_features"]["has_kot_bill"])
        res_pk_off = self.client.post(
            f"/v1/counter/api/orders/{order.order_number}/print-kot/",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_pk_off.status_code, 403)

        self.company.has_kot_bill = True
        self.company.save()
        self.assertTrue(self._login().json()["company_features"]["has_kot_bill"])

    def test_signup_to_captain_tables_and_grant_access(self):
        with patch("userauth.views.send_mail"):
            res_su = self.client.post(
                "/v1/auth/sign-up/",
                {
                    "company_name": "Fresh Bistro",
                    "email": "fresh@example.com",
                    "phone_number": "9200000001",
                    "password": "Password@123",
                    "role": "manager",
                    "number_of_outlets": 1,
                    "number_of_employees": 2,
                },
                format="json",
            )
        self.assertEqual(res_su.status_code, 201, res_su.content)
        uid = res_su.json()["user_id"]
        raw_pw = User.objects.get(id=uid).plain_password
        otp = OTPDetails.objects.get(email="fresh@example.com").otp
        with patch("userauth.views.send_mail"):
            res_otp = self.client.post(f"/v1/auth/verify-otp/{uid}/", {"otp": otp}, format="json")
        self.assertEqual(res_otp.status_code, 200)

        res_l1 = self._login("fresh@example.com", raw_pw, "manager")
        self.assertEqual(res_l1.status_code, 200, res_l1.content)
        tok = res_l1.json()["token"]
        comp_id = res_l1.json()["company_details"]["id"]
        hdr = f"Token {tok}"

        # Create outlet via form request without sending is_active -> saved as active
        from io import BytesIO
        from PIL import Image
        buf = BytesIO()
        Image.new("RGBA", (16, 16), (234, 88, 12, 255)).save(buf, format="PNG")
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                logo_file = SimpleUploadedFile("logo.png", buf.getvalue(), content_type="image/png")
                res_out = self.client.post(
                    f"/v1/panel/api/outlets/create/{comp_id}/{uid}/",
                    {"outlet_name": "Fresh Outlet 1", "address": "Indiranagar", "gst_number": "29FRESH0000A1Z1", "logo": logo_file},
                    format="multipart",
                    HTTP_AUTHORIZATION=hdr,
                )
        self.assertEqual(res_out.status_code, 201, res_out.content)
        out_id = res_out.json()["id"]
        self.assertTrue(Outlet.objects.get(id=out_id).is_active)

        res_l2 = self._login("fresh@example.com", raw_pw, "manager")
        self.assertEqual(len(res_l2.json()["outlet_details"]), 1)

        # Add employee (1 outlet -> auto OutletAccess) & set credentials
        res_emp = self.client.post(
            f"/v1/panel/api/create_employee/{uid}/",
            {
                "first_name": "Cap",
                "last_name": "Waiter",
                "email": "cap@example.com",
                "phone_number": "9200000002",
                "role": "waiter",
            },
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_emp.status_code, 201, res_emp.content)
        emp = Employee.objects.get(email="cap@example.com")

        res_cred = self.client.post(
            f"/v1/panel/api/manage-credentials/{emp.id}/{uid}/",
            {"username": emp.user.username, "phone_number": "9200000002", "password": "Waiter@123"},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertIn(res_cred.status_code, (200, 201), res_cred.content)

        res_el = self._login("cap@example.com", "Waiter@123", "waiter")
        self.assertEqual(res_el.status_code, 200, res_el.content)
        emp_tok = res_el.json()["token"]

        res_cap = self.client.get(f"/api/captain/tables/{out_id}/", HTTP_AUTHORIZATION=f"Token {emp_tok}")
        self.assertEqual(res_cap.status_code, 200, res_cap.content)

        # Grant API updates (200) and refuses another company
        res_grant = self.client.post(
            f"/v1/panel/api/grant_outlet_access/{out_id}/{emp.user_id}/{uid}/",
            {"permissions": {"pos": True, "captain": True}},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertEqual(res_grant.status_code, 200, res_grant.content)

        res_grant_other = self.client.post(
            f"/v1/panel/api/grant_outlet_access/{self.outlet.id}/{emp.user_id}/{uid}/",
            {"permissions": {"pos": True}},
            format="json",
            HTTP_AUTHORIZATION=hdr,
        )
        self.assertIn(res_grant_other.status_code, (403, 404))

    def test_duplicate_employees_validation_and_same_name(self):
        r1 = self.client.post(
            f"/v1/panel/api/create_employee/{self.manager.id}/",
            {"first_name": "John", "last_name": "Doe", "email": "j1@example.com", "phone_number": "9300000001", "role": "pos_staff"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        r2 = self.client.post(
            f"/v1/panel/api/create_employee/{self.manager.id}/",
            {"first_name": "John", "last_name": "Doe", "email": "j2@example.com", "phone_number": "9300000002", "role": "pos_staff"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 201)
        self.assertNotEqual(r1.json()["username"], r2.json()["username"])
        self.assertNotEqual(r1.json()["employee_code"], r2.json()["employee_code"])
        self.assertTrue(r1.json()["employee_code"].startswith("EMP"))
        self.assertEqual(len(r1.json()["employee_code"]), 8)

        # Duplicate email
        r_dup_e = self.client.post(
            f"/v1/panel/api/create_employee/{self.manager.id}/",
            {"first_name": "Jane", "last_name": "Doe", "email": "J1@example.com", "phone_number": "9300000003", "role": "waiter"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_dup_e.status_code, 400)
        self.assertEqual(r_dup_e.json()["detail"], "This email is already registered.")

        # Duplicate phone
        r_dup_p = self.client.post(
            f"/v1/panel/api/create_employee/{self.manager.id}/",
            {"first_name": "Jane", "last_name": "Doe", "email": "j3@example.com", "phone_number": "9300000001", "role": "waiter"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_dup_p.status_code, 400)
        self.assertEqual(r_dup_p.json()["detail"], "This phone number is already registered.")

        # Missing phone
        r_no_p = self.client.post(
            f"/v1/panel/api/create_employee/{self.manager.id}/",
            {"first_name": "Jane", "last_name": "Doe", "email": "j4@example.com", "role": "waiter"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_no_p.status_code, 400)
        self.assertEqual(r_no_p.json()["detail"], "Phone number is required.")

    def test_two_companies_using_table_code_T1(self):
        comp_b = Company.objects.create(name="Beta Cafe", gst_in="29BETA0000B1Z1")
        mgr_b = User.objects.create_user(
            username="beta_mgr", email="beta@example.com", password="Password@123",
            phone_number="9400000001", role="manager", company=comp_b, verified=True,
        )
        Employee.objects.create(company=comp_b, user=mgr_b, first_name="B", last_name="M", email="beta@example.com", phone_number="9400000001", role="manager")
        PlanAssignment.objects.create(user=mgr_b, plan=self.plan, status="active", valid_till=timezone.localdate() + timedelta(days=30))
        out_b = Outlet.objects.create(company=comp_b, gst_number="29BETA0000B1Z1", outlet_name="Beta Out", address="Road")
        tok_b, _ = Token.objects.get_or_create(user=mgr_b)

        r1 = self.client.post(
            "/v1/panel/api/tables/create/",
            {"outlet_id": self.outlet.id, "table_id": "T1", "table_number": 1, "location": "Hall"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        r2 = self.client.post(
            "/v1/panel/api/tables/create/",
            {"outlet_id": out_b.id, "table_id": "T1", "table_number": 1, "location": "Hall"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {tok_b.key}",
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r1.json()["table_code"], "T1")
        self.assertTrue(r2.json()["table_code"].startswith("T1-"))
        self.assertNotEqual(r1.json()["table_code"], r2.json()["table_code"])

    def test_repeat_customers_across_counter_and_qr(self):
        # Pre-existing customer rows for same person
        old_o = Order.objects.create(outlet=self.outlet, order_number="PRE001", total_price=Decimal("50"), gst=Decimal("0"), status="settled")
        Customer.objects.create(order=old_o, name="Ravi K", phone_number="9888888888")

        for i in range(3):
            res = self.client.post(
                f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
                {
                    "customer": {"name": "Ravi Kumar", "phone_number": "9888888888"},
                    "payment_mode": "cash",
                    "items": [{"product": self.prod_excl.id, "quantity": 1}],
                },
                format="json",
                HTTP_AUTHORIZATION=self.hdr,
            )
            self.assertEqual(res.status_code, 200)

        for i in range(2):
            res = self.client.post(
                f"/v1/qr/api/place-order/{self.outlet.id}/",
                {
                    "customer": {"name": "Ravi Kumar", "phone_number": "9888888888"},
                    "mode": "cash",
                    "items": [{"product": self.prod_excl.id, "quantity": 1}],
                    "table_number": self.table.id,
                },
                format="json",
            )
            self.assertEqual(res.status_code, 201)

        self.assertEqual(Customer.objects.filter(phone_number="9888888888").count(), 6)

        res_list = self.client.get(
            f"/v1/panel/api/get-customers/{self.company.id}/",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_list.status_code, 200)
        self.assertEqual(res_list.json()["total_customers"], 1)

        res_rep = self.client.get(
            f"/v1/panel/api/reports/{self.outlet.id}/customers/",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(res_rep.status_code, 200)
        self.assertEqual(res_rep.json()["total_customers"], 1)

    def test_single_table_lifecycle_add_items_and_kot_numbers(self):
        # 1. Place order -> KOT 1
        r1 = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "table_id": self.table.id,
                "customer": {"name": "Table Guest", "phone_number": "9777777777"},
                "items": [{"product": self.prod_excl.id, "quantity": 1}],
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        order_id = r1.json()["data"]["order_id"]

        # 2. KOT start
        self.client.patch(f"/v1/kot/api/orders/{order_id}/status/process/", {}, format="json", HTTP_AUTHORIZATION=self.hdr)

        # 3. Add items while cooking -> KOT 2
        r_add1 = self.client.post(
            f"/v1/counter/api/order/{order_id}/add-items/",
            {"items": [{"product": self.prod_excl.id, "quantity": 1}]},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_add1.json()["kot_number"], 2)

        # 4. Complete -> add items -> KOT 3 -> kitchen sees it
        self.client.patch(f"/v1/kot/api/orders/{order_id}/status/complete/", {}, format="json", HTTP_AUTHORIZATION=self.hdr)
        r_add2 = self.client.post(
            f"/v1/counter/api/order/{order_id}/add-items/",
            {"items": [{"product": self.prod_excl.id, "quantity": 1}]},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_add2.json()["kot_number"], 3)
        kot_ids = [o["id"] for o in self.client.get(f"/v1/kot/api/orders/{self.outlet.id}/", HTTP_AUTHORIZATION=self.hdr).json()]
        self.assertIn(order_id, kot_ids)

        # 5. Request checkout (payment_pending) -> add items -> KOT 4 -> kitchen sees it
        Order.objects.filter(id=order_id).update(status="payment_pending")
        r_add3 = self.client.post(
            f"/v1/counter/api/order/{order_id}/add-items/",
            {"items": [{"product": self.prod_excl.id, "quantity": 1}]},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_add3.json()["kot_number"], 4)
        self.assertEqual(list(KOT.objects.filter(order_id=order_id).order_by("kot_number").values_list("kot_number", flat=True)), [1, 2, 3, 4])

        # Payment in progress blocks adding items
        txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order_id=order_id,
            transaction_number="PL-BLK-1",
            amount=Decimal("420.00"),
            requested_mode="card",
            status="initiated",
        )
        r_blk = self.client.post(
            f"/v1/counter/api/order/{order_id}/add-items/",
            {"items": [{"product": self.prod_excl.id, "quantity": 1}]},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_blk.status_code, 400)
        self.assertEqual(r_blk.json()["code"], "PAYMENT_IN_PROGRESS")
        txn.status = "cancelled"
        txn.save()

        # 6. Complete, settle, clear -> KOT rows deleted
        self.client.patch(f"/v1/kot/api/orders/{order_id}/status/complete/", {}, format="json", HTTP_AUTHORIZATION=self.hdr)
        order = Order.objects.get(id=order_id)
        self.client.post(
            f"/v1/counter/api/order/{order_id}/settle/",
            {"payments": [{"payment_mode": "cash", "amount": str(order.total_price)}]},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.client.patch(
            f"/v1/counter/api/tables/{self.table.id}/status/",
            {"status": "empty"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(KOT.objects.filter(order_id=order_id).count(), 0)

    def test_product_gst_percentage_all_three_apis(self):
        # 1. add_product with gst_percent alias
        r1 = self.client.post(
            f"/v1/panel/api/add_product/{self.manager.id}/",
            {"name": "P1", "price": "100", "outlet": self.outlet.id, "category": self.cat.id, "gst_percent": "12"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r1.status_code, 201, r1.content)
        p1_id = r1.json()["data"]["id"]
        self.assertEqual(Product.objects.get(id=p1_id).gst_percentage, Decimal("12.00"))

        # 2. add_product_with_variants
        r2 = self.client.post(
            f"/v1/panel/api/add_product_with_variant/{self.manager.id}/",
            {
                "name": "P2",
                "price": "120",
                "outlet": self.outlet.id,
                "category": self.cat.id,
                "is_gst_inclusive": False,
                "is_veg": True,
                "gst_percentage": "18",
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r2.status_code, 201, r2.content)
        p2_id = r2.json()["product"]["id"]
        self.assertEqual(Product.objects.get(id=p2_id).gst_percentage, Decimal("18.00"))

        # 3. edit_product without gst_percentage leaves it unchanged; empty string clears to None
        r3 = self.client.put(
            f"/v1/panel/api/edit-product/{self.manager.id}/{p1_id}/",
            {"name": "P1 Updated"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(Product.objects.get(id=p1_id).gst_percentage, Decimal("12.00"))

        r4 = self.client.put(
            f"/v1/panel/api/edit-product/{self.manager.id}/{p1_id}/",
            {"gst_percentage": ""},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r4.status_code, 200)
        self.assertIsNone(Product.objects.get(id=p1_id).gst_percentage)

    def test_section_7_safety_checks(self):
        # Empty cart
        r_empty = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {"customer": {"name": "A", "phone_number": "1"}, "items": [], "mode": "cash"},
            format="json",
        )
        self.assertEqual(r_empty.status_code, 400)

        # Invalid quantity
        r_qty = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {"customer": {"name": "A", "phone_number": "1"}, "items": [{"product": self.prod_excl.id, "quantity": 0}], "mode": "cash"},
            format="json",
        )
        self.assertEqual(r_qty.status_code, 400)

        # Out of stock product
        self.prod_excl.is_stock_out = True
        self.prod_excl.save()
        r_oos = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {"customer": {"name": "A", "phone_number": "1"}, "items": [{"product": self.prod_excl.id, "quantity": 1}], "mode": "cash"},
            format="json",
        )
        self.assertEqual(r_oos.status_code, 400)
        self.prod_excl.is_stock_out = False
        self.prod_excl.save()

        # Refund note validation
        ord_ref = Order.objects.create(outlet=self.outlet, order_number="REF001", total_price=Decimal("100.00"), gst=Decimal("0.00"), status="settled")
        r_ref0 = self.client.post(
            f"/v1/panel/api/refund-note/{ord_ref.order_number}/add/",
            {"refund_title": "Bad", "refund_description": "Zero", "refund_amount": "0"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_ref0.status_code, 400)

        r_ref_over = self.client.post(
            f"/v1/panel/api/refund-note/{ord_ref.order_number}/add/",
            {"refund_title": "Too much", "refund_description": "Over", "refund_amount": "150.00"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_ref_over.status_code, 400)

        # cancel_order clears table and keeps order cancelled
        ord_can = Order.objects.create(outlet=self.outlet, order_number="CAN001", total_price=Decimal("100.00"), gst=Decimal("0.00"), status="pending", table_number=self.table)
        self.table.current_order = ord_can
        self.table.status = "running_kot"
        self.table.save()

        r_can = self.client.post(
            f"/v1/panel/api/cancel-order/{ord_can.order_number}/",
            {},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_can.status_code, 200)
        ord_can.refresh_from_db()
        self.table.refresh_from_db()
        self.assertEqual(ord_can.status, "cancelled")
        self.assertEqual(self.table.status, "empty")
        self.assertIsNone(self.table.current_order)

    def test_prompt8b_large_uploads_numeric_inputs_and_empty_qr_table(self):
        from io import BytesIO
        from PIL import Image

        # Generate a real PNG > 3 MB
        buf = BytesIO()
        img = Image.effect_noise((1200, 1200), 100.0).convert("RGB")
        img.save(buf, format="PNG", compress_level=0)
        big_png = buf.getvalue()
        self.assertGreater(len(big_png), 3 * 1024 * 1024)

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                r_out = self.client.post(
                    f"/v1/panel/api/outlets/create/{self.company.id}/{self.manager.id}/",
                    {
                        "outlet_name": "Big Logo Outlet",
                        "address": "Church Street",
                        "gst_number": "29BIGLG0000A1Z1",
                        "logo": SimpleUploadedFile("big_logo.png", big_png, content_type="image/png"),
                    },
                    format="multipart",
                    HTTP_AUTHORIZATION=self.hdr,
                )
                self.assertEqual(r_out.status_code, 201, r_out.content)

                r_emp = self.client.post(
                    f"/v1/panel/api/create_employee/{self.manager.id}/",
                    {
                        "first_name": "Big",
                        "last_name": "Photo",
                        "email": "bigphoto@example.com",
                        "phone_number": "9500000001",
                        "role": "pos_staff",
                        "date_of_birth": "",
                        "profile_image": SimpleUploadedFile("big_emp.png", big_png, content_type="image/png"),
                    },
                    format="multipart",
                    HTTP_AUTHORIZATION=self.hdr,
                )
                self.assertEqual(r_emp.status_code, 201, r_emp.content)

                r_prod = self.client.post(
                    f"/v1/panel/api/add_product/{self.manager.id}/",
                    {
                        "name": "Big Photo Dish",
                        "price": "150",
                        "outlet": self.outlet.id,
                        "category": self.cat.id,
                        "gst_percentage": "5",
                        "image": SimpleUploadedFile("big_prod.png", big_png, content_type="image/png"),
                    },
                    format="multipart",
                    HTTP_AUTHORIZATION=self.hdr,
                )
                self.assertEqual(r_prod.status_code, 201, r_prod.content)

        # Numeric phone_number and numeric table_id
        r_emp_num = self.client.post(
            f"/v1/panel/api/create_employee/{self.manager.id}/",
            {
                "first_name": "Num",
                "last_name": "Phone",
                "email": "numphone@example.com",
                "phone_number": 9500000002,
                "role": "waiter",
            },
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_emp_num.status_code, 201, r_emp_num.content)

        r_tab_num = self.client.post(
            "/v1/panel/api/tables/create/",
            {"outlet_id": self.outlet.id, "table_id": 888, "table_number": 88, "location": "Terrace"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_tab_num.status_code, 200, r_tab_num.content)
        self.assertEqual(r_tab_num.json()["table_code"], "888")

        # QR order with empty string table_number -> 201 and no table
        r_qr_empty = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {
                "customer": {"name": "QR Empty Table", "phone_number": "9500000003"},
                "items": [{"product": self.prod_excl.id, "quantity": 1}],
                "mode": "cash",
                "table_number": "",
            },
            format="json",
        )
        self.assertEqual(r_qr_empty.status_code, 201, r_qr_empty.content)
        qr_order = Order.objects.get(order_number=r_qr_empty.json()["order_number"])
        self.assertIsNone(qr_order.table_number)

    def test_prompt9_stock_approval_and_settled_order_cannot_be_cancelled(self):
        v1 = ProductVariant.objects.create(product=self.prod_excl, name="Half", price=Decimal("60.00"))
        v2 = ProductVariant.objects.create(product=self.prod_excl, name="Full", price=Decimal("100.00"))

        # 1. Single-id product stock request approval restores product + all variants
        self.prod_excl.is_stock_out = True
        self.prod_excl.save()
        v1.is_stock_out = True
        v1.save()
        v2.is_stock_out = True
        v2.save()
        sr1 = StockRequest.objects.create(outlet=self.outlet, product=self.prod_excl, status="PENDING")

        r_app1 = self.client.patch(
            f"/v1/panel/api/stock-requests/{self.manager.id}/{self.outlet.id}/approve/",
            {"id": sr1.id},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_app1.status_code, 200, r_app1.content)
        self.prod_excl.refresh_from_db()
        v1.refresh_from_db()
        v2.refresh_from_db()
        self.assertFalse(self.prod_excl.is_stock_out)
        self.assertFalse(v1.is_stock_out)
        self.assertFalse(v2.is_stock_out)

        r_qr = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {
                "customer": {"name": "Restocked", "phone_number": "9600000001"},
                "items": [{"product": self.prod_excl.id, "quantity": 1}],
                "mode": "cash",
            },
            format="json",
        )
        self.assertEqual(r_qr.status_code, 201, r_qr.content)

        # 2. List approval restores multiple products
        self.prod_excl.is_stock_out = True
        self.prod_excl.save()
        self.prod_incl.is_stock_out = True
        self.prod_incl.save()
        sr_a = StockRequest.objects.create(outlet=self.outlet, product=self.prod_excl, status="PENDING")
        sr_b = StockRequest.objects.create(outlet=self.outlet, product=self.prod_incl, status="PENDING")

        r_list = self.client.patch(
            f"/v1/panel/api/stock-requests/{self.manager.id}/{self.outlet.id}/approve/",
            [{"id": sr_a.id}, {"id": sr_b.id}],
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_list.status_code, 200, r_list.content)
        self.prod_excl.refresh_from_db()
        self.prod_incl.refresh_from_db()
        self.assertFalse(self.prod_excl.is_stock_out)
        self.assertFalse(self.prod_incl.is_stock_out)

        # 3. Variant approval restores that variant + parent product, leaving other variant untouched
        self.prod_excl.is_stock_out = True
        self.prod_excl.save()
        v1.is_stock_out = True
        v1.save()
        v2.is_stock_out = True
        v2.save()
        sr_v = StockRequest.objects.create(outlet=self.outlet, product_variant=v1, status="PENDING")
        r_v = self.client.patch(
            f"/v1/panel/api/stock-requests/{self.manager.id}/{self.outlet.id}/approve/",
            {"id": sr_v.id},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_v.status_code, 200, r_v.content)
        self.prod_excl.refresh_from_db()
        v1.refresh_from_db()
        v2.refresh_from_db()
        self.assertFalse(self.prod_excl.is_stock_out)
        self.assertFalse(v1.is_stock_out)
        self.assertTrue(v2.is_stock_out)

        # 4. Settled order cannot be cancelled via cancel_order or change_order_status, but can be refunded
        settled_ord = Order.objects.create(
            outlet=self.outlet,
            order_number="SET9001",
            total_price=Decimal("100.00"),
            gst=Decimal("0.00"),
            status="settled",
            payment_status="success",
        )
        r_c1 = self.client.post(
            f"/v1/panel/api/cancel-order/{settled_ord.order_number}/",
            {},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_c1.status_code, 400)
        self.assertEqual(r_c1.json()["code"], "ORDER_ALREADY_SETTLED")

        r_c2 = self.client.patch(
            f"/v1/counter/api/orders/{settled_ord.id}/status/",
            {"status": "cancelled"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_c2.status_code, 400)
        self.assertEqual(r_c2.json()["code"], "ORDER_ALREADY_SETTLED")

        r_c3 = self.client.patch(
            f"/v1/counter/api/orders/{settled_ord.id}/status/",
            {"status": "rejected"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_c3.status_code, 400)
        self.assertEqual(r_c3.json()["code"], "ORDER_ALREADY_SETTLED")

        settled_ord.refresh_from_db()
        self.assertEqual(settled_ord.status, "settled")

        # Refund still works
        r_ref = self.client.post(
            f"/v1/panel/api/refund-note/{settled_ord.order_number}/add/",
            {"refund_title": "Partial", "refund_description": "Ok", "refund_amount": "20.00"},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_ref.status_code, 201)

        # Open order can still be cancelled
        open_ord = Order.objects.create(
            outlet=self.outlet,
            order_number="OPN9001",
            total_price=Decimal("100.00"),
            gst=Decimal("0.00"),
            status="pending",
        )
        r_open_can = self.client.post(
            f"/v1/panel/api/cancel-order/{open_ord.order_number}/",
            {},
            format="json",
            HTTP_AUTHORIZATION=self.hdr,
        )
        self.assertEqual(r_open_can.status_code, 200)
        open_ord.refresh_from_db()
        self.assertEqual(open_ord.status, "cancelled")
