from django.utils.html import format_html

GREEN_STATUSES = {"settled", "success", "active", "approved"}
ORANGE_STATUSES = {"pending", "processing", "confirmed", "ready", "payment_pending", "initiated"}
RED_STATUSES = {"cancelled", "rejected", "failed", "expired"}


def get_status_badge_meta(value):
    """Return (css_class, human_label) for a status value."""
    raw = "" if value is None else str(value).strip()
    norm = raw.lower()
    if norm in GREEN_STATUSES:
        css = "m-badge--green"
    elif norm in ORANGE_STATUSES:
        css = "m-badge--orange"
    elif norm in RED_STATUSES:
        css = "m-badge--red"
    else:
        css = "m-badge--grey"

    label = raw.replace("_", " ").strip().capitalize() if raw else "-"
    return css, label


def render_status_badge(value):
    css, label = get_status_badge_meta(value)
    return format_html('<span class="m-badge {}">{}</span>', css, label)
