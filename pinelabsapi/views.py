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


@swagger_auto_schema(
    method="post",
    operation_summary="Initiate Pine Labs transaction",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=["amount", "payment_mode"],
        properties={
            "amount": openapi.Schema(type=openapi.TYPE_NUMBER, description="Amount in rupees"),
            "payment_mode": openapi.Schema(type=openapi.TYPE_STRING, enum=["card", "upi"]),
        },
    ),
    responses={200: "Transaction initiated", 400: "Bad Request", 403: "Forbidden"},
    tags=["PineLabs"],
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
    operation_summary="Check Pine Labs transaction status",
    responses={200: "Transaction status", 403: "Forbidden", 404: "Not Found"},
    tags=["PineLabs"],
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
    responses={200: "Transaction cancel response", 400: "Bad Request", 403: "Forbidden", 404: "Not Found"},
    tags=["PineLabs"],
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
    responses={200: "Latest transaction", 403: "Forbidden", 404: "Not Found"},
    tags=["PineLabs"],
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
