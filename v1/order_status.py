from django.db import transaction

STATUS_DRAFT = "draft"
STATUS_PENDING_CONFIRMATION = "pending_confirmation"
STATUS_CONFIRMED = "confirmed"
STATUS_PENDING = "pending"
STATUS_PROCESSING = "processing"
STATUS_READY = "ready"
STATUS_COMPLETED = "completed"
STATUS_PAYMENT_PENDING = "payment_pending"
STATUS_SETTLED = "settled"
STATUS_CANCELLED = "cancelled"
STATUS_REJECTED = "rejected"
STATUS_REFUNDED = "refunded"

ALLOWED_ORDER_STATUSES = (
    STATUS_DRAFT,
    STATUS_PENDING_CONFIRMATION,
    STATUS_CONFIRMED,
    STATUS_PENDING,
    STATUS_PROCESSING,
    STATUS_READY,
    STATUS_COMPLETED,
    STATUS_PAYMENT_PENDING,
    STATUS_SETTLED,
    STATUS_CANCELLED,
    STATUS_REJECTED,
    STATUS_REFUNDED,
)

KITCHEN_STATUSES = (
    STATUS_CONFIRMED,
    STATUS_PENDING,
    STATUS_PROCESSING,
)

CLOSED_STATUSES = (
    STATUS_SETTLED,
    STATUS_CANCELLED,
    STATUS_REJECTED,
    STATUS_REFUNDED,
)


def mark_paid(order):
    """Mark an order paid; send to kitchen ('confirmed') if needs_kitchen is True, else 'settled'."""
    order.payment_status = "success"
    if order.needs_kitchen:
        order.status = STATUS_CONFIRMED
    else:
        order.status = STATUS_SETTLED
    return order


def mark_kitchen_done(order, target_status=STATUS_COMPLETED):
    """Mark kitchen work done; settle immediately if no table and already paid."""
    order.needs_kitchen = False
    if order.table_number is None and order.payment_status == "success":
        order.status = STATUS_SETTLED
    else:
        order.status = target_status
    return order


def clear_table_atomic(table):
    """
    Clear a table to 'empty' in a single transaction:
    settle its current_order (unless cancelled/rejected/refunded),
    delete temporary KOTs for the table, and clear current_order.
    """
    from v1.models import KOT, Order, Table

    with transaction.atomic():
        locked_table = Table.objects.select_for_update().select_related("current_order").get(id=table.id)
        locked_table.status = "empty"

        current_order = locked_table.current_order
        if current_order is not None:
            locked_order = Order.objects.select_for_update().get(id=current_order.id)
            if locked_order.status not in (STATUS_CANCELLED, STATUS_REJECTED, STATUS_REFUNDED):
                locked_order.status = STATUS_SETTLED
                locked_order.payment_status = "success"
                locked_order.save(update_fields=["status", "payment_status", "updated_at"])

        KOT.objects.filter(table=locked_table).delete()
        locked_table.current_order = None
        locked_table.save(update_fields=["status", "current_order"])
        return locked_table
