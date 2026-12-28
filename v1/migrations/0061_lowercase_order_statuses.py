from django.db import migrations
from v1.order_status import ALLOWED_ORDER_STATUSES


def lowercase_order_statuses(apps, schema_editor):
    Order = apps.get_model("v1", "Order")
    allowed = set(ALLOWED_ORDER_STATUSES)
    for order in Order.objects.all().only("id", "status"):
        if not order.status:
            continue
        lowered = str(order.status).lower()
        if lowered not in allowed:
            print(f"[0061_lowercase_order_statuses] Unknown status left unchanged: order_id={order.id}, status={order.status!r}")
            continue
        if order.status != lowered:
            Order.objects.filter(id=order.id).update(status=lowered)


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("v1", "0060_order_needs_kitchen_alter_order_status"),
    ]

    operations = [
        migrations.RunPython(lowercase_order_statuses, reverse_noop),
    ]
