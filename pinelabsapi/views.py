from decimal import Decimal, InvalidOperation

from django.shortcuts import get_object_or_404
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from userauth.security import IsCompanyStaff, get_user_company
from v1.models import Order, Outlet
from .models import PineLabsTransaction
from .services import (
    PineLabsConfigError,
    PineLabsRequestError,
    cancel_pinelabs_transaction,
    check_pinelabs_transaction_status,
    initiate_pinelabs_transaction,
)


def _serialize_txn(txn):
    return {
        "transaction_id": txn.id,
        "transaction_number": txn.transaction_number,
        "plutus_reference_id": txn.plutus_reference_id,
        "order_id": txn.order_id,
        "amount": float(txn.amount),
        "payment_mode": txn.requested_mode,
        "status": txn.status,
        "message": txn.response_message or "",
    }


def _check_outlet_and_pinelabs_access(request, outlet):
    user_company = get_user_company(request.user)
    if not user_company or outlet.company_id != user_company.id:
        return Response(
            {"error": True, "message": "You do not have access to this outlet."},
            status=status.HTTP_403_FORBIDDEN,
        )
    if not outlet.company.has_pine_labs:
        return Response(
            {
                "error": True,
                "code": "PINE_LABS_DISABLED",
                "message": "Pine Labs is not enabled for this company.",
            },
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


PINELABS_TXN_DATA_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "transaction_id": openapi.Schema(type=openapi.TYPE_INTEGER, example=12),
        "transaction_number": openapi.Schema(type=openapi.TYPE_STRING, example="PL1735400000123"),
        "plutus_reference_id": openapi.Schema(type=openapi.TYPE_STRING, x_nullable=True, example="12345678"),
        "order_id": openapi.Schema(type=openapi.TYPE_INTEGER, x_nullable=True, example=None),
        "amount": openapi.Schema(type=openapi.TYPE_NUMBER, example=420.50),
        "payment_mode": openapi.Schema(type=openapi.TYPE_STRING, enum=["card", "upi"], example="card"),
        "status": openapi.Schema(
            type=openapi.TYPE_STRING,
            enum=["initiated", "success", "failed", "cancelled", "timeout"],
            example="initiated",
        ),
        "message": openapi.Schema(type=openapi.TYPE_STRING, example="PineLabs Transaction Initiated. Awaiting tap."),
    },
)

PINELABS_SUCCESS_RESPONSE = openapi.Response(
    description="Success",
    schema=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "error": openapi.Schema(type=openapi.TYPE_BOOLEAN, example=False),
            "data": PINELABS_TXN_DATA_SCHEMA,
        },
    ),
)

PINELABS_ERROR_SCHEMA = openapi.Schema(
    type=openapi.TYPE_OBJECT,
    properties={
        "error": openapi.Schema(type=openapi.TYPE_BOOLEAN, example=True),
        "message": openapi.Schema(type=openapi.TYPE_STRING),
    },
)

PINELABS_403_RESPONSE = openapi.Response(
    description="Forbidden (no outlet access or `code: PINE_LABS_DISABLED`)",
    schema=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "error": openapi.Schema(type=openapi.TYPE_BOOLEAN, example=True),
            "code": openapi.Schema(type=openapi.TYPE_STRING, example="PINE_LABS_DISABLED"),
            "message": openapi.Schema(type=openapi.TYPE_STRING, example="Pine Labs is not enabled for this company."),
        },
    ),
)

PINELABS_502_RESPONSE = openapi.Response(
    description="Bad Gateway (the Pine Labs server could not be reached)",
    schema=PINELABS_ERROR_SCHEMA,
)


@swagger_auto_schema(
    method="post",
    operation_summary="Initiate standalone Pine Labs payment",
    operation_description=(
        "Initiates a Pine Labs terminal payment that is not linked to an order. "
        "Works only when `has_pine_labs` is ON for the company. "
        "Note: placing or settling an order by card or UPI starts the machine payment automatically."
    ),
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=["amount", "payment_mode"],
        properties={
            "amount": openapi.Schema(type=openapi.TYPE_NUMBER, description="Amount in rupees (must be greater than 0)", example=420.50),
            "payment_mode": openapi.Schema(type=openapi.TYPE_STRING, enum=["card", "upi"], example="card"),
        },
    ),
    responses={
        200: PINELABS_SUCCESS_RESPONSE,
        400: openapi.Response("Bad Request (invalid amount/payment_mode or missing Pine Labs configuration)", PINELABS_ERROR_SCHEMA),
        403: PINELABS_403_RESPONSE,
        404: openapi.Response("Outlet not found", PINELABS_ERROR_SCHEMA),
        502: PINELABS_502_RESPONSE,
    },
)
@api_view(["POST"])
@permission_classes([IsCompanyStaff])
def initiate_transaction(request, outlet_id):
    outlet = get_object_or_404(Outlet.objects.select_related("company"), id=outlet_id)
    denied = _check_outlet_and_pinelabs_access(request, outlet)
    if denied:
        return denied

    raw_amount = request.data.get("amount")
    payment_mode = str(request.data.get("payment_mode", "")).strip().lower()

    if raw_amount is None or raw_amount == "":
        return Response({"error": True, "message": "amount is required."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        amount_dec = Decimal(str(raw_amount))
        if amount_dec <= 0:
            raise ValueError("Amount must be positive")
    except (InvalidOperation, ValueError):
        return Response({"error": True, "message": "Invalid amount."}, status=status.HTTP_400_BAD_REQUEST)

    if payment_mode not in ("card", "upi"):
        return Response(
            {"error": True, "message": "payment_mode must be 'card' or 'upi'."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        txn = initiate_pinelabs_transaction(
            outlet=outlet,
            amount=amount_dec,
            payment_mode=payment_mode,
            initiated_by=request.user,
        )
    except PineLabsConfigError as exc:
        return Response({"error": True, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    except PineLabsRequestError as exc:
        return Response({"error": True, "message": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    return Response({"error": False, "data": _serialize_txn(txn)}, status=status.HTTP_200_OK)


@swagger_auto_schema(
    method="get",
    operation_summary="Get Pine Labs transaction status",
    operation_description=(
        "Polls Pine Labs for an `initiated` or `timeout` transaction, updates the local record, and returns its latest state. "
        "Works only when `has_pine_labs` is ON for the company. "
        "Placing or settling an order by card or UPI starts the machine payment automatically."
    ),
    responses={
        200: PINELABS_SUCCESS_RESPONSE,
        400: openapi.Response("Bad Request (missing Pine Labs configuration)", PINELABS_ERROR_SCHEMA),
        403: PINELABS_403_RESPONSE,
        404: openapi.Response("Outlet or transaction not found", PINELABS_ERROR_SCHEMA),
        502: PINELABS_502_RESPONSE,
    },
)
@api_view(["GET"])
@permission_classes([IsCompanyStaff])
def transaction_status(request, outlet_id, transaction_id):
    outlet = get_object_or_404(Outlet.objects.select_related("company"), id=outlet_id)
    denied = _check_outlet_and_pinelabs_access(request, outlet)
    if denied:
        return denied

    txn = get_object_or_404(PineLabsTransaction, id=transaction_id, outlet=outlet)

    if txn.status in ("initiated", "timeout") and txn.plutus_reference_id:
        try:
            txn = check_pinelabs_transaction_status(txn)
        except PineLabsConfigError as exc:
            return Response({"error": True, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except PineLabsRequestError as exc:
            return Response({"error": True, "message": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    return Response({"error": False, "data": _serialize_txn(txn)}, status=status.HTTP_200_OK)


@swagger_auto_schema(
    method="post",
    operation_summary="Cancel Pine Labs transaction",
    operation_description=(
        "Cancels an `initiated` or `timeout` Pine Labs transaction using the stored amount. No request body is needed. "
        "Works only when `has_pine_labs` is ON for the company. "
        "Placing or settling an order by card or UPI starts the machine payment automatically."
    ),
    responses={
        200: PINELABS_SUCCESS_RESPONSE,
        400: openapi.Response("Bad Request (already finished, missing reference ID, or missing configuration)", PINELABS_ERROR_SCHEMA),
        403: PINELABS_403_RESPONSE,
        404: openapi.Response("Outlet or transaction not found", PINELABS_ERROR_SCHEMA),
        502: PINELABS_502_RESPONSE,
    },
)
@api_view(["POST"])
@permission_classes([IsCompanyStaff])
def cancel_transaction_view(request, outlet_id, transaction_id):
    outlet = get_object_or_404(Outlet.objects.select_related("company"), id=outlet_id)
    denied = _check_outlet_and_pinelabs_access(request, outlet)
    if denied:
        return denied

    txn = get_object_or_404(PineLabsTransaction, id=transaction_id, outlet=outlet)
    if txn.status not in ("initiated", "timeout"):
        return Response(
            {"error": True, "message": "This payment can no longer be cancelled."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not txn.plutus_reference_id:
        return Response(
            {"error": True, "message": "Transaction has no Plutus reference ID to cancel."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        txn = cancel_pinelabs_transaction(txn)
    except PineLabsConfigError as exc:
        return Response({"error": True, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    except PineLabsRequestError as exc:
        return Response({"error": True, "message": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    return Response({"error": False, "data": _serialize_txn(txn)}, status=status.HTTP_200_OK)


@swagger_auto_schema(
    method="get",
    operation_summary="Get latest Pine Labs transaction for an order",
    operation_description=(
        "Returns the latest Pine Labs transaction linked to an order. "
        "Works only when `has_pine_labs` is ON for the company. "
        "Placing or settling an order by card or UPI starts the machine payment automatically."
    ),
    responses={
        200: PINELABS_SUCCESS_RESPONSE,
        403: PINELABS_403_RESPONSE,
        404: openapi.Response("Order or transaction not found", PINELABS_ERROR_SCHEMA),
    },
)
@api_view(["GET"])
@permission_classes([IsCompanyStaff])
def order_latest_transaction(request, order_id):
    order = get_object_or_404(Order.objects.select_related("outlet__company"), id=order_id)
    denied = _check_outlet_and_pinelabs_access(request, order.outlet)
    if denied:
        return denied

    txn = PineLabsTransaction.objects.filter(order=order).order_by("-created_at", "-id").first()
    if not txn:
        return Response(
            {"error": True, "message": "No Pine Labs transaction found for this order."},
            status=status.HTTP_404_NOT_FOUND,
        )

    return Response({"error": False, "data": _serialize_txn(txn)}, status=status.HTTP_200_OK)
