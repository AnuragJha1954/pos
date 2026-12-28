from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from v1.models import Order, Table
from v1.order_status import KITCHEN_STATUSES, STATUS_SETTLED


class Command(BaseCommand):
    help = "Find (and optionally settle) stuck kitchen orders older than N hours."

    def add_arguments(self, parser):
        parser.add_argument(
            "--hours",
            type=float,
            default=12.0,
            help="Age threshold in hours based on updated_at (default: 12).",
        )
        parser.add_argument(
            "--confirm",
            action="store_true",
            help="Actually settle stuck orders and clear empty tables pointing to them.",
        )

    def handle(self, *args, **options):
        hours = options["hours"]
        cutoff = timezone.now() - timedelta(hours=hours)

        active_table_order_ids = set(
            Table.objects.exclude(status="empty")
            .exclude(current_order__isnull=True)
            .values_list("current_order_id", flat=True)
        )

        stuck_qs = (
            Order.objects.select_related("outlet")
            .filter(status__in=KITCHEN_STATUSES, updated_at__lte=cutoff)
            .exclude(id__in=active_table_order_ids)
            .order_by("outlet_id", "order_date")
        )

        stuck_orders = list(stuck_qs)
        if not stuck_orders:
            self.stdout.write(f"No stuck orders found older than {hours} hours.")
            return

        by_outlet = defaultdict(lambda: {"count": 0, "total": Decimal("0.00")})
        for o in stuck_orders:
            outlet_name = o.outlet.outlet_name if o.outlet else f"Outlet {o.outlet_id}"
            self.stdout.write(
                f"[{outlet_name}] order_number={o.order_number} | date={o.order_date} | "
                f"status={o.status} | payment_status={o.payment_status} | total={o.total_price}"
            )
            by_outlet[outlet_name]["count"] += 1
            by_outlet[outlet_name]["total"] += o.total_price or Decimal("0.00")

        self.stdout.write("Summary per outlet:")
        for outlet_name, stats in by_outlet.items():
            self.stdout.write(
                f"  {outlet_name}: count={stats['count']}, total_amount={stats['total']}"
            )

        if not options["confirm"]:
            self.stdout.write("Dry-run complete (no --confirm passed). No changes made.")
            return

        order_ids = [o.id for o in stuck_orders]
        with transaction.atomic():
            updated = Order.objects.filter(id__in=order_ids).update(
                status=STATUS_SETTLED,
                payment_status="success",
            )
            cleared_tables = Table.objects.filter(
                status="empty",
                current_order_id__in=order_ids,
            ).update(current_order=None)

        self.stdout.write(
            self.style.SUCCESS(
                f"Settled {updated} stuck orders and cleared {cleared_tables} empty tables."
            )
        )
