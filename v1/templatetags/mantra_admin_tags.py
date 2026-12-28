from datetime import timedelta
from decimal import Decimal

from django import template
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone

from v1.admin_badges import get_status_badge_meta
from v1.models import Company, Employee, Order, Outlet, PlanAssignment
from v1.order_status import STATUS_CANCELLED, STATUS_DRAFT, STATUS_REJECTED, STATUS_SETTLED

register = template.Library()

GROUP_SPECS = [
    ("Business", ("Company", "Outlet", "OutletAccess", "Plan", "PlanAssignment")),
    ("People", ("Employee", "CustomUser", "User", "EmployeeCredentials", "Customer")),
    ("Menu", ("Category", "Product", "ProductVariant", "Menu", "SpecialMenu", "Coupon")),
    ("Orders", ("Order", "OrderItem", "Table", "KOT", "RefundNote", "StockRequest")),
    ("Payments", ("OrderPayment", "Expense", "PineLabsTransaction", "PineLabsCredential", "RazorpayCredential")),
    (
        "QR and devices",
        ("QRCustomization", "AdvertisementBanner", "OutletTableConfiguration", "TableQR", "KOTDevice", "PrinterConfig"),
    ),
    ("Support", ("Ticket", "TicketMedia")),
]


def _format_inr(amount):
    val = Decimal(amount or "0.00").quantize(Decimal("0.01"))
    sign = "-" if val < 0 else ""
    val = abs(val)
    whole, frac = f"{val:.2f}".split(".")
    if len(whole) <= 3:
        grouped = whole
    else:
        last3 = whole[-3:]
        rest = whole[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        grouped = ",".join(reversed(parts)) + "," + last3
    return f"{sign}₹{grouped}.{frac}"


@register.simple_tag
def group_admin_models(app_list):
    """
    Group Django's permission-filtered app_list into business-meaningful groups.
    Models not listed in GROUP_SPECS go into 'System'. Empty groups are hidden.
    """
    if not app_list:
        return []

    model_lookup = {}
    all_models = []
    for app in app_list:
        for model in app.get("models", []):
            obj_name = model.get("object_name") or model.get("name")
            entry = {
                **model,
                "app_label": app.get("app_label"),
                "object_name": obj_name,
            }
            all_models.append(entry)
            model_lookup.setdefault(obj_name, []).append(entry)

    placed = set()
    groups = []

    for group_name, object_names in GROUP_SPECS:
        items = []
        for obj_name in object_names:
            for entry in model_lookup.get(obj_name, []):
                uid = (entry.get("app_label"), entry.get("object_name"), entry.get("admin_url"))
                if uid not in placed:
                    placed.add(uid)
                    items.append(entry)
        if items:
            groups.append({"name": group_name, "models": items})

    system_items = []
    for entry in all_models:
        uid = (entry.get("app_label"), entry.get("object_name"), entry.get("admin_url"))
        if uid not in placed:
            placed.add(uid)
            system_items.append(entry)

    if system_items:
        groups.append({"name": "System", "models": system_items})

    return groups


@register.simple_tag(takes_context=True)
def get_admin_dashboard_data(context):
    request = context.get("request")
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}

    today = timezone.localdate()

    can_company = user.has_perm("v1.view_company")
    can_outlet = user.has_perm("v1.view_outlet")
    can_plan = user.has_perm("v1.view_planassignment")
    can_order = user.has_perm("v1.view_order")

    companies_count = Company.objects.count() if can_company else None
    active_outlets_count = Outlet.objects.filter(is_active=True).count() if can_outlet else None

    active_plans_count = None
    expiring_7d_count = None
    expiring_plans = []
    if can_plan:
        active_qs = PlanAssignment.objects.filter(status="active", valid_till__gte=today)
        active_plans_count = active_qs.count()
        expiring_7d_count = active_qs.filter(valid_till__lte=today + timedelta(days=7)).count()

        raw_expiring = list(
            active_qs.select_related("user__company", "plan").order_by("valid_till", "id")[:5]
        )
        missing_user_ids = [
            pa.user_id for pa in raw_expiring if pa.user_id and not getattr(pa.user, "company_id", None)
        ]
        emp_company_map = {}
        if missing_user_ids:
            for emp in Employee.objects.filter(user_id__in=missing_user_ids).select_related("company"):
                emp_company_map[emp.user_id] = emp.company.name

        for pa in raw_expiring:
            comp_name = (
                pa.user.company.name
                if pa.user and pa.user.company
                else emp_company_map.get(pa.user_id, pa.user.username if pa.user else "-")
            )
            expiring_plans.append({
                "company_name": comp_name,
                "plan_name": pa.plan.plan_name if pa.plan else "-",
                "valid_till": pa.valid_till,
                "admin_url": reverse("admin:v1_planassignment_change", args=[pa.id]),
            })

    orders_today_count = None
    sales_today_display = None
    recent_orders = []
    if can_order:
        today_orders_qs = Order.objects.filter(order_date__date=today).exclude(
            status__in=(STATUS_DRAFT, STATUS_CANCELLED, STATUS_REJECTED)
        )
        orders_today_count = today_orders_qs.count()
        sales_sum = (
            Order.objects.filter(order_date__date=today, status=STATUS_SETTLED)
            .aggregate(total=Sum("total_price"))["total"]
            or Decimal("0.00")
        )
        sales_today_display = _format_inr(sales_sum)

        for ord_obj in Order.objects.select_related("outlet").order_by("-order_date", "-id")[:8]:
            css_class, label = get_status_badge_meta(ord_obj.status)
            recent_orders.append({
                "order_number": ord_obj.order_number,
                "outlet_name": ord_obj.outlet.outlet_name if ord_obj.outlet else "-",
                "status_css": css_class,
                "status_label": label,
                "total_display": _format_inr(ord_obj.total_price),
                "order_date": timezone.localtime(ord_obj.order_date) if ord_obj.order_date else None,
                "admin_url": reverse("admin:v1_order_change", args=[ord_obj.id]),
            })

    return {
        "has_any_kpi": any([can_company, can_outlet, can_plan, can_order]),
        "can_company": can_company,
        "can_outlet": can_outlet,
        "can_plan": can_plan,
        "can_order": can_order,
        "companies_count": companies_count,
        "active_outlets_count": active_outlets_count,
        "active_plans_count": active_plans_count,
        "expiring_7d_count": expiring_7d_count,
        "orders_today_count": orders_today_count,
        "sales_today_display": sales_today_display,
        "recent_orders": recent_orders,
        "expiring_plans": expiring_plans,
    }
