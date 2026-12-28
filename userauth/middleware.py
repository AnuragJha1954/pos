import json
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from rest_framework.authtoken.models import Token

from inventory.models import InventoryItem
from qr.models import AdvertisementBanner, SpecialMenu
from userauth.security import get_company_active_plan_assignment, get_user_company
from v1.models import (
    Category,
    Company,
    Employee,
    Expense,
    KOTDevice,
    Menu,
    Order,
    OrderItem,
    Outlet,
    Product,
    ProductVariant,
    Table,
)

User = get_user_model()

PLAN_INACTIVE_MSG = "Your plan is inactive or expired. Please contact support."
PLAN_COMPANY_NOT_FOUND_MSG = "Company could not be identified for plan verification."

SKIP_PREFIXES = (
    "/admin/",
    "/apidocs/",
    "/static/",
    "/media/",
    "/v1/auth/",
    "/api/subscriptions/",
    "/v1/helpdesk/",
)

SKIP_EXACT_SUFFIXES = (
    "/kot-login/",
    "/kot/check-status/",
)

URL_RECORD_KEYS = (
    "company_id",
    "outlet_id",
    "order_id",
    "order_number",
    "table_id",
    "item_id",
    "employee_id",
    "user_id",
    "menu_id",
    "banner_id",
    "product_id",
    "variant_id",
    "category_id",
    "expense_id",
)


def _plan_error(code, message):
    return JsonResponse(
        {
            "error": True,
            "code": code,
            "message": message,
            "detail": message,
        },
        status=403,
    )


def _extract_auth_token_key(request):
    auth = request.headers.get("Authorization", "").strip()
    if not auth:
        return None
    parts = auth.split()
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2 and parts[0] in ("Token", "Bearer"):
        return parts[1]
    return None


def _resolve_company_from_key(key, value, path):
    """
    Resolve (company, had_identifier) from a single key/value pair.
    Returns (Company | None, bool).
    """
    if value is None or value == "":
        return None, False

    if key == "company_id":
        obj = Company.objects.filter(id=value).first()
        return obj, True

    if key in ("outlet_id", "outlet"):
        obj = Outlet.objects.select_related("company").filter(id=value).first()
        return (obj.company if obj else None), True

    if key == "order_id":
        obj = Order.objects.select_related("outlet__company").filter(id=value).first()
        return (obj.outlet.company if obj and obj.outlet else None), True

    if key == "order_number":
        obj = Order.objects.select_related("outlet__company").filter(order_number=value).first()
        return (obj.outlet.company if obj and obj.outlet else None), True

    if key == "table_id":
        obj = None
        if str(value).isdigit():
            obj = Table.objects.select_related("outlet__company").filter(id=int(value)).first()
        if obj is None:
            obj = Table.objects.select_related("outlet__company").filter(table_id=str(value)).first()
        return (obj.outlet.company if obj and obj.outlet else None), True

    if key in ("item_id", "item"):
        if "/v1/inventory/" in path:
            obj = InventoryItem.objects.select_related("outlet__company").filter(id=value).first()
            return (obj.outlet.company if obj and obj.outlet else None), True
        obj = OrderItem.objects.select_related("order__outlet__company").filter(id=value).first()
        return (obj.order.outlet.company if obj and obj.order and obj.order.outlet else None), True

    if key == "employee_id":
        obj = Employee.objects.select_related("company").filter(id=value).first()
        return (obj.company if obj else None), True

    if key == "user_id":
        user_obj = User.objects.filter(id=value).first()
        if not user_obj:
            return None, True
        company = getattr(user_obj, "company", None)
        if not company:
            emp = Employee.objects.filter(user=user_obj).select_related("company").first()
            company = emp.company if emp else None
        return company, True

    if key == "menu_id":
        if "/v1/qr/" in path:
            obj = SpecialMenu.objects.select_related("outlet__company").filter(id=value).first()
        else:
            obj = Menu.objects.select_related("outlet__company").filter(id=value).first()
        return (obj.outlet.company if obj and obj.outlet else None), True

    if key == "banner_id":
        obj = AdvertisementBanner.objects.select_related("outlet__company").filter(id=value).first()
        return (obj.outlet.company if obj and obj.outlet else None), True

    if key == "product_id":
        obj = Product.objects.select_related("outlet__company").filter(id=value).first()
        return (obj.outlet.company if obj and obj.outlet else None), True

    if key == "variant_id":
        obj = ProductVariant.objects.select_related("product__outlet__company").filter(id=value).first()
        return (obj.product.outlet.company if obj and obj.product and obj.product.outlet else None), True

    if key == "category_id":
        obj = Category.objects.select_related("outlet__company").filter(id=value).first()
        return (obj.outlet.company if obj and obj.outlet else None), True

    if key == "expense_id":
        obj = Expense.objects.select_related("outlet__company").filter(id=value).first()
        return (obj.outlet.company if obj and obj.outlet else None), True

    if key == "ptrn":
        obj = Order.objects.select_related("outlet__company").filter(plutus_transaction_reference_id=value).first()
        if obj and obj.outlet:
            return obj.outlet.company, True
        from pinelabsapi.models import PineLabsTransaction
        txn = PineLabsTransaction.objects.select_related("outlet__company").filter(plutus_reference_id=value).first()
        return (txn.outlet.company if txn and txn.outlet else None), True

    if key == "device_id":
        dev = KOTDevice.objects.select_related("registered_by__company").filter(device_id=value).first()
        return (dev.registered_by.company if dev and dev.registered_by else None), True

    return None, False


def _resolve_company_from_body(request):
    """
    Inspect JSON body (only when content_type is application/json) to find a company.
    Returns (Company | None, bool_had_identifier).
    """
    content_type = (request.content_type or "").lower()
    if content_type != "application/json":
        return None, False

    try:
        raw_body = request.body
        if not raw_body:
            return None, False
        data = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, False

    if not isinstance(data, dict):
        return None, False

    path = request.path
    had_identifier = False

    body_keys = list(URL_RECORD_KEYS) + ["outlet", "item", "ptrn", "device_id"]
    for key in body_keys:
        if key in data and data[key] not in (None, ""):
            try:
                company, identified = _resolve_company_from_key(key, data[key], path)
            except (ValueError, TypeError):
                return None, True
            had_identifier = had_identifier or identified
            if company is not None:
                return company, True

    # Check item_ids list (e.g., inventory mark-out-of-stock)
    item_ids = data.get("item_ids")
    if isinstance(item_ids, list) and item_ids:
        had_identifier = True
        for iid in item_ids:
            try:
                company, _ = _resolve_company_from_key("item_id", iid, path)
            except (ValueError, TypeError):
                continue
            if company is not None:
                return company, True

    # Check items[].item_id (e.g., bulk-update order items, inventory restock)
    items = data.get("items")
    if isinstance(items, list) and items:
        for entry in items:
            if isinstance(entry, dict) and entry.get("item_id") not in (None, ""):
                had_identifier = True
                try:
                    company, _ = _resolve_company_from_key("item_id", entry["item_id"], path)
                except (ValueError, TypeError):
                    continue
                if company is not None:
                    return company, True

    return None, had_identifier


class PlanCheckMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method == "OPTIONS":
            return None

        if getattr(request, "user", None) and request.user.is_authenticated and request.user.is_superuser:
            return None

        path = request.path
        if any(path.startswith(prefix) for prefix in SKIP_PREFIXES):
            return None
        if any(path.endswith(suffix) for suffix in SKIP_EXACT_SUFFIXES):
            return None

        # 1. Check token in Authorization header
        token_company = None
        has_token = False
        token_key = _extract_auth_token_key(request)
        if token_key:
            token_obj = Token.objects.select_related("user").filter(key=token_key).first()
            if token_obj:
                has_token = True
                if token_obj.user.is_superuser:
                    return None
                token_company = get_user_company(token_obj.user)
                if not token_company or not get_company_active_plan_assignment(token_company):
                    return _plan_error("PLAN_INACTIVE", PLAN_INACTIVE_MSG)

        # 2. Check record in URL kwargs, then JSON body if URL had none
        record_company = None
        had_url_identifier = False
        for key in URL_RECORD_KEYS:
            if key in view_kwargs:
                had_url_identifier = True
                try:
                    company, _ = _resolve_company_from_key(key, view_kwargs[key], path)
                except (ValueError, TypeError):
                    company = None
                if company is not None:
                    record_company = company
                    break

        had_body_identifier = False
        if not had_url_identifier:
            record_company, had_body_identifier = _resolve_company_from_body(request)

        if record_company is not None:
            if not get_company_active_plan_assignment(record_company):
                return _plan_error("PLAN_INACTIVE", PLAN_INACTIVE_MSG)

        if not has_token and record_company is None:
            if had_url_identifier or had_body_identifier:
                # An ID was given but the record does not exist; let the view return its own error.
                return None
            return _plan_error("PLAN_COMPANY_NOT_FOUND", PLAN_COMPANY_NOT_FOUND_MSG)

        return None
