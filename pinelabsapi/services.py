import logging
import random
import string
import threading
import time
from datetime import timedelta
from decimal import Decimal

import requests
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, close_old_connections, transaction
from django.db.models import Q
from django.utils import timezone

from v1.models import Order, OrderPayment
from v1.order_status import CLOSED_STATUSES, mark_paid
from .models import PineLabsCredential, PineLabsTransaction

logger = logging.getLogger(__name__)
User = get_user_model()

PINELABS_TIMEOUT_SECONDS = 30
FINAL_FAILURE_KEYWORDS = ("CANCELLED", "DECLINED", "FAILED", "VOIDED")


class PineLabsConfigError(Exception):
    pass


class PineLabsRequestError(Exception):
    pass


class PineLabsTimeoutError(PineLabsRequestError):
    pass


class PineLabsAlreadyInProgressError(Exception):
    pass


UPLOAD_TIMEOUT_MSG = "No reply from Pine Labs. Check the machine before trying again."
UNREACHABLE_CHECK_MSG = "Could not confirm the previous card/UPI payment. Check the machine before trying again."


def generate_transaction_number():
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=12))


def rupees_to_paise(amount):
    """Convert rupee amount to whole-number paise using Decimal."""
    dec = Decimal(str(amount))
    return int((dec * Decimal("100")).quantize(Decimal("1")))


def resolve_allowed_payment_mode(payment_mode):
    """Map 'card', 'upi', or 'card|upi' (or raw '1'/'10'/'1|10') to Pine Labs AllowedPaymentMode."""
    if not payment_mode:
        return "1"
    raw = str(payment_mode).strip().lower()
    if raw in ("1", "10", "1|10"):
        return raw
    parts = [p.strip() for p in raw.replace(",", "|").split("|") if p.strip()]
    has_card = "card" in parts or "1" in parts
    has_upi = "upi" in parts or "10" in parts
    if has_card and has_upi:
        return "1|10"
    if has_upi:
        return "10"
    return "1"


def normalize_requested_mode(payment_mode):
    if not payment_mode:
        return "card"
    raw = str(payment_mode).strip().lower()
    if raw == "1":
        return "card"
    if raw == "10":
        return "upi"
    if raw == "1|10":
        return "card|upi"
    parts = [p.strip() for p in raw.replace(",", "|").split("|") if p.strip()]
    has_card = "card" in parts
    has_upi = "upi" in parts
    if has_card and has_upi:
        return "card|upi"
    if has_upi:
        return "upi"
    return "card"


def get_company_owner_username(company):
    if not company:
        return "system"
    owner = (
        User.objects.filter(company=company, role="manager").order_by("id").first()
        or User.objects.filter(company=company).order_by("id").first()
    )
    return owner.username if owner else "system"


def _coerce_cred_id(val):
    s = str(val).strip()
    return int(s) if s.isdigit() else s


def get_outlet_pinelabs_credentials(outlet):
    """Return active PineLabsCredential values or UAT settings fallback."""
    cred = PineLabsCredential.objects.filter(outlet=outlet, is_active=True).first()
    if cred:
        return {
            "merchant_id": _coerce_cred_id(cred.merchant_id),
            "client_id": _coerce_cred_id(cred.client_id),
            "store_id": _coerce_cred_id(cred.store_id),
            "security_token": cred.security_token,
        }

    base_url = getattr(settings, "PINELABS_BASE_URL", "")
    if "uat" in base_url.lower():
        return {
            "merchant_id": settings.PINELABS_MERCHANT_ID,
            "client_id": settings.PINELABS_CLIENT_ID,
            "store_id": settings.PINELABS_STORE_ID,
            "security_token": settings.PINELABS_SECURITY_TOKEN,
        }

    raise PineLabsConfigError("Pine Labs is not configured for this outlet")


def _auto_cancel_minutes():
    return int(getattr(settings, "PINELABS_AUTO_CANCEL_MINUTES", 3))


def _post_pinelabs(endpoint_name, payload):
    base_url = getattr(settings, "PINELABS_BASE_URL", "").rstrip("/")
    url = f"{base_url}/{endpoint_name}"
    try:
        resp = requests.post(url, json=payload, timeout=PINELABS_TIMEOUT_SECONDS)
        data = resp.json()
    except requests.exceptions.Timeout as exc:
        logger.warning("PineLabs request timed out for %s: %s", endpoint_name, exc)
        raise PineLabsTimeoutError(UPLOAD_TIMEOUT_MSG) from exc
    except Exception as exc:
        logger.warning("PineLabs request failed for %s: %s", endpoint_name, exc)
        raise PineLabsRequestError("Unable to reach Pine Labs. Please try again.") from exc
    return data, resp.status_code


def _is_response_success(data):
    if not isinstance(data, dict):
        return False
    code = data.get("ResponseCode")
    return code is not None and str(code).strip() == "0"


def _classify_status_response(data):
    """
    Returns ('success' | 'cancelled' | 'failed' | 'initiated', resp_code, resp_msg).
    """
    resp_code = str(data.get("ResponseCode", ""))
    resp_msg = str(data.get("ResponseMessage", "") or "")
    upper_msg = resp_msg.upper()

    if resp_code.strip() == "0":
        return "success", resp_code, resp_msg

    if any(kw in upper_msg for kw in FINAL_FAILURE_KEYWORDS):
        final_status = "cancelled" if "CANCELLED" in upper_msg else "failed"
        return final_status, resp_code, resp_msg

    return "initiated", resp_code, resp_msg


def _broadcast_order_ws(outlet_id, message, order_data):
    try:
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f"outlet_{outlet_id}_orders",
                {
                    "type": "new_order_notification",
                    "message": message,
                    "order_data": order_data,
                },
            )
    except Exception as exc:
        logger.warning("WebSocket broadcast failed for outlet %s: %s", outlet_id, exc)


def expire_stale_unreferenced_transactions(order):
    """Mark initiated transactions with no plutus_reference_id older than 2 minutes as timeout."""
    if not order:
        return 0
    cutoff = timezone.now() - timedelta(minutes=2)
    return PineLabsTransaction.objects.filter(
        order=order,
        status="initiated",
        updated_at__lt=cutoff,
    ).filter(
        Q(plutus_reference_id__isnull=True) | Q(plutus_reference_id="")
    ).update(
        status="timeout",
        response_message=UPLOAD_TIMEOUT_MSG,
    )


def initiate_pinelabs_transaction(
    outlet,
    amount,
    payment_mode="card",
    order=None,
    transaction_number=None,
    pending_payments=None,
    initiated_by=None,
    user_id_override=None,
):
    """
    Create a PineLabsTransaction and call UploadBilledTransaction.
    `amount` is in rupees (Decimal/str/numeric). Sent to Pine Labs in paise.
    """
    creds = get_outlet_pinelabs_credentials(outlet)
    amount_dec = Decimal(str(amount)).quantize(Decimal("0.01"))
    paise_amount = rupees_to_paise(amount_dec)
    allowed_mode = resolve_allowed_payment_mode(payment_mode)
    normalized_mode = normalize_requested_mode(payment_mode)
    txn_number = transaction_number or (order.order_number if order and not PineLabsTransaction.objects.filter(transaction_number=order.order_number).exists() else generate_transaction_number())
    user_id_str = user_id_override or get_company_owner_username(outlet.company)

    if order:
        expire_stale_unreferenced_transactions(order)

    try:
        with transaction.atomic():
            txn = PineLabsTransaction.objects.create(
                outlet=outlet,
                order=order,
                transaction_number=txn_number,
                amount=amount_dec,
                requested_mode=normalized_mode,
                status="initiated",
                pending_payments=pending_payments,
                initiated_by=initiated_by,
            )
    except IntegrityError as exc:
        raise PineLabsAlreadyInProgressError("A Pine Labs payment is already in progress for this order.") from exc

    payload = {
        "TransactionNumber": txn_number,
        "SequenceNumber": 1,
        "AllowedPaymentMode": allowed_mode,
        "Amount": paise_amount,
        "UserID": user_id_str,
        "MerchantID": creds["merchant_id"],
        "ClientID": creds["client_id"],
        "StoreID": creds["store_id"],
        "SecurityToken": creds["security_token"],
        "AutoCancelDurationInMinutes": _auto_cancel_minutes(),
    }

    try:
        data, _ = _post_pinelabs("UploadBilledTransaction", payload)
    except PineLabsTimeoutError:
        txn.status = "timeout"
        txn.response_message = UPLOAD_TIMEOUT_MSG
        txn.save(update_fields=["status", "response_message", "updated_at"])
        raise
    except PineLabsRequestError:
        txn.status = "failed"
        txn.response_message = "Unable to reach Pine Labs. Please try again."
        txn.save(update_fields=["status", "response_message", "updated_at"])
        raise

    ptrn = data.get("PlutusTransactionReferenceID")
    resp_code = str(data.get("ResponseCode", ""))
    resp_msg = str(data.get("ResponseMessage", "") or "")

    txn.plutus_reference_id = str(ptrn) if ptrn is not None else None
    txn.response_code = resp_code
    txn.response_message = resp_msg
    txn.raw_response = data

    if not _is_response_success(data) or not ptrn:
        txn.status = "failed"
        txn.save()
        return txn

    txn.save()
    return txn


def finalize_pinelabs_transaction(txn, status_data, resp_code="0", resp_msg="APPROVED"):
    """
    Atomically mark a PineLabsTransaction as success (only if still 'initiated' or 'timeout')
    and settle the linked Order once.
    """
    with transaction.atomic():
        updated = PineLabsTransaction.objects.filter(
            id=txn.id,
            status__in=["initiated", "timeout"],
        ).update(
            status="success",
            response_code=str(resp_code),
            response_message=str(resp_msg),
            raw_response=status_data,
        )
        if updated == 0:
            txn.refresh_from_db()
            return txn, False

        txn.refresh_from_db()

        if txn.order_id:
            order = Order.objects.select_for_update().select_related("table_number").get(id=txn.order_id)
            if order.status in CLOSED_STATUSES or order.payment_status == "success":
                refund_msg = "Approved after the order was already closed. Refund needed."
                PineLabsTransaction.objects.filter(id=txn.id).update(response_message=refund_msg)
                txn.refresh_from_db()
                order_id_val = order.id
                order_status_val = order.status
                order_payment_status_val = order.payment_status
                transaction.on_commit(
                    lambda: _broadcast_order_ws(
                        txn.outlet_id,
                        "PineLabs Payment Approved After Order Closed - Refund Needed",
                        {
                            "order_id": order_id_val,
                            "status": order_status_val,
                            "payment_status": order_payment_status_val,
                            "pine_labs_msg": str(resp_msg).upper(),
                        },
                    )
                )
                return txn, True

            order.pine_transaction_number = txn.transaction_number
            order.plutus_transaction_reference_id = txn.plutus_reference_id
            order.pine_response = status_data

            # Determine real mode
            real_mode = txn.requested_mode
            if "|" in real_mode:
                pine_mode_raw = str(
                    status_data.get("PaymentMode")
                    or status_data.get("AcquirerName")
                    or ""
                ).lower()
                real_mode = "upi" if "upi" in pine_mode_raw else "card"
            order.pine_payment_mode = real_mode
            order.mode = real_mode
            mark_paid(order)
            order.save()

            if txn.pending_payments:
                for p in txn.pending_payments:
                    p_mode = p.get("payment_mode", real_mode)
                    p_tx_id = p.get("transaction_id")
                    if p_mode in ("card", "upi") and not p_tx_id:
                        p_tx_id = txn.plutus_reference_id
                    OrderPayment.objects.create(
                        order=order,
                        amount=Decimal(str(p.get("amount", "0"))),
                        payment_mode=p_mode,
                        transaction_id=p_tx_id,
                    )
            else:
                OrderPayment.objects.create(
                    order=order,
                    amount=txn.amount,
                    payment_mode=real_mode,
                    transaction_id=txn.plutus_reference_id,
                )

            table = order.table_number
            if table:
                table.status = "paid"
                table.current_order = None
                table.save()

            real_order_status = order.status
            transaction.on_commit(
                lambda: _broadcast_order_ws(
                    txn.outlet_id,
                    "PineLabs Payment Confirmed",
                    {
                        "order_id": order.id,
                        "status": real_order_status,
                        "payment_status": "success",
                        "pine_labs_msg": str(resp_msg).upper(),
                    },
                )
            )

    return txn, True


def fail_pinelabs_transaction(txn, final_status, resp_code, resp_msg, raw_data):
    """Atomically transition an initiated or timeout transaction to failed/cancelled/timeout and update order."""
    with transaction.atomic():
        updated = PineLabsTransaction.objects.filter(
            id=txn.id,
            status__in=["initiated", "timeout"],
        ).update(
            status=final_status,
            response_code=str(resp_code) if resp_code is not None else None,
            response_message=str(resp_msg) if resp_msg is not None else None,
            raw_response=raw_data,
        )
        if updated == 0:
            txn.refresh_from_db()
            return txn, False

        txn.refresh_from_db()

        if txn.order_id:
            order = Order.objects.select_for_update().get(id=txn.order_id)
            has_newer_active = (
                PineLabsTransaction.objects.filter(
                    order_id=order.id,
                    status__in=["initiated", "success"],
                )
                .exclude(id=txn.id)
                .filter(
                    Q(created_at__gt=txn.created_at)
                    | Q(created_at=txn.created_at, id__gt=txn.id)
                )
                .exists()
            )
            if order.status not in CLOSED_STATUSES and order.payment_status != "success" and not has_newer_active:
                order.payment_status = "failed"
                order.status = "payment_pending"
                order.pine_response = raw_data
                order.save(update_fields=["payment_status", "status", "pine_response", "updated_at"])

                transaction.on_commit(
                    lambda: _broadcast_order_ws(
                        txn.outlet_id,
                        f"PineLabs Payment Failed: {resp_msg}",
                        {
                            "order_id": order.id,
                            "status": order.status,
                            "payment_status": "failed",
                            "pine_labs_msg": str(resp_msg).upper(),
                        },
                    )
                )

    return txn, True


def check_pinelabs_transaction_status(txn, user_id_override=None):
    """Query Pine Labs GetCloudBasedTxnStatus, update txn/order if terminal, and return txn."""
    creds = get_outlet_pinelabs_credentials(txn.outlet)
    user_id_str = user_id_override or get_company_owner_username(txn.outlet.company)

    payload = {
        "UserID": user_id_str,
        "MerchantID": creds["merchant_id"],
        "ClientID": creds["client_id"],
        "StoreID": creds["store_id"],
        "SecurityToken": creds["security_token"],
        "PlutusTransactionReferenceID": txn.plutus_reference_id,
    }

    data, _ = _post_pinelabs("GetCloudBasedTxnStatus", payload)
    classified, resp_code, resp_msg = _classify_status_response(data)

    if classified == "success":
        txn, _ = finalize_pinelabs_transaction(txn, data, resp_code, resp_msg)
        return txn

    if classified in ("cancelled", "failed"):
        txn, _ = fail_pinelabs_transaction(txn, classified, resp_code, resp_msg, data)
        return txn

    # Still waiting
    txn.response_code = resp_code
    txn.response_message = resp_msg
    txn.raw_response = data
    txn.save(update_fields=["response_code", "response_message", "raw_response", "updated_at"])
    return txn


def cancel_pinelabs_transaction(txn, user_id_override=None):
    """Call Pine Labs CancelTransaction using stored amount (in paise)."""
    creds = get_outlet_pinelabs_credentials(txn.outlet)
    user_id_str = user_id_override or get_company_owner_username(txn.outlet.company)

    payload = {
        "UserID": user_id_str,
        "MerchantID": creds["merchant_id"],
        "ClientID": creds["client_id"],
        "StoreID": creds["store_id"],
        "SecurityToken": creds["security_token"],
        "PlutusTransactionReferenceID": txn.plutus_reference_id,
        "Amount": rupees_to_paise(txn.amount),
    }

    data, _ = _post_pinelabs("CancelTransaction", payload)
    resp_code = str(data.get("ResponseCode", ""))
    resp_msg = str(data.get("ResponseMessage", "") or "")

    if _is_response_success(data):
        fail_pinelabs_transaction(txn, "cancelled", resp_code, resp_msg or "CANCELLED", data)
        txn.refresh_from_db()
    else:
        txn.response_code = resp_code
        txn.response_message = resp_msg
        txn.raw_response = data
        txn.save(update_fields=["response_code", "response_message", "raw_response", "updated_at"])

    return txn


def poll_pinelabs_transaction_worker(txn_id):
    """Background polling loop checking every 3s until auto_cancel_minutes + 30s."""
    close_old_connections()
    try:
        txn = PineLabsTransaction.objects.select_related("outlet__company", "order").filter(id=txn_id).first()
        if not txn or txn.status != "initiated" or not txn.plutus_reference_id:
            return

        max_seconds = (_auto_cancel_minutes() * 60) + 30
        deadline = time.monotonic() + max_seconds

        while time.monotonic() < deadline:
            time.sleep(3)
            close_old_connections()
            txn.refresh_from_db()
            if txn.status != "initiated":
                return
            try:
                txn = check_pinelabs_transaction_status(txn)
            except Exception as exc:
                logger.warning("PineLabs polling error for txn %s: %s", txn_id, exc)
                continue

            if txn.status != "initiated":
                return

        # Timed out
        txn.refresh_from_db()
        if txn.status == "initiated":
            fail_pinelabs_transaction(txn, "timeout", "TIMEOUT", "Transaction timed out", txn.raw_response)
    finally:
        close_old_connections()


def start_pinelabs_polling_thread(txn_id):
    t = threading.Thread(target=poll_pinelabs_transaction_worker, args=(txn_id,), daemon=True)
    t.start()
    return t


def raw_pinelabs_status_check(outlet, ptrn, user_id_override=None):
    """Raw status check helper for legacy counterapi endpoints."""
    creds = get_outlet_pinelabs_credentials(outlet)
    user_id_str = user_id_override or get_company_owner_username(outlet.company)
    payload = {
        "UserID": user_id_str,
        "MerchantID": creds["merchant_id"],
        "ClientID": creds["client_id"],
        "StoreID": creds["store_id"],
        "SecurityToken": creds["security_token"],
        "PlutusTransactionReferenceID": ptrn,
    }
    return _post_pinelabs("GetCloudBasedTxnStatus", payload)


def raw_pinelabs_cancel(outlet, ptrn, amount_rupees, user_id_override=None):
    """Raw cancel helper for legacy counterapi endpoints."""
    creds = get_outlet_pinelabs_credentials(outlet)
    user_id_str = user_id_override or get_company_owner_username(outlet.company)
    payload = {
        "UserID": user_id_str,
        "MerchantID": creds["merchant_id"],
        "ClientID": creds["client_id"],
        "StoreID": creds["store_id"],
        "SecurityToken": creds["security_token"],
        "PlutusTransactionReferenceID": ptrn,
        "Amount": rupees_to_paise(amount_rupees),
    }
    return _post_pinelabs("CancelTransaction", payload)
