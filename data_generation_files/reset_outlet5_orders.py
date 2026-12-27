import os
import random
import string
from decimal import Decimal
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "pos.settings")
django.setup()

from django.db.models import Max
from django.utils import timezone
from v1.models import Order, OrderItem, Table, Product, KOT


def generate_order_number():
    """Generate a unique 12-char uppercase alphanumeric order number matching counterapi."""
    while True:
        code = "".join(random.choices(string.ascii_uppercase + string.digits, k=12))
        if not Order.objects.filter(order_number=code).exists():
            return code


def run():
    outlet_id = 5
    now = timezone.now()

    # 1. Mark ALL existing orders for outlet 5 (any status: draft, pending, processing, etc.) as settled & paid
    old_orders = Order.objects.filter(outlet_id=outlet_id)
    updated_count = old_orders.update(status="settled", payment_status="success")
    OrderItem.objects.filter(order__outlet_id=outlet_id).update(status="ready")
    Table.objects.filter(outlet_id=outlet_id).update(status="empty", current_order=None)
    print(f"Marked {updated_count} existing orders for outlet {outlet_id} as settled (payment_status=success).")

    # 2. Ensure at least one table exists for outlet 5
    tables = list(Table.objects.filter(outlet_id=outlet_id))
    if not tables:
        tables = [
            Table.objects.create(
                outlet_id=outlet_id,
                table_number=1,
                table_id=f"OUT{outlet_id}T1",
                location="Main",
                status="empty",
            )
        ]

    products = list(Product.objects.filter(outlet_id=outlet_id))
    last_kot_num = (
        KOT.objects.filter(table__outlet_id=outlet_id).aggregate(m=Max("kot_number"))["m"] or 0
    )

    # 3. Create 10 new random orders (pending / processing) with latest timestamp
    for idx in range(1, 11):
        table = random.choice(tables)
        product = random.choice(products) if products else None
        qty = random.randint(1, 3)
        unit_price = (
            product.price
            if product
            else Decimal(str(random.choice([50, 80, 120, 150, 200])))
        )
        total = unit_price * qty
        item_name = product.name if product else f"Item {idx}"
        order_num = generate_order_number()
        order_status = random.choice(["pending", "processing"])
        order_ts = timezone.now()

        order = Order.objects.create(
            outlet_id=outlet_id,
            order_number=order_num,
            order_date=order_ts,
            total_price=total,
            gst=Decimal("0.00"),
            status=order_status,
            payment_status="pending",
            table_number=table,
        )
        OrderItem.objects.create(
            order=order,
            product=product,
            quantity=qty,
            price=unit_price,
            total_price=total,
            gst=Decimal("0.00"),
            status=order_status,
        )
        KOT.objects.create(
            table=table,
            order=order,
            kot_number=last_kot_num + idx,
            items=[
                {
                    "product_id": product.id if product else None,
                    "product_name": item_name,
                    "quantity": qty,
                }
            ],
        )
        print(
            f"Created id={order.id} | order_number={order_num} | status={order_status} | "
            f"table={table.table_number} | {qty}x {item_name} | total={total}"
        )

    active_kot_orders = Order.objects.filter(
        outlet_id=outlet_id,
        status__in=["pending", "processing", "PENDING", "CONFIRMED", "PROCESSING"],
    ).count()
    print(f"Done! Active Counter/KOT orders for outlet {outlet_id}: {active_kot_orders}")


if __name__ == "__main__":
    run()
