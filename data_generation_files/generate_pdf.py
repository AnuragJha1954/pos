import markdown
from xhtml2pdf import pisa

md_text = """
# MantraPOS Frontend Integration Guide

This document outlines the core architectural updates, global configurations, and new endpoints for the frontend team to implement.

## 1. Global Authentication Config (CRITICAL)

The backend has been updated to support **raw tokens** to make your integration easier. You no longer need to prefix tokens with `Token ` or `Bearer `.

**Axios / Fetch Setup:**
Whenever a user logs in, store the `token` returned by `/api/userauth/login/`. Send it in the `Authorization` header exactly as it is for all future requests.

## 2. Global Plan Enforcement & 403 Handling

The backend is now heavily secured to prevent users with expired subscriptions from using the POS.

**What you need to do:**
You must implement a global error handler for `403 Forbidden` responses. If an API call fails with a 403 and the detail states *"Your subscription plan is expired or inactive"*, immediately redirect the user to the **Subscription/Billing page** and lock the UI.

Additionally, the `/api/userauth/login/` endpoint will now instantly reject logins (with a 403) if the user's plan is expired.

## 3. Helpdesk Ticketing (Multi-File Support)

The Helpdesk `create_ticket` endpoint has been upgraded to support multiple file uploads (images or PDFs).

**Endpoint:** `POST /api/helpdesk/tickets/create/<user_id>/<outlet_id>/`

**Implementation:**
You must use `FormData` and append multiple files to the exact same `media` key. Do not use JSON.

When fetching tickets via `GET /api/helpdesk/tickets/<outlet_id>/`, the response will include a `media_files` array containing absolute URLs to the files.

## 4. The Analytics & Reporting Engine

The backend now exposes 20 dedicated reporting endpoints under `/api/v1/reports/<outlet_id>/...`. These are split into two categories:

**A. Overview Reports (For Dashboards & Graphs)**
These endpoints return aggregated stats, totals, and percentages. Example: `/api/v1/reports/<id>/overview/sales/`

**B. Tabular Reports (For Data Tables & Exports)**
These endpoints return paginated, detailed lists of raw data suitable for rendering in UI tables. Example: `/api/v1/reports/<id>/tabular/sales/`

**Global Filters**
Every single report supports global query parameters. You can append these to any report URL:
- `?start_date=YYYY-MM-DD`
- `?end_date=YYYY-MM-DD`
- `?search=text` 
- `?status=completed` 
- `?payment_mode=upi` 
- `?order_type=dine-in` 

## 5. Subscriptions & KOT Access

The `kot` (Kitchen Order Ticket) app endpoints are completely isolated. 
When a user logs in, the backend returns a `has_kot` boolean inside their `plan` details object.

**Frontend Rule:** If `user.plan.has_kot === false`, do not render the Kitchen Display UI buttons on the frontend. If a smart user tries to force their way in, the backend will automatically return a `403 Forbidden` error protecting the `/api/kot/` endpoints.

## 6. GST/Tax Logic

The backend handles all mathematical GST calculations automatically upon Bill Settlement.
However, for rendering prices on the frontend menu, pay attention to these variables:

1. `company.gst_enabled` (Boolean) - If false, hide all tax UI elements.
2. `product.is_gst_inclusive` (Boolean) - If true, the price you show on the menu already includes the tax. If false, the price shown is the base price, and tax is added on top during checkout.
"""

html_body = markdown.markdown(md_text)

html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
    @page {{
        size: a4;
        margin: 2cm;
    }}
    body {{
        font-family: Helvetica, Arial, sans-serif;
        color: #333;
        line-height: 1.5;
    }}
    h1 {{ color: #f97316; font-size: 24px; border-bottom: 2px solid #f97316; padding-bottom: 10px; margin-bottom: 20px; }}
    h2 {{ color: #1e293b; font-size: 18px; margin-top: 30px; }}
    p {{ font-size: 12px; margin-bottom: 10px; }}
    ul {{ font-size: 12px; }}
    code {{ background-color: #f1f5f9; padding: 2px 4px; font-family: monospace; color: #e11d48; }}
</style>
</head>
<body>
{html_body}
</body>
</html>
"""

with open("MantraPOS_Frontend_Guide.pdf", "w+b") as result_file:
    pisa_status = pisa.CreatePDF(html, dest=result_file)

if pisa_status.err:
    print("PDF generation failed.")
else:
    print("PDF created successfully!")
