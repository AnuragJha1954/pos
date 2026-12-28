from datetime import timedelta
from decimal import Decimal
from importlib import import_module
from io import StringIO
from unittest.mock import patch

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from helpdesk.models import Ticket
from pinelabsapi.models import PineLabsTransaction
from pinelabsapi.services import check_pinelabs_transaction_status, fail_pinelabs_transaction
from v1.models import (
    Category,
    Company,
    Employee,
    Order,
    OrderItem,
    OrderPayment,
    Outlet,
    OutletAccess,
    Plan,
    PlanAssignment,
    Product,
    StockRequest,
    Table,
)

User = get_user_model()

IN_MEMORY_CHANNELS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}


@override_settings(CHANNEL_LAYERS=IN_MEMORY_CHANNELS)
class OrderStatusAndKOTTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate()

        self.plan, _ = Plan.objects.get_or_create(
            plan_name="Basic",
            price_tenure="annually",
            defaults={"plan_price": Decimal("10000.00")},
        )
        self.company = Company.objects.create(
            name="KOT Test Cafe",
            has_kot=True,
            has_kot_bill=True,
            has_pine_labs=False,
        )
        self.owner = User.objects.create_user(
            username="kot_owner",
            email="kot_owner@test.com",
            password="demo@123",
            phone_number="9300000001",
            company=self.company,
            role="manager",
        )
        self.staff = User.objects.create_user(
            username="kot_staff",
            email="kot_staff@test.com",
            password="demo@123",
            phone_number="9300000002",
        )
        self.employee = Employee.objects.create(
            company=self.company,
            user=self.staff,
            first_name="KOT",
            last_name="Staff",
            email="kot_staff@test.com",
            phone_number="9300000002",
            role="pos_staff",
        )
        self.outlet = Outlet.objects.create(
            company=self.company,
            gst_number="29KOTTEST0001Z5",
            outlet_name="KOT Outlet",
            address="Bangalore",
        )
        OutletAccess.objects.create(
            employee=self.employee,
            outlet=self.outlet,
            permissions={"all": True},
        )
        PlanAssignment.objects.create(
            user=self.owner,
            plan=self.plan,
            valid_till=self.today + timedelta(days=365),
            status="active",
        )
        self.token, _ = Token.objects.get_or_create(user=self.staff)
        self.category = Category.objects.create(outlet=self.outlet, name="Snacks")
        self.product = Product.objects.create(
            outlet=self.outlet,
            name="Masala Dosa",
            price=Decimal("100.00"),
            gst_percentage=Decimal("5.00"),
            category=self.category,
        )
        self.table = Table.objects.create(
            outlet=self.outlet,
            table_number=1,
            table_id="KOT-T1",
            location="Main",
            status="empty",
        )

    def test_lowercase_order_save_data_migration_and_unchanged_other_statuses(self):
        # Saving PENDING stores pending
        o = Order.objects.create(
            outlet=self.outlet,
            order_number="CASE001",
            total_price=Decimal("100.00"),
            gst=Decimal("5.00"),
            status="PENDING",
        )
        o.refresh_from_db()
        self.assertEqual(o.status, "pending")

        # Data migration converts legacy uppercase values
        Order.objects.filter(id=o.id).update(status="CONFIRMED")
        mig = import_module("v1.migrations.0061_lowercase_order_statuses")
        mig.lowercase_order_statuses(apps, connection.schema_editor())
        o.refresh_from_db()
        self.assertEqual(o.status, "confirmed")

        # Cancel & refund APIs save small letters
        res_cancel = self.client.post(
            f"/v1/panel/api/cancel-order/{o.order_number}/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_cancel.status_code, 200)
        o.refresh_from_db()
        self.assertEqual(o.status, "cancelled")

        res_refund = self.client.post(
            f"/v1/panel/api/refund-note/{o.order_number}/add/",
            {"refund_title": "Customer requested", "refund_amount": "100.00"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_refund.status_code, 201)
        o.refresh_from_db()
        self.assertEqual(o.status, "refunded")

        # QR order saves lowercase pending
        res_qr = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {
                "customer": {"name": "QR User", "phone_number": "9999900001"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "mode": "cash",
                "table_number": self.table.id,
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_qr.status_code, 201)
        qr_order = Order.objects.get(order_number=res_qr.json()["order_number"])
        self.assertEqual(qr_order.status, "pending")

        # StockRequest & Ticket statuses remain uppercase
        sr = StockRequest.objects.create(outlet=self.outlet, product=self.product)
        self.assertEqual(sr.status, "PENDING")
        tk = Ticket.objects.create(outlet=self.outlet, raised_by=self.staff, title="Issue", description="Desc")
        self.assertEqual(tk.status, "OPEN")

    def test_kot_shows_only_kitchen_statuses_and_includes_id(self):
        for idx, st in enumerate(
            [
                "draft",
                "pending_confirmation",
                "confirmed",
                "pending",
                "processing",
                "ready",
                "completed",
                "payment_pending",
                "settled",
                "cancelled",
                "rejected",
                "refunded",
            ]
        ):
            Order.objects.create(
                outlet=self.outlet,
                order_number=f"STAT{idx:03d}",
                total_price=Decimal("50.00"),
                gst=Decimal("0.00"),
                status=st,
            )

        res = self.client.get(
            f"/v1/kot/api/orders/{self.outlet.id}/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 200)
        rows = res.json()
        returned_statuses = {r["status"] for r in rows}
        self.assertEqual(returned_statuses, {"confirmed", "pending", "processing"})
        for r in rows:
            self.assertIn("id", r)

    def test_table_order_lifecycle_pending_processing_completed_settled(self):
        res_place = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "table_id": self.table.id,
                "customer": {"name": "DineIn", "phone_number": "9999900002"},
                "items": [{"product": self.product.id, "quantity": 1}],
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_place.status_code, 200)
        order_id = res_place.json()["data"]["order_id"]
        self.assertEqual(res_place.json()["data"]["status"], "pending")

        res_proc = self.client.patch(
            f"/v1/kot/api/orders/{order_id}/status/process/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_proc.status_code, 200)
        self.assertEqual(res_proc.json()["data"]["status"], "processing")

        res_comp = self.client.patch(
            f"/v1/kot/api/orders/{order_id}/status/complete/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_comp.status_code, 200)
        self.assertEqual(res_comp.json()["data"]["status"], "completed")

        res_settle = self.client.post(
            f"/v1/counter/api/order/{order_id}/settle/",
            {"payments": [{"amount": 105, "payment_mode": "cash"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_settle.status_code, 200)
        self.assertEqual(res_settle.json()["data"]["status"], "settled")

    def test_qr_order_with_table_number_independent_of_table_and_settleable(self):
        res_qr = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {
                "customer": {"name": "QR Diner", "phone_number": "9999900003"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "mode": "cash",
                "table_number": self.table.id,
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_qr.status_code, 201)
        qr_order = Order.objects.get(order_number=res_qr.json()["order_number"])

        self.table.refresh_from_db()
        self.assertIsNone(self.table.current_order)

        res_kot = self.client.get(
            f"/v1/kot/api/orders/{self.outlet.id}/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertIn(qr_order.id, [r["id"] for r in res_kot.json()])

        # Clearing the table does not change the QR order
        self.client.patch(
            f"/v1/counter/api/tables/{self.table.id}/status/",
            {"status": "empty"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        qr_order.refresh_from_db()
        self.assertEqual(qr_order.status, "pending")

        # Complete on KOT and settle at counter
        self.client.patch(
            f"/v1/kot/api/orders/{qr_order.id}/status/complete/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        res_settle = self.client.post(
            f"/v1/counter/api/order/{qr_order.id}/settle/",
            {"payments": [{"amount": 105, "payment_mode": "cash"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_settle.status_code, 200)
        self.assertEqual(res_settle.json()["data"]["status"], "settled")

    def test_takeaway_and_self_order_with_kot_on_and_off(self):
        # 1. Cash takeaway with KOT ON -> confirmed & paid -> on KOT -> complete -> settled
        res_tk = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "customer": {"name": "Takeaway1", "phone_number": "9999900004"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "payment_mode": "cash",
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_tk.status_code, 200)
        tk_id = res_tk.json()["data"]["order_id"]
        self.assertEqual(res_tk.json()["data"]["status"], "confirmed")
        self.assertEqual(res_tk.json()["data"]["payment_status"], "success")

        res_kot = self.client.get(
            f"/v1/kot/api/orders/{self.outlet.id}/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertIn(tk_id, [r["id"] for r in res_kot.json()])

        res_comp = self.client.patch(
            f"/v1/kot/api/orders/{tk_id}/status/complete/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_comp.status_code, 200)
        self.assertEqual(res_comp.json()["data"]["status"], "settled")

        # 2. QR self_order with KOT ON -> confirmed -> all items ready_to_serve -> settled
        res_self = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {
                "customer": {"name": "Self1", "phone_number": "9999900005"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "mode": "upi",
                "self_order": True,
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_self.status_code, 201)
        self_order = Order.objects.get(order_number=res_self.json()["order_number"])
        self.assertEqual(self_order.status, "confirmed")
        self.assertEqual(self_order.payment_status, "success")

        item = self_order.items.first()
        res_item = self.client.patch(
            f"/v1/counter/api/order-item/{item.id}/status/",
            {"status": "ready_to_serve"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_item.status_code, 200)
        self_order.refresh_from_db()
        self.assertEqual(self_order.status, "settled")

        # 3. With KOT OFF -> both settle immediately
        self.company.has_kot = False
        self.company.save()

        res_tk_off = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "customer": {"name": "Takeaway2", "phone_number": "9999900006"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "payment_mode": "cash",
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_tk_off.json()["data"]["status"], "settled")

        res_self_off = self.client.post(
            f"/v1/qr/api/place-order/{self.outlet.id}/",
            {
                "customer": {"name": "Self2", "phone_number": "9999900007"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "mode": "upi",
                "self_order": True,
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self_off_order = Order.objects.get(order_number=res_self_off.json()["order_number"])
        self.assertEqual(self_off_order.status, "settled")

    @patch("pinelabsapi.services.start_pinelabs_polling_thread")
    @patch("pinelabsapi.services.requests.post")
    def test_takeaway_with_pinelabs_approved_and_declined_then_cash_and_late_callbacks(self, mock_post, _mock_thread):
        self.company.has_pine_labs = True
        self.company.save()

        # 1. Approved -> confirmed
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "INITIATED",
            "PlutusTransactionReferenceID": 61001,
        }
        res_pl1 = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "customer": {"name": "PL1", "phone_number": "9999900008"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "payment_mode": "card",
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        order1 = Order.objects.get(id=res_pl1.json()["data"]["order_id"])
        txn1 = PineLabsTransaction.objects.get(order=order1)

        mock_post.return_value.json.return_value = {"ResponseCode": 0, "ResponseMessage": "APPROVED"}
        check_pinelabs_transaction_status(txn1)
        order1.refresh_from_db()
        self.assertEqual(order1.status, "confirmed")
        self.assertEqual(order1.payment_status, "success")

        # 2. Declined, then paid by cash -> confirmed with one payment, late approval/decline ignored
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "INITIATED",
            "PlutusTransactionReferenceID": 61002,
        }
        res_pl2 = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "customer": {"name": "PL2", "phone_number": "9999900009"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "payment_mode": "card",
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        order2 = Order.objects.get(id=res_pl2.json()["data"]["order_id"])
        txn2 = PineLabsTransaction.objects.get(order=order2)

        mock_post.return_value.json.return_value = {"ResponseCode": 1, "ResponseMessage": "DECLINED"}
        check_pinelabs_transaction_status(txn2)
        order2.refresh_from_db()
        self.assertEqual(order2.status, "payment_pending")

        res_cash = self.client.post(
            f"/v1/counter/api/order/{order2.id}/settle/",
            {"payments": [{"amount": 105, "payment_mode": "cash"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_cash.status_code, 200)
        order2.refresh_from_db()
        self.assertEqual(order2.status, "confirmed")
        self.assertEqual(order2.payment_status, "success")
        self.assertEqual(OrderPayment.objects.filter(order=order2).count(), 1)

        # Late timeout/approval on another txn for order2 does not overwrite confirmed/paid order
        txn2_late = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order2,
            transaction_number=f"{order2.order_number}_LATE",
            plutus_reference_id="61003",
            amount=Decimal("105.00"),
            requested_mode="card",
            status="timeout",
        )
        mock_post.return_value.json.return_value = {"ResponseCode": 0, "ResponseMessage": "APPROVED"}
        check_pinelabs_transaction_status(txn2_late)
        txn2_late.refresh_from_db()
        order2.refresh_from_db()
        self.assertEqual(txn2_late.response_message, "Approved after the order was already closed. Refund needed.")
        self.assertEqual(OrderPayment.objects.filter(order=order2).count(), 1)
        self.assertEqual(order2.status, "confirmed")

        # Late decline also does not change order2
        txn2_late2 = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order2,
            transaction_number=f"{order2.order_number}_LATE2",
            plutus_reference_id="61004",
            amount=Decimal("105.00"),
            requested_mode="card",
            status="timeout",
        )
        fail_pinelabs_transaction(txn2_late2, "failed", "1", "DECLINED", {"ResponseCode": 1})
        order2.refresh_from_db()
        self.assertEqual(order2.status, "confirmed")
        self.assertEqual(order2.payment_status, "success")

    def test_settled_order_cannot_be_reopened_by_kot_items_change_status_or_confirm_payment(self):
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="SETTLED001",
            total_price=Decimal("100.00"),
            gst=Decimal("5.00"),
            status="settled",
            payment_status="success",
            table_number=self.table,
        )
        item = OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=1,
            price=Decimal("100.00"),
            total_price=Decimal("105.00"),
            gst=Decimal("5.00"),
            status="ready",
        )

        # KOT start & complete -> 400 ORDER_NOT_ACTIVE
        r1 = self.client.patch(
            f"/v1/kot/api/orders/{order.id}/status/process/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(r1.status_code, 400)
        self.assertEqual(r1.json()["code"], "ORDER_NOT_ACTIVE")

        r2 = self.client.patch(
            f"/v1/kot/api/orders/{order.id}/status/complete/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(r2.status_code, 400)
        self.assertEqual(r2.json()["code"], "ORDER_NOT_ACTIVE")

        # Item updates -> item updates, order remains settled
        self.client.patch(
            f"/v1/counter/api/order-item/{item.id}/status/",
            {"status": "processing"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.client.patch(
            "/v1/counter/api/order-items/bulk-update/",
            {"items": [{"item_id": item.id, "status": "ready_to_serve"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        order.refresh_from_db()
        self.assertEqual(order.status, "settled")

        # change_order_status -> 400 ORDER_NOT_ACTIVE
        r3 = self.client.patch(
            f"/v1/counter/api/orders/{order.id}/status/",
            {"status": "processing"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(r3.status_code, 400)
        self.assertEqual(r3.json()["code"], "ORDER_NOT_ACTIVE")

        # confirm_payment -> leaves settled
        r4 = self.client.post(
            "/v1/counter/api/payments/confirm/",
            {"order_number": order.order_number, "status": "SUCCESS"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(r4.status_code, 200)
        self.assertEqual(r4.json()["order_status"], "settled")

    def test_clear_table_from_all_three_apis_and_leaves_cancelled_cancelled(self):
        # 1. Counter update_table_status
        o1 = Order.objects.create(outlet=self.outlet, order_number="CLR1", total_price=100, gst=0, status="processing", table_number=self.table)
        self.table.status = "running"
        self.table.current_order = o1
        self.table.save()
        self.client.patch(f"/v1/counter/api/tables/{self.table.id}/status/", {"status": "empty"}, format="json", HTTP_AUTHORIZATION=f"Token {self.token.key}")
        o1.refresh_from_db()
        self.assertEqual(o1.status, "settled")

        # 2. Panel update_table_status
        o2 = Order.objects.create(outlet=self.outlet, order_number="CLR2", total_price=100, gst=0, status="processing", table_number=self.table)
        self.table.status = "running"
        self.table.current_order = o2
        self.table.save()
        self.client.patch(f"/v1/panel/api/tables/{self.table.id}/update-status/", {"status": "empty"}, format="json", HTTP_AUTHORIZATION=f"Token {self.token.key}")
        o2.refresh_from_db()
        self.assertEqual(o2.status, "settled")

        # 3. Panel update_table (with cancelled order -> stays cancelled)
        o3 = Order.objects.create(outlet=self.outlet, order_number="CLR3", total_price=100, gst=0, status="cancelled", table_number=self.table)
        self.table.status = "running"
        self.table.current_order = o3
        self.table.save()
        self.client.put(
            f"/v1/panel/api/tables/update/{self.table.id}/",
            {"table_number": self.table.table_number, "location": self.table.location, "status": "empty"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        o3.refresh_from_db()
        self.table.refresh_from_db()
        self.assertEqual(o3.status, "cancelled")
        self.assertIsNone(self.table.current_order)

    def test_new_order_on_table_whose_last_order_was_cancelled_creates_new_kot_order(self):
        old_order = Order.objects.create(
            outlet=self.outlet,
            order_number="CANCOLD1",
            total_price=Decimal("50.00"),
            gst=Decimal("0.00"),
            status="cancelled",
            table_number=self.table,
        )
        self.table.status = "running"
        self.table.current_order = old_order
        self.table.save()

        res = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "table_id": self.table.id,
                "customer": {"name": "New Diner", "phone_number": "9999900010"},
                "items": [{"product": self.product.id, "quantity": 1}],
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 200)
        new_id = res.json()["data"]["order_id"]
        self.assertNotEqual(new_id, old_order.id)

        res_kot = self.client.get(
            f"/v1/kot/api/orders/{self.outlet.id}/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertIn(new_id, [r["id"] for r in res_kot.json()])

    def test_settle_stuck_orders_command_changes_nothing_without_confirm(self):
        stuck = Order.objects.create(
            outlet=self.outlet,
            order_number="STUCK001",
            total_price=Decimal("120.00"),
            gst=Decimal("0.00"),
            status="processing",
        )
        Order.objects.filter(id=stuck.id).update(updated_at=timezone.now() - timedelta(hours=15))

        out = StringIO()
        call_command("settle_stuck_orders", stdout=out)
        stuck.refresh_from_db()
        self.assertEqual(stuck.status, "processing")
        self.assertIn("STUCK001", out.getvalue())

    def test_add_items_to_order_guards_paid_takeaway_and_cancelled_but_allows_open_table(self):
        # 1. Paid takeaway -> 400 ORDER_ALREADY_PAID, total unchanged
        tk = Order.objects.create(
            outlet=self.outlet,
            order_number="PAIDTK001",
            total_price=Decimal("105.00"),
            gst=Decimal("5.00"),
            status="confirmed",
            payment_status="success",
            table_number=None,
        )
        res_tk = self.client.post(
            f"/v1/counter/api/order/{tk.id}/add-items/",
            {"items": [{"product": self.product.id, "quantity": 1}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_tk.status_code, 400)
        self.assertEqual(res_tk.json()["code"], "ORDER_ALREADY_PAID")
        tk.refresh_from_db()
        self.assertEqual(tk.total_price, Decimal("105.00"))

        # 2. Cancelled order -> 400 ORDER_NOT_ACTIVE
        canc = Order.objects.create(
            outlet=self.outlet,
            order_number="CANCADD001",
            total_price=Decimal("105.00"),
            gst=Decimal("5.00"),
            status="cancelled",
            table_number=self.table,
        )
        res_canc = self.client.post(
            f"/v1/counter/api/order/{canc.id}/add-items/",
            {"items": [{"product": self.product.id, "quantity": 1}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_canc.status_code, 400)
        self.assertEqual(res_canc.json()["code"], "ORDER_NOT_ACTIVE")

        # 3. Open table order -> still works
        open_tbl = Order.objects.create(
            outlet=self.outlet,
            order_number="OPENTBL001",
            total_price=Decimal("105.00"),
            gst=Decimal("5.00"),
            status="processing",
            table_number=self.table,
        )
        self.table.status = "running_kot"
        self.table.current_order = open_tbl
        self.table.save()
        res_open = self.client.post(
            f"/v1/counter/api/order/{open_tbl.id}/add-items/",
            {"items": [{"product": self.product.id, "quantity": 1}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_open.status_code, 200)
        open_tbl.refresh_from_db()
        self.assertEqual(open_tbl.total_price, Decimal("210.00"))
