from decimal import Decimal
from v1.models import Plan

ULTRA_FREE_PLAN_NAME = "Ultra Free"
ULTRA_FREE_DAYS = 15


def get_ultra_free_plan():
    plan = Plan.objects.filter(
        plan_name=ULTRA_FREE_PLAN_NAME,
        price_tenure="trial",
    ).order_by("id").first()
    if plan is not None:
        return plan
    return Plan.objects.create(
        plan_name=ULTRA_FREE_PLAN_NAME,
        plan_price=Decimal("0.00"),
        price_tenure="trial",
        permissions={},
    )
