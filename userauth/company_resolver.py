from django.contrib.auth import get_user_model

from inventory.models import InventoryItem, Supplier
from pinelabsapi.models import PineLabsTransaction
from qr.models import AdvertisementBanner, SpecialMenu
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
    StockRequest,
    Table,
)

User = get_user_model()

URL_RECORD_KEYS = (
    "company_id",
    "outlet_id",
    "order_id",
    "order_number",
    "table_id",
    "item_id",
    "employee_id",
    "user_id",
    "manager_id",
    "menu_id",
    "banner_id",
    "product_id",
    "variant_id",
    "category_id",
    "expense_id",
    "transaction_id",
)

BODY_SINGLE_KEYS = (
    "company",
    "company_id",
    "outlet",
    "outlet_id",
    "order_id",
    "order_number",
    "table_id",
    "category",
    "category_id",
    "product",
    "product_id",
    "product_variant",
    "variant_id",
    "item",
    "item_id",
    "supplier",
    "supplier_id",
    "employee_id",
    "user_id",
    "manager_id",
    "menu_id",
    "banner_id",
    "expense_id",
    "ptrn",
    "transaction_id",
    "device_id",
)

BODY_LIST_KEYS = {
    "products": "product_id",
    "product_ids": "product_id",
    "product_variant_ids": "variant_id",
    "item_ids": "item_id",
}


def resolve_company_from_key(key, value, path):
    """
    Resolve (company, had_identifier) from a single key/value pair.
    Returns (Company | None, bool).
    """
    if value is None or value == "":
        return None, False

    if isinstance(value, bool):
        return None, True

    try:
        if key in ("company_id", "company"):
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

        if key in ("user_id", "manager_id"):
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

        if key in ("product_id", "product"):
            obj = Product.objects.select_related("outlet__company").filter(id=value).first()
            return (obj.outlet.company if obj and obj.outlet else None), True

        if key in ("variant_id", "product_variant"):
            obj = ProductVariant.objects.select_related("product__outlet__company").filter(id=value).first()
            return (obj.product.outlet.company if obj and obj.product and obj.product.outlet else None), True

        if key in ("category_id", "category"):
            obj = Category.objects.select_related("outlet__company").filter(id=value).first()
            return (obj.outlet.company if obj and obj.outlet else None), True

        if key == "expense_id":
            obj = Expense.objects.select_related("outlet__company").filter(id=value).first()
            return (obj.outlet.company if obj and obj.outlet else None), True

        if key in ("supplier_id", "supplier"):
            obj = Supplier.objects.select_related("outlet__company").filter(id=value).first()
            return (obj.outlet.company if obj and obj.outlet else None), True

        if key == "ptrn":
            obj = Order.objects.select_related("outlet__company").filter(plutus_transaction_reference_id=value).first()
            if obj and obj.outlet:
                return obj.outlet.company, True
            txn = PineLabsTransaction.objects.select_related("outlet__company").filter(plutus_reference_id=value).first()
            return (txn.outlet.company if txn and txn.outlet else None), True

        if key == "transaction_id":
            txn = PineLabsTransaction.objects.select_related("outlet__company").filter(id=value).first()
            return (txn.outlet.company if txn and txn.outlet else None), True

        if key == "device_id":
            dev = KOTDevice.objects.select_related("registered_by__company").filter(device_id=value).first()
            return (dev.registered_by.company if dev and dev.registered_by else None), True

        if key == "stock_request_id":
            sr = StockRequest.objects.select_related("outlet__company").filter(id=value).first()
            return (sr.outlet.company if sr and sr.outlet else None), True
    except (ValueError, TypeError):
        return None, True

    return None, False


def _collect_from_mapping(mapping, path, companies, skip_table_id=False, is_stock_request=False):
    if not isinstance(mapping, dict) and not hasattr(mapping, "get"):
        return

    for key in BODY_SINGLE_KEYS:
        if skip_table_id and key == "table_id":
            continue
        val = mapping.get(key)
        if val not in (None, ""):
            company, _ = resolve_company_from_key(key, val, path)
            if company is not None:
                companies.append(company)

    if is_stock_request and mapping.get("id") not in (None, ""):
        company, _ = resolve_company_from_key("stock_request_id", mapping.get("id"), path)
        if company is not None:
            companies.append(company)

    for list_key, target_key in BODY_LIST_KEYS.items():
        vals = mapping.get(list_key)
        if isinstance(vals, list):
            for entry in vals:
                if isinstance(entry, dict):
                    entry_val = entry.get("id") or entry.get(target_key)
                else:
                    entry_val = entry
                if entry_val not in (None, ""):
                    company, _ = resolve_company_from_key(target_key, entry_val, path)
                    if company is not None:
                        companies.append(company)

    items = mapping.get("items")
    if isinstance(items, list):
        for entry in items:
            if isinstance(entry, dict):
                _collect_from_mapping(
                    entry,
                    path,
                    companies,
                    skip_table_id=skip_table_id,
                    is_stock_request=is_stock_request,
                )


def resolve_all_companies_from_request(request):
    """
    Collect all Company objects referenced by URL kwargs, query string, or body.
    """
    companies = []
    path = request.path
    skip_table_id = "/tables/create/" in path
    is_stock_request = "/stock-requests/" in path and "/approve/" in path

    # 1. URL kwargs
    resolver_match = getattr(request, "resolver_match", None)
    view_kwargs = resolver_match.kwargs if resolver_match else {}
    for key in URL_RECORD_KEYS:
        if key in view_kwargs:
            company, _ = resolve_company_from_key(key, view_kwargs[key], path)
            if company is not None:
                companies.append(company)

    # 2. Query string
    query_params = getattr(request, "GET", None)
    if query_params:
        for key in ("outlet_id", "company_id"):
            vals = query_params.getlist(key) if hasattr(query_params, "getlist") else [query_params.get(key)]
            for val in vals:
                if val not in (None, ""):
                    company, _ = resolve_company_from_key(key, val, path)
                    if company is not None:
                        companies.append(company)

    # 3. Request body (JSON or form data)
    try:
        data = request.data
    except Exception:
        data = None

    if isinstance(data, list):
        for entry in data:
            if isinstance(entry, dict):
                _collect_from_mapping(
                    entry,
                    path,
                    companies,
                    skip_table_id=skip_table_id,
                    is_stock_request=is_stock_request,
                )
    elif data is not None:
        _collect_from_mapping(
            data,
            path,
            companies,
            skip_table_id=skip_table_id,
            is_stock_request=is_stock_request,
        )

    return companies
