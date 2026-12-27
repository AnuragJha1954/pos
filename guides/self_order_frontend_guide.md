# Frontend Integration Guide: Self-Order (Takeaway)

This document outlines the minor update to the QR menu's Place Order endpoint to support "self orders" (takeaway) where the customer places and pays for the order without sitting at a table.

---

## The Endpoint

**POST** `/api/qr/orders/place/<outlet_id>/`

To mark an order as a Takeaway/Self-Order that skips the Kitchen pending queue and immediately marks itself as fully paid and settled, you simply need to include `"self_order": true` in the root of your JSON payload.

### Request Body Example (Takeaway / Self Order)

```json
{
    "customer": {
        "name": "Jane Doe",
        "phone_number": "9876543210"
    },
    "items": [
        {
            "product": 10,
            "quantity": 2
        }
    ],
    "mode": "upi",
    "razorpay_order_id": "order_xyz123",
    "razorpay_payment_id": "pay_abc456",
    "razorpay_signature": "sig_789",
    
    "self_order": true
}
```

### What happens in the backend?

When the backend sees `"self_order": true`:
1. It ignores any provided `table_number` and forces it to `null`, effectively marking it as a **Takeaway** order for reporting purposes.
2. It completely bypasses the standard KOT `"pending"` status and forcefully sets the Order status to **`settled`**.
3. It marks the bill payment status as **`success`**.

### For Regular Dine-In QR Orders
For a normal dine-in order where the customer is sitting at a table, simply **omit** the `self_order` key or pass `"self_order": false`, and continue providing the `table_number` as usual. The backend will treat it as a normal `PENDING` order.
