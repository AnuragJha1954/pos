# Captain App: Frontend Integration Guide & API Flow

This guide outlines exactly how the frontend Captain/Waiter App should communicate with the backend. All Captain API requests require an Employee DRF Auth Token.

---

## 1. Authentication
Waiters will log in using their Employee credentials (you can now assign them the new `Waiter` role in the dashboard).

**Endpoint:** `POST /v1/auth/login/`
Save the returned token locally. Pass it in the headers for all subsequent requests:
```javascript
const headers = {
    'Authorization': `Token ${localStorage.getItem('waiter_token')}`
};
```

---

## 2. Fetching the Floor Plan (Tables)
When the Waiter opens the app, they need to see which tables are empty and which are eating.

**Endpoint:** `GET /api/captain/tables/<outlet_id>/`

```javascript
axios.get('https://dev.mantrapos.cloud/api/captain/tables/1/', { headers })
  .then(response => {
      // response.data.data looks like:
      // [
      //   {
      //     "id": 12,
      //     "table_number": 5,
      //     "status": "empty",
      //     "current_order": null
      //   },
      //   {
      //     "id": 13,
      //     "table_number": 6,
      //     "status": "running",
      //     "current_order": { "id": 105, "order_number": "ORD-1234", "total_price": 450.00 }
      //   }
      // ]
      renderTables(response.data.data);
  });
```

---

## 3. Fetching the Product Catalog
When the Waiter taps a table to take an order, you need to show the menu. This endpoint bypasses restricted menus and fetches **all** active products grouped by category.

**Endpoint:** `GET /api/captain/products/<outlet_id>/`

```javascript
axios.get('https://dev.mantrapos.cloud/api/captain/products/1/', { headers })
  .then(response => {
      // Returns a massive dictionary of all categories and their items/variants
      // Exact same JSON structure as the QR Code Menu endpoint!
      renderProductCatalog(response.data);
  });
```

---

## 4. Punching an Order
This is the master endpoint. It is extremely smart:
* **Empty Table:** Creates a brand new order and sends a KOT to the kitchen.
* **Occupied Table:** Appends the new items to the existing order (for customers wanting more food) and sends a *new* KOT to the kitchen.

**Endpoint:** `POST /api/captain/order/place/<outlet_id>/`

```javascript
const orderPayload = {
    "table_id": 12, // The ID of the table from Step 2
    "items": [
        {
            "product": 105, // Send 'product' for standard items
            "quantity": 2
        },
        {
            "product_variant": 42, // Send 'product_variant' if they selected a size/addon
            "quantity": 1
        }
    ],
    "customer": {
        "name": "Walk-in", 
        "phone_number": ""
    }
};

axios.post('https://dev.mantrapos.cloud/api/captain/order/place/1/', orderPayload, { headers })
  .then(response => {
      alert("Order sent to kitchen!");
  });
```

---

## 5. Reviewing an Active Order
If a customer asks "What have we ordered so far?" or asks for the bill, the Waiter can review the active order.

**Endpoint:** `GET /api/captain/order/active/<outlet_id>/?table_number=<table_id>`

```javascript
axios.get('https://dev.mantrapos.cloud/api/captain/order/active/1/?table_number=12', { headers })
  .then(response => {
      // Returns the active order details, total price, and a list of all items ordered so far.
      showOrderSummary(response.data.data);
  });
```

---

## 6. Requesting Checkout (Generating the Bill)
When the customer is ready to pay, the Waiter taps "Checkout". This does not process payment on the tablet. Instead, it turns the table yellow (`payment_pending`) on the main Cashier's Counter POS, letting the Cashier know to print the receipt and collect money.

**Endpoint:** `POST /api/captain/order/checkout/<outlet_id>/<order_id>/`

```javascript
const orderId = 105; // ID you got from Step 2 or Step 5

axios.post(`https://dev.mantrapos.cloud/api/captain/order/checkout/1/${orderId}/`, {}, { headers })
  .then(response => {
      alert("Checkout requested! The Cashier is printing the bill.");
  });
```
