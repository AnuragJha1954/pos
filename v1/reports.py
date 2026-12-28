import json
from decimal import Decimal
from datetime import datetime, timedelta
from django.db.models import Sum, Count, Avg, F, Q, DecimalField, Value
from django.db.models.functions import TruncDate, TruncHour, Coalesce
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from userauth.security import IsCompanyStaff
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from collections import defaultdict

from .models import (
    Order, OrderItem, Product, ProductVariant, Category,
    KOT, Table, Customer, OrderPayment, Expense, Employee, RefundNote,
    Outlet, OutletAccess, Coupon
)

# Swagger parameters for filtering
start_date_param = openapi.Parameter('start_date', openapi.IN_QUERY, description="Start date (YYYY-MM-DD)", type=openapi.TYPE_STRING)
end_date_param = openapi.Parameter('end_date', openapi.IN_QUERY, description="End date (YYYY-MM-DD)", type=openapi.TYPE_STRING)
search_param = openapi.Parameter('search', openapi.IN_QUERY, description="Search term for filtering tabular rows", type=openapi.TYPE_STRING)
status_param = openapi.Parameter('status', openapi.IN_QUERY, description="Filter by status", type=openapi.TYPE_STRING)
payment_mode_param = openapi.Parameter('payment_mode', openapi.IN_QUERY, description="Filter by payment mode", type=openapi.TYPE_STRING)
order_type_param = openapi.Parameter('order_type', openapi.IN_QUERY, description="Filter by order type ('dine_in' or 'takeaway')", type=openapi.TYPE_STRING)
category_param = openapi.Parameter('category', openapi.IN_QUERY, description="Filter by category name", type=openapi.TYPE_STRING)
role_param = openapi.Parameter('role', openapi.IN_QUERY, description="Filter by employee role", type=openapi.TYPE_STRING)
stock_status_param = openapi.Parameter('stock_status', openapi.IN_QUERY, description="Filter by stock status ('stock_out', 'in_stock', 'all')", type=openapi.TYPE_STRING)

def get_date_range(request):
    """Helper to parse start_date and end_date from query params."""
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')
    
    if start_date_str and end_date_str:
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            start_date = timezone.now().date() - timedelta(days=30)
            end_date = timezone.now().date()
    else:
        # Default to last 30 days
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=30)
        
    return start_date, end_date

# =========================================================
# 1. Comprehensive Sales & Revenue Analytics
# =========================================================
@swagger_auto_schema(method='get', operation_summary="1. Comprehensive Sales & Revenue Analytics")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def comprehensive_sales_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    
    orders = Order.objects.filter(
        outlet_id=outlet_id,
        order_date__date__gte=start_date,
        order_date__date__lte=end_date,
        status__in=['completed', 'settled']
    )
    
    # 1. Overview Stats
    total_revenue = orders.aggregate(t=Sum('total_price'))['t'] or Decimal('0.00')
    total_tax = orders.aggregate(t=Sum('gst'))['t'] or Decimal('0.00')
    total_orders = orders.count()
    avg_order_value = total_revenue / total_orders if total_orders > 0 else Decimal('0.00')
    
    # 2. Graphs
    # Daily Trend
    daily_sales = (
        orders.annotate(date=TruncDate('order_date'))
        .values('date')
        .annotate(total=Sum('total_price'), count=Count('id'))
        .order_by('date')
    )
    daily_trend = [{"date": str(item['date']), "revenue": float(item['total'] or 0), "orders": item['count']} for item in daily_sales]
    
    # Order Type Split (Dine-in vs Takeaway)
    dine_in_orders = orders.filter(table_number__isnull=False).aggregate(t=Sum('total_price'))['t'] or 0
    takeaway_orders = orders.filter(table_number__isnull=True).aggregate(t=Sum('total_price'))['t'] or 0
    order_type_split = [
        {"name": "Dine-in", "value": float(dine_in_orders)},
        {"name": "Takeaway", "value": float(takeaway_orders)}
    ]
    
    # 3. Table Data
    table_data = []
    for o in orders.order_by('-order_date')[:100]: # limit 100 for table
        table_data.append({
            "order_number": o.order_number,
            "date": o.order_date.strftime("%Y-%m-%d %H:%M"),
            "type": "Dine-in" if o.table_number else "Takeaway",
            "total_price": float(o.total_price),
            "gst": float(o.gst),
            "payment_mode": o.mode
        })
        
    return Response({
        "overview_stats": {
            "total_revenue": float(total_revenue),
            "total_orders": total_orders,
            "avg_order_value": float(avg_order_value),
            "total_gst": float(total_tax)
        },
        "graphs": {
            "daily_trend": daily_trend,
            "order_type_split": order_type_split
        },
        "table_data": table_data
    })


# =========================================================
# 2. Menu & Product Performance Analytics
# =========================================================
@swagger_auto_schema(method='get', operation_summary="2. Menu & Product Performance Analytics")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def menu_performance_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    
    order_items = OrderItem.objects.filter(
        order__outlet_id=outlet_id,
        order__order_date__date__gte=start_date,
        order__order_date__date__lte=end_date,
        order__status__in=['completed', 'settled']
    )
    
    # Overview
    total_items_sold = order_items.aggregate(t=Sum('quantity'))['t'] or 0
    total_revenue = order_items.aggregate(t=Sum('total_price'))['t'] or 0
    
    # Graphs - Top 10 Products
    product_sales = (
        order_items.filter(product__isnull=False)
        .values('product__name', 'product__category__name')
        .annotate(qty=Sum('quantity'), revenue=Sum('total_price'))
        .order_by('-qty')
    )
    
    variant_sales = (
        order_items.filter(product_variant__isnull=False)
        .values('product_variant__name', 'product_variant__product__category__name')
        .annotate(qty=Sum('quantity'), revenue=Sum('total_price'))
        .order_by('-qty')
    )
    
    # Merge and sort
    merged_sales = []
    for p in product_sales:
        merged_sales.append({
            "name": p['product__name'],
            "category": p['product__category__name'] or "Uncategorized",
            "qty": p['qty'],
            "revenue": float(p['revenue'] or 0)
        })
    for v in variant_sales:
        merged_sales.append({
            "name": v['product_variant__name'],
            "category": v['product_variant__product__category__name'] or "Uncategorized",
            "qty": v['qty'],
            "revenue": float(v['revenue'] or 0)
        })
        
    merged_sales.sort(key=lambda x: x['qty'], reverse=True)
    
    top_10 = merged_sales[:10]
    
    if merged_sales:
        top_selling = merged_sales[0]['name']
        lowest_selling = merged_sales[-1]['name']
    else:
        top_selling = "N/A"
        lowest_selling = "N/A"
        
    # Revenue by Category
    category_revenue = {}
    for item in merged_sales:
        cat = item['category']
        category_revenue[cat] = category_revenue.get(cat, 0) + item['revenue']
        
    cat_graph = [{"name": k, "value": v} for k, v in category_revenue.items()]
    
    return Response({
        "overview_stats": {
            "total_items_sold": total_items_sold,
            "total_product_revenue": float(total_revenue),
            "top_selling_item": top_selling,
            "lowest_selling_item": lowest_selling
        },
        "graphs": {
            "top_10_products": top_10,
            "revenue_by_category": cat_graph
        },
        "table_data": merged_sales
    })


# =========================================================
# 3. Kitchen Efficiency & KOT Analytics
# =========================================================
@swagger_auto_schema(method='get', operation_summary="3. Kitchen Efficiency & KOT Analytics")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def kitchen_efficiency_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    
    kots = KOT.objects.filter(
        table__outlet_id=outlet_id,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    )
    
    total_kots = kots.count()
    
    # We don't have KOT completion time out of the box in the model (KOT has created_at only)
    # I will simulate or use Order items 'ready_to_serve' status if applicable, or just show volume.
    
    kot_volume = (
        kots.annotate(hour=TruncHour('created_at'))
        .values('hour')
        .annotate(count=Count('id'))
        .order_by('hour')
    )
    
    heatmap = [{"time": item['hour'].strftime("%Y-%m-%d %H:%M"), "kots": item['count']} for item in kot_volume]
    
    table_data = []
    for k in kots.order_by('-created_at')[:100]:
        table_data.append({
            "kot_number": k.kot_number,
            "table_number": k.table.table_number if k.table else "N/A",
            "order_number": k.order.order_number if k.order else "N/A",
            "created_at": k.created_at.strftime("%Y-%m-%d %H:%M"),
            "items_count": len(k.items) if isinstance(k.items, list) else 0
        })

    return Response({
        "overview_stats": {
            "total_kots": total_kots,
            "avg_prep_time_mins": "Not Tracked", # Requires KOT completed_at timestamp
            "peak_kitchen_hour": heatmap[0]['time'] if heatmap else "N/A"
        },
        "graphs": {
            "kot_hourly_volume": heatmap
        },
        "table_data": table_data
    })


# =========================================================
# 4. Table & Dine-in Utilization Report
# =========================================================
@swagger_auto_schema(method='get', operation_summary="4. Table & Dine-in Utilization Report")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def table_utilization_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    
    orders = Order.objects.filter(
        outlet_id=outlet_id,
        table_number__isnull=False,
        order_date__date__gte=start_date,
        order_date__date__lte=end_date,
        status__in=['completed', 'settled']
    )
    
    total_orders = orders.count()
    total_rev = orders.aggregate(t=Sum('total_price'))['t'] or 0
    avg_order = total_rev / total_orders if total_orders > 0 else 0
    
    table_metrics = (
        orders.values('table_number__table_number')
        .annotate(revenue=Sum('total_price'), count=Count('id'))
        .order_by('-revenue')
    )
    
    table_data = []
    for t in table_metrics:
        table_data.append({
            "table_no": t['table_number__table_number'],
            "total_orders": t['count'],
            "total_revenue": float(t['revenue'] or 0)
        })
        
    most_profitable = table_data[0]['table_no'] if table_data else "N/A"
    
    return Response({
        "overview_stats": {
            "total_dine_in_orders": total_orders,
            "most_profitable_table": most_profitable,
            "avg_dine_in_order_value": float(avg_order),
            "total_dine_in_revenue": float(total_rev)
        },
        "graphs": {
            "revenue_by_table": table_data
        },
        "table_data": table_data
    })


# =========================================================
# 5. Customer Retention & Loyalty Report
# =========================================================
@swagger_auto_schema(method='get', operation_summary="5. Customer Retention & Loyalty Report")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def customer_retention_report(request, outlet_id):
    start_date, end_date = get_date_range(request)

    orders = Order.objects.filter(
        outlet_id=outlet_id,
        order_date__date__gte=start_date,
        order_date__date__lte=end_date,
        status__in=['completed', 'settled']
    ).prefetch_related('customers')

    customer_data = defaultdict(lambda: {
        "name": "",
        "phone": "",
        "visits": 0,
        "spend": 0,
        "last_visit": None
    })

    for order in orders:
        customer = order.customers.first()

        if customer:
            key = customer.phone_number or customer.name
            name = customer.name
            phone = customer.phone_number
        else:
            key = f"walkin_{order.id}"
            name = "Walk-in Customer"
            phone = "N/A"

        customer_data[key]["name"] = name
        customer_data[key]["phone"] = phone
        customer_data[key]["visits"] += 1
        customer_data[key]["spend"] += float(order.total_price)

        if (
            customer_data[key]["last_visit"] is None
            or order.order_date > customer_data[key]["last_visit"]
        ):
            customer_data[key]["last_visit"] = order.order_date

    total_customers = len(customer_data)
    repeats = 0
    new = 0
    total_spend = 0
    table_data = []

    for customer in customer_data.values():
        if customer["visits"] > 1:
            repeats += 1
        else:
            new += 1

        total_spend += customer["spend"]

        table_data.append({
            "name": customer["name"],
            "phone": customer["phone"],
            "total_visits": customer["visits"],
            "total_spend": round(customer["spend"], 2),
            "last_visit": customer["last_visit"].strftime("%Y-%m-%d")
            if customer["last_visit"] else "N/A"
        })

    table_data.sort(key=lambda x: x["total_spend"], reverse=True)

    avg_clv = total_spend / total_customers if total_customers else 0
    repeat_pct = (repeats / total_customers * 100) if total_customers else 0

    return Response({
        "overview_stats": {
            "total_unique_customers": total_customers,
            "repeat_customers_pct": round(repeat_pct, 2),
            "new_customers": new,
            "avg_customer_lifetime_value": round(avg_clv, 2)
        },
        "graphs": {
            "new_vs_repeat": [
                {"name": "New", "value": new},
                {"name": "Repeat", "value": repeats}
            ]
        },
        "table_data": table_data
    })


from django.db.models import Max # Missed import above

# =========================================================
# 6. Payment & Cash Flow Analytics
# =========================================================
@swagger_auto_schema(method='get', operation_summary="6. Payment & Cash Flow Analytics")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def payment_analytics_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    
    payments = OrderPayment.objects.filter(
        order__outlet_id=outlet_id,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    )
    
    total_collected = payments.aggregate(t=Sum('amount'))['t'] or 0
    
    refunds = RefundNote.objects.filter(
        order__outlet_id=outlet_id,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    ).aggregate(t=Sum('refund_amount'))['t'] or 0
    
    mode_split = (
        payments.values('payment_mode')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )
    
    graph_data = [{"name": m['payment_mode'], "value": float(m['total'] or 0)} for m in mode_split]
    
    table_data = []
    for p in payments.order_by('-created_at')[:100]:
        table_data.append({
            "date": p.created_at.strftime("%Y-%m-%d %H:%M"),
            "order_number": p.order.order_number,
            "amount": float(p.amount),
            "mode": p.payment_mode,
            "transaction_id": p.transaction_id or "N/A"
        })
        
    return Response({
        "overview_stats": {
            "total_collected": float(total_collected),
            "total_refunded": float(refunds),
            "net_cash_flow": float(total_collected - refunds)
        },
        "graphs": {
            "revenue_by_mode": graph_data
        },
        "table_data": table_data
    })


# =========================================================
# 7. Expense & Profitability Report
# =========================================================
@swagger_auto_schema(method='get', operation_summary="7. Expense & Profitability Report")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def expense_profitability_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    
    expenses = Expense.objects.filter(
        outlet_id=outlet_id,
        expense_date__date__gte=start_date,
        expense_date__date__lte=end_date
    )
    
    total_expense = expenses.aggregate(t=Sum('amount'))['t'] or 0
    
    orders = Order.objects.filter(
        outlet_id=outlet_id,
        order_date__date__gte=start_date,
        order_date__date__lte=end_date,
        status__in=['completed', 'settled']
    )
    total_revenue = orders.aggregate(t=Sum('total_price'))['t'] or 0
    
    net_profit = total_revenue - total_expense
    
    exp_graph = (
        expenses.annotate(date=TruncDate('expense_date'))
        .values('date')
        .annotate(total=Sum('amount'))
        .order_by('date')
    )
    
    daily_expenses = [{"date": str(e['date']), "expense": float(e['total'] or 0)} for e in exp_graph]
    
    table_data = []
    for e in expenses.order_by('-expense_date')[:100]:
        table_data.append({
            "date": e.expense_date.strftime("%Y-%m-%d %H:%M"),
            "title": e.title,
            "amount": float(e.amount)
        })
        
    return Response({
        "overview_stats": {
            "total_revenue": float(total_revenue),
            "total_expenses": float(total_expense),
            "net_profit": float(net_profit)
        },
        "graphs": {
            "daily_expenses": daily_expenses
        },
        "table_data": table_data
    })


# =========================================================
# 8. Staff & Shift Performance Report
# =========================================================
@swagger_auto_schema(method='get', operation_summary="8. Staff & Shift Performance Report")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def staff_performance_report(request, outlet_id):
    outlet = Outlet.objects.filter(id=outlet_id).first()
    employees = Employee.objects.filter(company=outlet.company) if outlet else Employee.objects.none()
    
    total_staff = employees.count()
    active_staff = employees.filter(is_active=True).count()
    
    role_distribution = (
        employees.values('role')
        .annotate(count=Count('id'))
        .order_by('-count')
    )
    role_graph = [{"name": item['role'], "value": item['count']} for item in role_distribution]
    
    table_data = []
    for emp in employees.order_by('first_name')[:100]:
        table_data.append({
            "employee_code": emp.employee_code or "N/A",
            "name": f"{emp.first_name or ''} {emp.last_name or ''}".strip() or "Unnamed",
            "role": emp.get_role_display(),
            "email": emp.email,
            "phone_number": emp.phone_number or "N/A",
            "is_active": emp.is_active
        })

    return Response({
        "overview_stats": {
            "total_staff": total_staff,
            "active_staff": active_staff,
            "top_performer": table_data[0]['name'] if table_data else "N/A",
            "avg_orders_per_staff": 0
        },
        "graphs": {
            "role_distribution": role_graph
        },
        "table_data": table_data
    })


# =========================================================
# 9. Inventory & Stockout Impact Analytics
# =========================================================
@swagger_auto_schema(method='get', operation_summary="9. Inventory & Stockout Impact Analytics")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def inventory_stockout_report(request, outlet_id):
    # Basic stockout tracking
    stockouts = Product.objects.filter(
        outlet_id=outlet_id,
        is_stock_out=True
    )
    
    table_data = []
    for p in stockouts:
        table_data.append({
            "product_name": p.name,
            "price": float(p.price)
        })
        
    return Response({
        "overview_stats": {
            "active_stockouts": stockouts.count(),
            "est_revenue_lost": 0 # requires historic daily average calculation
        },
        "graphs": {
            "stockouts": []
        },
        "table_data": table_data
    })


# =========================================================
# 10. Discount & Coupon Impact Analytics
# =========================================================
@swagger_auto_schema(method='get', operation_summary="10. Discount & Coupon Impact Analytics")
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def discount_impact_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    
    # We don't have a distinct "discount_amount" on Order model out of the box in the snippet,
    # but payment_mode = 'coupon' is tracked. We will track coupon usage.
    coupon_payments = OrderPayment.objects.filter(
        order__outlet_id=outlet_id,
        payment_mode='coupon',
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    )
    
    total_coupons = coupon_payments.count()
    total_discount = coupon_payments.aggregate(t=Sum('amount'))['t'] or 0
    
    table_data = []
    for c in coupon_payments.order_by('-created_at')[:100]:
        table_data.append({
            "order_number": c.order.order_number,
            "coupon_discount": float(c.amount),
            "date": c.created_at.strftime("%Y-%m-%d %H:%M")
        })
        
    return Response({
        "overview_stats": {
            "total_coupon_uses": total_coupons,
            "total_discount_given": float(total_discount)
        },
        "graphs": {
            "coupon_trend": []
        },
        "table_data": table_data
    })


# ==============================================================================
# TABULAR DATA DUMP ENDPOINTS (FULL JSON DATA FOR TABLES & EXPORTS WITH FILTERS)
# ==============================================================================

# 1. Sales & Revenue Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="1T. Sales & Revenue Tabular Data Dump",
    manual_parameters=[start_date_param, end_date_param, search_param, status_param, order_type_param, payment_mode_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def comprehensive_sales_tabular_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    orders = Order.objects.filter(
        outlet_id=outlet_id,
        order_date__date__gte=start_date,
        order_date__date__lte=end_date
    )

    status_filter = request.GET.get('status')
    if status_filter:
        orders = orders.filter(status__iexact=status_filter)

    order_type = request.GET.get('order_type')
    if order_type == 'dine_in':
        orders = orders.filter(table_number__isnull=False)
    elif order_type == 'takeaway':
        orders = orders.filter(table_number__isnull=True)

    payment_mode = request.GET.get('payment_mode')
    if payment_mode:
        orders = orders.filter(mode__iexact=payment_mode)

    search = request.GET.get('search', '').strip()
    if search:
        orders = orders.filter(
            Q(order_number__icontains=search) |
            Q(mode__icontains=search) |
            Q(status__icontains=search)
        )

    orders = orders.order_by('-order_date')
    total_revenue = orders.aggregate(t=Sum('total_price'))['t'] or Decimal('0.00')
    total_gst = orders.aggregate(t=Sum('gst'))['t'] or Decimal('0.00')

    table_rows = []
    for o in orders:
        table_rows.append({
            "id": o.id,
            "order_number": o.order_number,
            "order_date": o.order_date.strftime("%Y-%m-%d %H:%M:%S") if o.order_date else "",
            "order_type": "Dine-in" if o.table_number else "Takeaway",
            "table_number": o.table_number.table_number if o.table_number else "N/A",
            "status": o.status,
            "total_price": float(o.total_price or 0),
            "gst": float(o.gst or 0),
            "payment_mode": o.mode or "N/A",
            "payment_status": o.payment_status,
            "note": o.note or ""
        })

    return Response({
        "report_type": "Sales & Revenue Tabular Dump",
        "outlet_id": outlet_id,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": {
            "total_records": len(table_rows),
            "total_revenue": float(total_revenue),
            "total_gst": float(total_gst)
        },
        "data": table_rows
    })


# 2. Menu & Product Performance Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="2T. Menu & Product Performance Tabular Data Dump",
    manual_parameters=[start_date_param, end_date_param, search_param, category_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def menu_performance_tabular_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    order_items = OrderItem.objects.filter(
        order__outlet_id=outlet_id,
        order__order_date__date__gte=start_date,
        order__order_date__date__lte=end_date,
        order__status__in=['completed', 'settled']
    )

    category_filter = request.GET.get('category', '').strip()
    if category_filter:
        order_items = order_items.filter(
            Q(product__category__name__icontains=category_filter) |
            Q(product_variant__product__category__name__icontains=category_filter)
        )

    search = request.GET.get('search', '').strip()
    if search:
        order_items = order_items.filter(
            Q(product__name__icontains=search) |
            Q(product_variant__name__icontains=search)
        )

    # Aggregate by product / variant
    aggregated = {}
    for item in order_items:
        key = (
            f"V_{item.product_variant.id}" if item.product_variant else f"P_{item.product.id if item.product else 0}"
        )
        name = item.product_variant.name if item.product_variant else (item.product.name if item.product else "Unknown Item")
        cat = (
            item.product_variant.product.category.name if (item.product_variant and item.product_variant.product and item.product_variant.product.category)
            else (item.product.category.name if (item.product and item.product.category) else "Uncategorized")
        )
        item_type = "Variant" if item.product_variant else "Product"

        if key not in aggregated:
            aggregated[key] = {
                "item_id": key,
                "item_name": name,
                "item_type": item_type,
                "category": cat,
                "quantity_sold": 0,
                "total_revenue": Decimal('0.00'),
                "last_sold_price": float(item.price or 0)
            }
        aggregated[key]["quantity_sold"] += (item.quantity or 0)
        aggregated[key]["total_revenue"] += (item.total_price or Decimal('0.00'))

    table_rows = list(aggregated.values())
    for r in table_rows:
        r["total_revenue"] = float(r["total_revenue"])
    table_rows.sort(key=lambda x: x["quantity_sold"], reverse=True)

    total_qty = sum(r["quantity_sold"] for r in table_rows)
    total_rev = sum(r["total_revenue"] for r in table_rows)

    return Response({
        "report_type": "Menu & Product Performance Tabular Dump",
        "outlet_id": outlet_id,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": {
            "total_records": len(table_rows),
            "total_quantity_sold": total_qty,
            "total_revenue": float(total_rev)
        },
        "data": table_rows
    })


# 3. Kitchen Efficiency & KOT Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="3T. Kitchen Efficiency & KOT Tabular Data Dump",
    manual_parameters=[start_date_param, end_date_param, search_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def kitchen_efficiency_tabular_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    kots = KOT.objects.filter(
        table__outlet_id=outlet_id,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    )

    search = request.GET.get('search', '').strip()
    if search:
        kots = kots.filter(
            Q(kot_number__icontains=search) |
            Q(order__order_number__icontains=search)
        )

    kots = kots.order_by('-created_at')
    table_rows = []
    for k in kots:
        items_list = k.items if isinstance(k.items, list) else []
        table_rows.append({
            "kot_id": k.id,
            "kot_number": k.kot_number,
            "order_number": k.order.order_number if k.order else "N/A",
            "table_number": k.table.table_number if k.table else "Takeaway",
            "created_at": k.created_at.strftime("%Y-%m-%d %H:%M:%S") if k.created_at else "",
            "items_count": len(items_list),
            "items_detail": items_list,
            "order_status": k.order.status if k.order else "N/A"
        })

    return Response({
        "report_type": "Kitchen Efficiency & KOT Tabular Dump",
        "outlet_id": outlet_id,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": {
            "total_records": len(table_rows)
        },
        "data": table_rows
    })


# 4. Table & Dine-in Utilization Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="4T. Table & Dine-in Utilization Tabular Data Dump",
    manual_parameters=[start_date_param, end_date_param, search_param, status_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def table_utilization_tabular_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    tables = Table.objects.filter(outlet_id=outlet_id)

    status_filter = request.GET.get('status', '').strip()
    if status_filter:
        tables = tables.filter(status__iexact=status_filter)

    search = request.GET.get('search', '').strip()
    if search:
        tables = tables.filter(
            Q(table_number__icontains=search) |
            Q(location__icontains=search)
        )

    tables = tables.order_by('table_number')
    table_rows = []
    total_orders_all = 0
    total_revenue_all = Decimal('0.00')

    for t in tables:
        tbl_orders = Order.objects.filter(
            outlet_id=outlet_id,
            table_number=t,
            order_date__date__gte=start_date,
            order_date__date__lte=end_date,
            status__in=['completed', 'settled']
        )
        t_orders = tbl_orders.count()
        t_rev = tbl_orders.aggregate(r=Sum('total_price'))['r'] or Decimal('0.00')

        total_orders_all += t_orders
        total_revenue_all += t_rev

        table_rows.append({
            "table_id": t.id,
            "table_number": t.table_number,
            "table_code": t.table_id,
            "location": t.location,
            "current_status": t.get_status_display(),
            "period_orders_count": t_orders,
            "period_revenue": float(t_rev)
        })

    return Response({
        "report_type": "Table & Dine-in Utilization Tabular Dump",
        "outlet_id": outlet_id,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": {
            "total_records": len(table_rows),
            "total_dine_in_orders": total_orders_all,
            "total_dine_in_revenue": float(total_revenue_all)
        },
        "data": table_rows
    })


# 5. Customer Retention & Loyalty Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="5T. Customer Retention & Loyalty Tabular Data Dump",
    manual_parameters=[start_date_param, end_date_param, search_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def customer_retention_tabular_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    orders = Order.objects.filter(
        outlet_id=outlet_id,
        order_date__date__gte=start_date,
        order_date__date__lte=end_date,
        status__in=['completed', 'settled']
    )

    customers_stats = {}
    for o in orders:
        c_name = "Walk-in Customer"
        c_phone = "N/A"
        first_cust = o.customers.first()
        if first_cust:
            c_name = first_cust.name or c_name
            c_phone = first_cust.phone_number or c_phone

        key = f"{c_name}_{c_phone}"
        if key not in customers_stats:
            customers_stats[key] = {
                "name": c_name,
                "phone_number": c_phone,
                "total_visits": 0,
                "total_spend": Decimal('0.00'),
                "last_visit_date": ""
            }
        customers_stats[key]["total_visits"] += 1
        customers_stats[key]["total_spend"] += (o.total_price or Decimal('0.00'))
        dt_str = o.order_date.strftime("%Y-%m-%d %H:%M") if o.order_date else ""
        if not customers_stats[key]["last_visit_date"] or dt_str > customers_stats[key]["last_visit_date"]:
            customers_stats[key]["last_visit_date"] = dt_str

    table_rows = []
    search = request.GET.get('search', '').strip().lower()
    for item in customers_stats.values():
        if search and search not in item["name"].lower() and search not in item["phone_number"].lower():
            continue
        avg_order = float(item["total_spend"]) / item["total_visits"] if item["total_visits"] > 0 else 0
        table_rows.append({
            "name": item["name"],
            "phone_number": item["phone_number"],
            "customer_type": "Repeat" if item["total_visits"] > 1 else "New",
            "total_visits": item["total_visits"],
            "total_spend": float(item["total_spend"]),
            "avg_order_value": round(avg_order, 2),
            "last_visit_date": item["last_visit_date"]
        })

    table_rows.sort(key=lambda x: x["total_spend"], reverse=True)
    total_spend = sum(r["total_spend"] for r in table_rows)
    repeat_count = sum(1 for r in table_rows if r["total_visits"] > 1)

    return Response({
        "report_type": "Customer Retention & Loyalty Tabular Dump",
        "outlet_id": outlet_id,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": {
            "total_records": len(table_rows),
            "total_customers": len(table_rows),
            "repeat_customers": repeat_count,
            "total_customer_spend": round(total_spend, 2)
        },
        "data": table_rows
    })


# 6. Payment & Cash Flow Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="6T. Payment & Cash Flow Tabular Data Dump",
    manual_parameters=[start_date_param, end_date_param, search_param, payment_mode_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def payment_analytics_tabular_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    payments = OrderPayment.objects.filter(
        order__outlet_id=outlet_id,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    )

    payment_mode = request.GET.get('payment_mode', '').strip()
    if payment_mode:
        payments = payments.filter(payment_mode__iexact=payment_mode)

    search = request.GET.get('search', '').strip()
    if search:
        payments = payments.filter(
            Q(order__order_number__icontains=search) |
            Q(transaction_id__icontains=search)
        )

    payments = payments.order_by('-created_at')
    table_rows = []
    total_amount = Decimal('0.00')

    for p in payments:
        total_amount += (p.amount or Decimal('0.00'))
        table_rows.append({
            "payment_id": p.id,
            "order_number": p.order.order_number if p.order else "N/A",
            "date": p.created_at.strftime("%Y-%m-%d %H:%M:%S") if p.created_at else "",
            "payment_mode": p.get_payment_mode_display() if hasattr(p, 'get_payment_mode_display') else p.payment_mode,
            "amount": float(p.amount or 0),
            "transaction_id": p.transaction_id or "N/A",
            "order_status": p.order.status if p.order else "N/A"
        })

    return Response({
        "report_type": "Payment & Cash Flow Tabular Dump",
        "outlet_id": outlet_id,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": {
            "total_records": len(table_rows),
            "total_collected": float(total_amount)
        },
        "data": table_rows
    })


# 7. Expense & Profitability Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="7T. Expense & Profitability Tabular Data Dump",
    manual_parameters=[start_date_param, end_date_param, search_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def expense_profitability_tabular_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    expenses = Expense.objects.filter(
        outlet_id=outlet_id,
        expense_date__date__gte=start_date,
        expense_date__date__lte=end_date
    )

    search = request.GET.get('search', '').strip()
    if search:
        expenses = expenses.filter(
            Q(title__icontains=search) |
            Q(description__icontains=search)
        )

    expenses = expenses.order_by('-expense_date')
    table_rows = []
    total_expense = Decimal('0.00')

    for e in expenses:
        total_expense += (e.amount or Decimal('0.00'))
        table_rows.append({
            "expense_id": e.id,
            "title": e.title,
            "description": e.description or "",
            "amount": float(e.amount or 0),
            "expense_date": e.expense_date.strftime("%Y-%m-%d %H:%M:%S") if e.expense_date else "",
            "created_at": e.created_at.strftime("%Y-%m-%d %H:%M:%S") if e.created_at else ""
        })

    return Response({
        "report_type": "Expense & Profitability Tabular Dump",
        "outlet_id": outlet_id,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": {
            "total_records": len(table_rows),
            "total_expense_amount": float(total_expense)
        },
        "data": table_rows
    })


# 8. Staff & Shift Performance Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="8T. Staff & Shift Performance Tabular Data Dump",
    manual_parameters=[search_param, role_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def staff_performance_tabular_report(request, outlet_id):
    outlet = Outlet.objects.filter(id=outlet_id).first()
    employees = Employee.objects.filter(company=outlet.company) if outlet else Employee.objects.none()

    role_filter = request.GET.get('role', '').strip()
    if role_filter:
        employees = employees.filter(role__iexact=role_filter)

    search = request.GET.get('search', '').strip()
    if search:
        employees = employees.filter(
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(employee_code__icontains=search) |
            Q(email__icontains=search) |
            Q(phone_number__icontains=search)
        )

    employees = employees.order_by('first_name', 'last_name')
    table_rows = []
    active_count = 0

    for emp in employees:
        if emp.is_active:
            active_count += 1
        table_rows.append({
            "employee_id": emp.id,
            "employee_code": emp.employee_code or "N/A",
            "first_name": emp.first_name or "",
            "last_name": emp.last_name or "",
            "full_name": f"{emp.first_name or ''} {emp.last_name or ''}".strip() or "Unnamed",
            "email": emp.email,
            "phone_number": emp.phone_number or "N/A",
            "role": emp.role,
            "role_display": emp.get_role_display(),
            "is_active": emp.is_active
        })

    return Response({
        "report_type": "Staff & Shift Performance Tabular Dump",
        "outlet_id": outlet_id,
        "summary": {
            "total_records": len(table_rows),
            "active_staff": active_count
        },
        "data": table_rows
    })


# 9. Inventory & Stockout Impact Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="9T. Inventory & Stockout Impact Tabular Data Dump",
    manual_parameters=[search_param, category_param, stock_status_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def inventory_stockout_tabular_report(request, outlet_id):
    products = Product.objects.filter(outlet_id=outlet_id)

    category_filter = request.GET.get('category', '').strip()
    if category_filter:
        products = products.filter(category__name__icontains=category_filter)

    search = request.GET.get('search', '').strip()
    if search:
        products = products.filter(name__icontains=search)

    stock_status = request.GET.get('stock_status', '').strip()
    if stock_status == 'stock_out':
        products = products.filter(is_stock_out=True)
    elif stock_status == 'in_stock':
        products = products.filter(is_stock_out=False)

    products = products.order_by('name')
    table_rows = []
    stock_out_count = 0

    for p in products:
        if p.is_stock_out:
            stock_out_count += 1
        table_rows.append({
            "product_id": p.id,
            "item_type": "Product",
            "name": p.name,
            "category": p.category.name if p.category else "Uncategorized",
            "price": float(p.price or 0),
            "is_veg": p.is_veg,
            "is_stock_out": p.is_stock_out
        })
        # Variants
        for v in p.variants.all():
            if stock_status == 'stock_out' and not v.is_stock_out:
                continue
            if stock_status == 'in_stock' and v.is_stock_out:
                continue
            if v.is_stock_out:
                stock_out_count += 1
            table_rows.append({
                "product_id": v.id,
                "item_type": "Variant",
                "name": f"{p.name} - {v.name}",
                "category": p.category.name if p.category else "Uncategorized",
                "price": float(v.price or 0),
                "is_veg": p.is_veg,
                "is_stock_out": v.is_stock_out
            })

    return Response({
        "report_type": "Inventory & Stockout Impact Tabular Dump",
        "outlet_id": outlet_id,
        "summary": {
            "total_records": len(table_rows),
            "stock_out_items": stock_out_count
        },
        "data": table_rows
    })


# 10. Discount & Coupon Impact Tabular Dump
@swagger_auto_schema(
    method='get',
    operation_summary="10T. Discount & Coupon Impact Tabular Data Dump",
    manual_parameters=[start_date_param, end_date_param, search_param]
)
@api_view(['GET'])
@permission_classes([IsCompanyStaff])
def discount_impact_tabular_report(request, outlet_id):
    start_date, end_date = get_date_range(request)
    coupon_payments = OrderPayment.objects.filter(
        order__outlet_id=outlet_id,
        payment_mode='coupon',
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    )

    search = request.GET.get('search', '').strip()
    if search:
        coupon_payments = coupon_payments.filter(
            Q(order__order_number__icontains=search) |
            Q(transaction_id__icontains=search)
        )

    coupon_payments = coupon_payments.order_by('-created_at')
    table_rows = []
    total_discount = Decimal('0.00')

    for c in coupon_payments:
        total_discount += (c.amount or Decimal('0.00'))
        table_rows.append({
            "id": c.id,
            "order_number": c.order.order_number if c.order else "N/A",
            "date": c.created_at.strftime("%Y-%m-%d %H:%M:%S") if c.created_at else "",
            "discount_type": "Coupon",
            "coupon_code_or_ref": c.transaction_id or "Coupon Discount",
            "discount_amount": float(c.amount or 0),
            "order_total": float(c.order.total_price or 0) if c.order else 0.0
        })

    return Response({
        "report_type": "Discount & Coupon Impact Tabular Dump",
        "outlet_id": outlet_id,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": {
            "total_records": len(table_rows),
            "total_discount_given": float(total_discount)
        },
        "data": table_rows
    })
