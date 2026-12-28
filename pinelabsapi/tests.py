from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from pinelabsapi.models import PineLabsCredential, PineLabsTransaction
from pinelabsapi.services import UPLOAD_TIMEOUT_MSG, UNREACHABLE_CHECK_MSG, finalize_pinelabs_transaction
from v1.models import (
    Category,
    Company,
    Order,
    OrderPayment,
    Outlet,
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
class PineLabsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate()

        self.plan, _ = Plan.objects.get_or_create(
            plan_name="Basic",
            price_tenure="annually",
            defaults={"plan_price": Decimal("10000.00")},
        )
        self.company = Company.objects.create(
            name="Pine Cafe",
            has_pine_labs=True,
        )
        self.owner = User.objects.create_user(
            username="pine_owner",
            email="pine@test.com",
            password="demo@123",
            phone_number="9111111101",
            company=self.company,
            role="manager",
        )
        PlanAssignment.objects.create(
            user=self.owner,
            plan=self.plan,
            valid_till=self.today + timedelta(days=365),
            status="active",
        )
        self.token, _ = Token.objects.get_or_create(user=self.owner)
        self.outlet = Outlet.objects.create(
            company=self.company,
            gst_number="29ABCDE1234F1Z9",
            outlet_name="Pine Outlet",
            address="Bangalore",
        )
        self.category = Category.objects.create(outlet=self.outlet, name="Snacks")
        self.product = Product.objects.create(
            outlet=self.outlet,
            name="Bun Maska",
            price=Decimal("420.50"),
            category=self.category,
        )
        self.table = Table.objects.create(
            outlet=self.outlet,
            table_number=1,
            table_id="PINE-T1",
            location="Main",
            status="running",
        )

        # Other company user
        self.other_company = Company.objects.create(name="Other Co", has_pine_labs=True)
        self.other_user = User.objects.create_user(
            username="other_owner",
            email="other@test.com",
            password="demo@123",
            phone_number="9222222201",
            company=self.other_company,
            role="manager",
        )
        PlanAssignment.objects.create(
            user=self.other_user,
            plan=self.plan,
            valid_till=self.today + timedelta(days=365),
            status="active",
        )
        self.other_token, _ = Token.objects.get_or_create(user=self.other_user)

    @patch("pinelabsapi.services.requests.post")
    def test_amount_sent_in_paise_42050(self, mock_post):
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "APPROVED",
            "PlutusTransactionReferenceID": 99001,
        }

        res = self.client.post(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/initiate/",
            {"amount": "420.50", "payment_mode": "card"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 200)
        sent_payload = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent_payload["Amount"], 42050)
        self.assertIsInstance(sent_payload["Amount"], int)
        self.assertEqual(sent_payload["AllowedPaymentMode"], "1")
        self.assertEqual(res.json()["data"]["amount"], 420.5)

    def test_other_company_user_cannot_access_pinelabs_endpoints(self):
        res = self.client.post(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/initiate/",
            {"amount": "100.00", "payment_mode": "card"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.other_token.key}",
        )
        self.assertEqual(res.status_code, 403)

    def test_place_order_takeaway_switch_off_vs_on(self):
        # Switch OFF -> immediate settled
        self.company.has_pine_labs = False
        self.company.save()

        res_off = self.client.post(
            f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
            {
                "customer": {"name": "Walkin", "phone_number": "9999999999"},
                "items": [{"product": self.product.id, "quantity": 1}],
                "payment_mode": "card",
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_off.status_code, 200, res_off.content)
        self.assertEqual(res_off.json()["data"]["status"], "confirmed")
        self.assertEqual(res_off.json()["data"]["payment_status"], "success")

        # Switch ON -> payment_pending and initiates Pine Labs
        self.company.has_pine_labs = True
        self.company.save()
        with patch("pinelabsapi.services.requests.post") as mock_post, patch(
            "pinelabsapi.services.start_pinelabs_polling_thread"
        ) as mock_thread:
            mock_post.return_value.status_code = 200
            mock_post.return_value.json.return_value = {
                "ResponseCode": 0,
                "ResponseMessage": "SUCCESS",
                "PlutusTransactionReferenceID": 55511,
            }
            res_on = self.client.post(
                f"/v1/counter/api/orders/{self.outlet.id}/place-order/",
                {
                    "customer": {"name": "Walkin2", "phone_number": "9999999998"},
                    "items": [{"product": self.product.id, "quantity": 1}],
                    "payment_mode": "upi",
                },
                format="json",
                HTTP_AUTHORIZATION=f"Token {self.token.key}",
            )
            self.assertEqual(res_on.status_code, 200)
            self.assertEqual(res_on.json()["data"]["status"], "payment_pending")
            self.assertEqual(res_on.json()["data"]["payment_status"], "pending")
            self.assertTrue(mock_thread.called)
            sent_payload = mock_post.call_args.kwargs["json"]
            self.assertEqual(sent_payload["AllowedPaymentMode"], "10")
            self.assertEqual(sent_payload["Amount"], 42050)

    @patch("pinelabsapi.services.start_pinelabs_polling_thread")
    @patch("pinelabsapi.services.requests.post")
    def test_settle_split_cash_plus_card_decline_retry_and_idempotent_approval(self, mock_post, mock_thread):
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="SPLITORD001",
            total_price=Decimal("500.00"),
            gst=Decimal("0.00"),
            status="completed",
            payment_status="pending",
            table_number=self.table,
        )

        # 1. Initiate split (200 cash + 300 card)
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "INITIATED",
            "PlutusTransactionReferenceID": 77701,
        }
        res1 = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {
                "payments": [
                    {"amount": 200, "payment_mode": "cash"},
                    {"amount": 300, "payment_mode": "card"},
                ]
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1.json()["message"], "PineLabs Transaction Initiated. Awaiting tap.")
        # No OrderPayment saved yet!
        self.assertEqual(OrderPayment.objects.filter(order=order).count(), 0)

        # Calling settle_order while still waiting -> 400
        mock_post.return_value.json.return_value = {
            "ResponseCode": 1001,
            "ResponseMessage": "PENDING",
        }
        res_busy = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"amount": 500, "payment_mode": "cash"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_busy.status_code, 400)

        # 2. Machine declines -> status check marks failed, still 0 OrderPayment
        txn1 = PineLabsTransaction.objects.get(order=order)
        mock_post.return_value.json.return_value = {
            "ResponseCode": 1,
            "ResponseMessage": "CARD DECLINED",
        }
        res_decl = self.client.get(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/{txn1.id}/status/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_decl.status_code, 200)
        self.assertEqual(res_decl.json()["data"]["status"], "failed")
        order.refresh_from_db()
        self.assertEqual(order.status, "payment_pending")
        self.assertEqual(order.payment_status, "failed")
        self.assertEqual(OrderPayment.objects.filter(order=order).count(), 0)

        # 3. Retry split -> succeeds
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "INITIATED",
            "PlutusTransactionReferenceID": 77702,
        }
        res_retry = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {
                "payments": [
                    {"amount": 200, "payment_mode": "cash"},
                    {"amount": 300, "payment_mode": "card"},
                ]
            },
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_retry.status_code, 200)

        txn2 = PineLabsTransaction.objects.filter(order=order).order_by("-id").first()
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "APPROVED",
        }
        res_app1 = self.client.get(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/{txn2.id}/status/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_app1.status_code, 200)
        self.assertEqual(res_app1.json()["data"]["status"], "success")

        # 4. Approval processed twice settles once (no duplicate payments!)
        _, did_update = finalize_pinelabs_transaction(txn2, {"ResponseCode": 0}, "0", "APPROVED")
        self.assertFalse(did_update)

        payments = OrderPayment.objects.filter(order=order)
        self.assertEqual(payments.count(), 2)
        self.assertEqual(payments.filter(payment_mode="cash").count(), 1)
        self.assertEqual(payments.filter(payment_mode="card").count(), 1)
        order.refresh_from_db()
        self.assertEqual(order.status, "settled")
        self.assertEqual(order.payment_status, "success")
        self.table.refresh_from_db()
        self.assertEqual(self.table.status, "paid")
        self.assertIsNone(self.table.current_order)

    @patch("pinelabsapi.services.time.sleep", return_value=None)
    @patch("pinelabsapi.services.requests.post")
    def test_polling_timeout_marks_failed_order(self, mock_post, _mock_sleep):
        from pinelabsapi.services import poll_pinelabs_transaction_worker

        order = Order.objects.create(
            outlet=self.outlet,
            order_number="TIMEOUT001",
            total_price=Decimal("100.00"),
            gst=Decimal("0.00"),
            status="payment_pending",
            payment_status="pending",
        )
        txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="TIMEOUT001",
            plutus_reference_id="88801",
            amount=Decimal("100.00"),
            requested_mode="card",
            status="initiated",
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "ResponseCode": 1001,
            "ResponseMessage": "WAITING",
        }
        with override_settings(PINELABS_AUTO_CANCEL_MINUTES=0):
            # Force instant timeout by patching time.monotonic to advance past deadline
            with patch("pinelabsapi.services.time.monotonic", side_effect=[0, 1, 999]):
                poll_pinelabs_transaction_worker(txn.id)

        txn.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(txn.status, "timeout")
        self.assertEqual(order.payment_status, "failed")
        self.assertEqual(order.status, "payment_pending")

    @patch("pinelabsapi.services.requests.post")
    def test_timeout_then_status_endpoint_finds_approved_settles_once(self, mock_post):
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="TOSTATUS001",
            total_price=Decimal("250.00"),
            gst=Decimal("0.00"),
            status="payment_pending",
            payment_status="failed",
        )
        txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="TOSTATUS001",
            plutus_reference_id="90101",
            amount=Decimal("250.00"),
            requested_mode="card",
            status="timeout",
            pending_payments=[{"amount": "250.00", "payment_mode": "card"}],
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "APPROVED",
        }
        res = self.client.get(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/{txn.id}/status/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["status"], "success")
        order.refresh_from_db()
        self.assertEqual(order.status, "settled")
        self.assertEqual(OrderPayment.objects.filter(order=order).count(), 1)

    @patch("pinelabsapi.services.requests.post")
    def test_timeout_then_settle_order_finds_approved_no_second_upload(self, mock_post):
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="TOSETTLE001",
            total_price=Decimal("300.00"),
            gst=Decimal("0.00"),
            status="payment_pending",
            payment_status="failed",
        )
        PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="TOSETTLE001",
            plutus_reference_id="90201",
            amount=Decimal("300.00"),
            requested_mode="card",
            status="timeout",
            pending_payments=[{"amount": "300.00", "payment_mode": "card"}],
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "APPROVED",
        }
        res = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"amount": 300, "payment_mode": "card"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["status"], "settled")
        self.assertEqual(mock_post.call_count, 1)
        self.assertIn("GetCloudBasedTxnStatus", mock_post.call_args.args[0])

    @patch("pinelabsapi.services.requests.post")
    def test_timeout_then_unreachable_card_400_cash_works(self, mock_post):
        import requests as req_lib

        order = Order.objects.create(
            outlet=self.outlet,
            order_number="UNREACH001",
            total_price=Decimal("200.00"),
            gst=Decimal("0.00"),
            status="payment_pending",
            payment_status="failed",
        )
        PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="UNREACH001",
            plutus_reference_id="90301",
            amount=Decimal("200.00"),
            requested_mode="card",
            status="timeout",
            pending_payments=[{"amount": "200.00", "payment_mode": "card"}],
        )
        mock_post.side_effect = req_lib.exceptions.ConnectionError("Connection refused")

        res_card = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"amount": 200, "payment_mode": "card"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_card.status_code, 400)
        self.assertEqual(res_card.json()["message"], UNREACHABLE_CHECK_MSG)

        res_cash = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"amount": 200, "payment_mode": "cash"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_cash.status_code, 200)
        self.assertEqual(res_cash.json()["data"]["status"], "settled")

    @patch("pinelabsapi.services.start_pinelabs_polling_thread")
    @patch("pinelabsapi.services.requests.post")
    def test_second_settle_during_first_upload_only_one_upload_call(self, mock_post, _mock_thread):
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="DOUBLE001",
            total_price=Decimal("150.00"),
            gst=Decimal("0.00"),
            status="completed",
            payment_status="pending",
        )
        second_responses = []

        def side_effect(url, **kwargs):
            if not second_responses:
                res2 = APIClient().post(
                    f"/v1/counter/api/order/{order.id}/settle/",
                    {"payments": [{"amount": 150, "payment_mode": "card"}]},
                    format="json",
                    HTTP_AUTHORIZATION=f"Token {self.token.key}",
                )
                second_responses.append(res2)

            class Resp:
                status_code = 200

                def json(self):
                    return {
                        "ResponseCode": 0,
                        "ResponseMessage": "INITIATED",
                        "PlutusTransactionReferenceID": 90401,
                    }

            return Resp()

        mock_post.side_effect = side_effect
        res1 = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"amount": 150, "payment_mode": "card"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(len(second_responses), 1)
        self.assertEqual(second_responses[0].status_code, 400)
        self.assertEqual(mock_post.call_count, 1)

    @patch("pinelabsapi.services.start_pinelabs_polling_thread")
    @patch("pinelabsapi.services.requests.post")
    def test_old_initiated_without_reference_does_not_block_retry(self, mock_post, _mock_thread):
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="STALE001",
            total_price=Decimal("180.00"),
            gst=Decimal("0.00"),
            status="payment_pending",
            payment_status="failed",
        )
        stale_txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="STALE001",
            plutus_reference_id=None,
            amount=Decimal("180.00"),
            requested_mode="card",
            status="initiated",
        )
        PineLabsTransaction.objects.filter(id=stale_txn.id).update(
            updated_at=timezone.now() - timedelta(minutes=3)
        )

        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "INITIATED",
            "PlutusTransactionReferenceID": 90501,
        }
        res = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"amount": 180, "payment_mode": "card"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 200)
        stale_txn.refresh_from_db()
        self.assertEqual(stale_txn.status, "timeout")

    @patch("pinelabsapi.services.requests.post")
    def test_upload_timeout_saved_as_timeout(self, mock_post):
        import requests as req_lib

        order = Order.objects.create(
            outlet=self.outlet,
            order_number="UPTIMEOUT001",
            total_price=Decimal("120.00"),
            gst=Decimal("0.00"),
            status="completed",
            payment_status="pending",
        )
        mock_post.side_effect = req_lib.exceptions.ReadTimeout("timed out")
        res = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"amount": 120, "payment_mode": "card"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 502)
        self.assertEqual(res.json()["message"], UPLOAD_TIMEOUT_MSG)
        txn = PineLabsTransaction.objects.get(order=order)
        self.assertEqual(txn.status, "timeout")
        self.assertEqual(txn.response_message, UPLOAD_TIMEOUT_MSG)

    @patch("pinelabsapi.services.requests.post")
    def test_cancel_paid_transaction_returns_400_no_pinelabs_call(self, mock_post):
        txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            transaction_number="PAIDCAN001",
            plutus_reference_id="90701",
            amount=Decimal("99.00"),
            requested_mode="card",
            status="success",
        )
        res = self.client.post(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/{txn.id}/cancel/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["message"], "This payment can no longer be cancelled.")
        mock_post.assert_not_called()

    @patch("pinelabsapi.services.requests.post")
    def test_old_status_url_uses_right_account_for_second_outlet(self, mock_post):
        outlet2 = Outlet.objects.create(
            company=self.company,
            gst_number="29ABCDE1234F1Z8",
            outlet_name="Pine Outlet 2",
            address="Mysore",
        )
        PineLabsCredential.objects.create(
            outlet=self.outlet,
            merchant_id="11111",
            client_id="11112",
            store_id="11113",
            security_token="tok-1",
            is_active=True,
        )
        PineLabsCredential.objects.create(
            outlet=outlet2,
            merchant_id="22221",
            client_id="22222",
            store_id="22223",
            security_token="tok-2",
            is_active=True,
        )
        PineLabsTransaction.objects.create(
            outlet=outlet2,
            transaction_number="OUT2TXN001",
            plutus_reference_id="90801",
            amount=Decimal("100.00"),
            requested_mode="card",
            status="initiated",
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "ResponseCode": 0,
            "ResponseMessage": "APPROVED",
        }
        res = self.client.post(
            f"/v1/counter/api/get-transaction-status/{self.owner.id}/",
            {"transaction_id": "90801"},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 200)
        sent_payload = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent_payload["MerchantID"], 22221)
        self.assertEqual(sent_payload["StoreID"], 22223)
        self.assertEqual(sent_payload["SecurityToken"], "tok-2")

    @patch("pinelabsapi.services.requests.post")
    def test_timeout_then_cash_settle_then_late_decline_keeps_order_settled(self, mock_post):
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="LATEDECL001",
            total_price=Decimal("500.00"),
            gst=Decimal("0.00"),
            status="payment_pending",
            payment_status="failed",
        )
        txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="LATEDECL001",
            plutus_reference_id="91001",
            amount=Decimal("500.00"),
            requested_mode="card",
            status="timeout",
        )
        # Cash settles the order (status check returns still pending first)
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {"ResponseCode": 1001, "ResponseMessage": "PENDING"}
        res_cash = self.client.post(
            f"/v1/counter/api/order/{order.id}/settle/",
            {"payments": [{"amount": 500, "payment_mode": "cash"}]},
            format="json",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_cash.status_code, 200)

        # Late decline arrives via status endpoint
        mock_post.return_value.json.return_value = {"ResponseCode": 1, "ResponseMessage": "DECLINED"}
        res_late = self.client.get(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/{txn.id}/status/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res_late.status_code, 200)
        self.assertEqual(res_late.json()["data"]["status"], "failed")

        order.refresh_from_db()
        self.assertEqual(order.status, "settled")
        self.assertEqual(order.payment_status, "success")
        self.assertEqual(OrderPayment.objects.filter(order=order).count(), 1)
        self.assertEqual(OrderPayment.objects.get(order=order).payment_mode, "cash")

    @patch("pinelabsapi.services.time.sleep", return_value=None)
    @patch("pinelabsapi.services.requests.post")
    def test_background_thread_times_out_after_cash_settle_keeps_order_settled(self, mock_post, _mock_sleep):
        from pinelabsapi.services import poll_pinelabs_transaction_worker

        order = Order.objects.create(
            outlet=self.outlet,
            order_number="LATETO001",
            total_price=Decimal("500.00"),
            gst=Decimal("0.00"),
            status="settled",
            payment_status="success",
        )
        OrderPayment.objects.create(order=order, amount=Decimal("500.00"), payment_mode="cash")
        txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="LATETO001",
            plutus_reference_id="91002",
            amount=Decimal("500.00"),
            requested_mode="card",
            status="initiated",
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {"ResponseCode": 1001, "ResponseMessage": "WAITING"}

        with override_settings(PINELABS_AUTO_CANCEL_MINUTES=0):
            with patch("pinelabsapi.services.time.monotonic", side_effect=[0, 1, 999]):
                poll_pinelabs_transaction_worker(txn.id)

        txn.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(txn.status, "timeout")
        self.assertEqual(order.status, "settled")
        self.assertEqual(order.payment_status, "success")

    @patch("pinelabsapi.services.requests.post")
    def test_timeout_then_cash_settle_then_late_approval_saves_refund_message(self, mock_post):
        order = Order.objects.create(
            outlet=self.outlet,
            order_number="LATEAPP001",
            total_price=Decimal("500.00"),
            gst=Decimal("0.00"),
            status="settled",
            payment_status="success",
        )
        OrderPayment.objects.create(order=order, amount=Decimal("500.00"), payment_mode="cash")
        txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="LATEAPP001",
            plutus_reference_id="91003",
            amount=Decimal("500.00"),
            requested_mode="card",
            status="timeout",
            pending_payments=[{"amount": "500.00", "payment_mode": "card"}],
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {"ResponseCode": 0, "ResponseMessage": "APPROVED"}

        res = self.client.get(
            f"/v1/pinelabs/api/transactions/{self.outlet.id}/{txn.id}/status/",
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
        )
        self.assertEqual(res.status_code, 200)
        txn.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(txn.status, "success")
        self.assertEqual(txn.response_message, "Approved after the order was already closed. Refund needed.")
        self.assertEqual(OrderPayment.objects.filter(order=order).count(), 1)
        self.assertEqual(OrderPayment.objects.get(order=order).payment_mode, "cash")
        self.assertEqual(order.status, "settled")

    def test_old_timeout_fails_while_newer_is_initiated_keeps_order_pending(self):
        from pinelabsapi.services import fail_pinelabs_transaction

        order = Order.objects.create(
            outlet=self.outlet,
            order_number="NEWERINIT001",
            total_price=Decimal("500.00"),
            gst=Decimal("0.00"),
            status="payment_pending",
            payment_status="pending",
        )
        old_txn = PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="NEWERINIT001_1",
            plutus_reference_id="91004",
            amount=Decimal("500.00"),
            requested_mode="card",
            status="timeout",
        )
        PineLabsTransaction.objects.create(
            outlet=self.outlet,
            order=order,
            transaction_number="NEWERINIT001_2",
            plutus_reference_id="91005",
            amount=Decimal("500.00"),
            requested_mode="card",
            status="initiated",
        )
        fail_pinelabs_transaction(old_txn, "failed", "1", "DECLINED", {"ResponseCode": 1})

        old_txn.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(old_txn.status, "failed")
        self.assertEqual(order.status, "payment_pending")
        self.assertEqual(order.payment_status, "pending")
