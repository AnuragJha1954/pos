from decimal import Decimal

from v1.models import Customer


def attach_order_customer(order, customer_data):
    """
    Attach a Customer row to `order`.
    - For an order that already has a Customer row, keep that row and only fill
      blank name/phone_number if provided.
    - Otherwise always create a new Customer row for this order.
    """
    data = customer_data if isinstance(customer_data, dict) else {}
    raw_name = data.get("name")
    raw_phone = data.get("phone_number")
    name = "" if raw_name is None else str(raw_name).strip()
    phone = "" if raw_phone is None else str(raw_phone).strip()

    existing = order.customers.order_by("id").first()
    if existing is not None:
        updated_fields = []
        if not (existing.name or "").strip() and name:
            existing.name = name
            updated_fields.append("name")
        if not (existing.phone_number or "").strip() and phone:
            existing.phone_number = phone
            updated_fields.append("phone_number")
        if updated_fields:
            existing.save(update_fields=updated_fields)
        return existing

    return Customer.objects.create(order=order, name=name, phone_number=phone)


def calculate_item_totals(unit_price, quantity, gst_percentage, is_gst_inclusive, gst_enabled):
    """
    Return (gst_amount, total_item_final_price) using counter place_order math.
    """
    total_item_price = unit_price * quantity
    if not gst_enabled:
        return Decimal("0.00"), total_item_price

    gst = gst_percentage or Decimal("0.00")
    if is_gst_inclusive:
        rate_excl = unit_price / (Decimal("1") + gst / Decimal("100"))
        gst_amount = total_item_price - (rate_excl * quantity)
        final_price = total_item_price
    else:
        gst_amount = (gst / Decimal("100")) * total_item_price
        final_price = total_item_price + gst_amount

    return gst_amount, final_price
