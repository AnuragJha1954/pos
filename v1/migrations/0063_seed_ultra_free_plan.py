from decimal import Decimal
from django.db import migrations


def seed_ultra_free_plan(apps, schema_editor):
    Plan = apps.get_model("v1", "Plan")
    if not Plan.objects.filter(plan_name="Ultra Free", price_tenure="trial").exists():
        Plan.objects.create(
            plan_name="Ultra Free",
            plan_price=Decimal("0.00"),
            price_tenure="trial",
            permissions={},
        )


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("v1", "0062_alter_plan_price_tenure"),
    ]

    operations = [
        migrations.RunPython(seed_ultra_free_plan, reverse_noop),
    ]
