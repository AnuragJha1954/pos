# POS System — GST Enable / Disable Frontend Integration Guide

> **Target Audience:** Frontend Web (Admin Panel, Counter POS), QR Menu, & Captain App Developers  
> **Base URL:** `https://dev.mantrapos.cloud` (or `http://localhost:8000` locally)

---

## 1. Overview: How GST Toggle Works

GST is controlled at the **Company** level via `company.gst_enabled` (defaults to `true`).  
When GST is **disabled** (`gst_enabled: false`):
- **Product APIs** (`Counter`, `QR`, `Captain`) automatically **omit** `gst_percent` / `gst_percentage` and `is_gst_inclusive` from product and variant objects.
- **Order Placement APIs** (`Counter`, `QR`, `Captain`) ignore product GST percentages/inclusive flags, set `gst = 0.00`, and charge only `price * quantity`.

When GST is **enabled** (`gst_enabled: true`):
- **Product APIs** return `gst_percent` / `gst_percentage` and `is_gst_inclusive` on products and variants.
- **Order Placement APIs** calculate `gst` (either extracted if `is_gst_inclusive: true`, or added on top if `is_gst_inclusive: false`).

---

## 2. Admin Panel: Toggle GST Endpoint

### Endpoint
```http
PATCH /v1/panel/api/company/{company_id}/toggle-gst/
```

### Headers
```http
Content-Type: application/json
Authorization: Token <TOKEN>
```

### Request Body

#### Case A: Disable GST
```json
{
  "gst_enabled": false
}
```

#### Case B: Enable GST (when company already has a `gst_in`)
```json
{
  "gst_enabled": true
}
```

#### Case C: Enable GST (when company does NOT have a `gst_in` yet)
```json
{
  "gst_enabled": true,
  "gst_in": "29ABCDE1234F1Z5"
}
```

### Responses

#### `200 OK`
```json
{
  "error": false,
  "message": "GST has been enabled successfully.",
  "gst_enabled": true
}
```
*(or `"GST has been disabled successfully."` with `"gst_enabled": false`)*

#### `400 Bad Request` (Missing `gst_in` when enabling GST for the first time)
```json
{
  "error": true,
  "message": "GST Number is required to enable GST."
}
```

#### `400 Bad Request` (Missing `gst_enabled` field)
```json
{
  "error": true,
  "message": "gst_enabled field is required."
}
```

#### `404 Not Found`
```json
{
  "error": true,
  "message": "Company not found."
}
```

---

## 3. How Product Responses Change (`Counter`, `QR`, `Captain`)

### 3.1 Counter Products (`GET /v1/counter/api/{outlet_id}/products/`)

| `gst_enabled` | Product Object Fields | Variant Object Fields |
| :--- | :--- | :--- |
| **`true`** | Includes `"gst_percent"` and `"is_gst_inclusive"` | Includes `"is_gst_inclusive"` |
| **`false`** | **Omits** `"gst_percent"` and `"is_gst_inclusive"` | **Omits** `"is_gst_inclusive"` |

**Example Item (`gst_enabled: true`):**
```json
{
  "id": 12,
  "name": "Irani Chai",
  "price": "20.00",
  "gst_percent": "5.00",
  "is_gst_inclusive": false,
  "variants": [
    {
      "id": 4,
      "name": "Full",
      "price": "25.00",
      "is_gst_inclusive": false
    }
  ]
}
```

**Example Item (`gst_enabled: false`):**
```json
{
  "id": 12,
  "name": "Irani Chai",
  "price": "20.00",
  "variants": [
    {
      "id": 4,
      "name": "Full",
      "price": "25.00"
    }
  ]
}
```

---

### 3.2 QR & Captain Products (`GET /v1/qr/api/{outlet_id}/products/` & `GET /api/captain/{outlet_id}/products/`)

| `gst_enabled` | Product Object Fields | Variant Object Fields |
| :--- | :--- | :--- |
| **`true`** | Includes `"gst_percentage"` and `"is_gst_inclusive"` | Includes `"is_gst_inclusive"` |
| **`false`** | **Omits** `"gst_percentage"` and `"is_gst_inclusive"` | **Omits** `"is_gst_inclusive"` |

> **Frontend Detection Tip:**  
> Since the product endpoints do not return a top-level `gst_enabled` boolean, you can detect whether GST is active for an outlet directly from the first product in the list:
> ```javascript
> const isGstEnabled = firstProduct
>   ? ('gst_percent' in firstProduct || 'gst_percentage' in firstProduct)
>   : true;
> ```

---

## 4. Cart & Checkout Calculation Rules (Frontend Preview)

To ensure your frontend cart preview matches the backend order total **100%**, use this exact logic:

```javascript
/**
 * Calculate line item subtotal, GST, and final total matching backend logic.
 *
 * @param {number} price - Unit price (product.price or variant.price)
 * @param {number} quantity - Item quantity
 * @param {number|string|null} gstPercent - product.gst_percent or product.gst_percentage
 * @param {boolean} isGstInclusive - product/variant is_gst_inclusive
 * @param {boolean} gstEnabled - Whether company GST is enabled
 */
export function calculateItemTotals({
  price,
  quantity,
  gstPercent = 0,
  isGstInclusive = false,
  gstEnabled = false,
}) {
  const unitPrice = Number(price) || 0;
  const qty = Number(quantity) || 0;
  const totalItemPrice = unitPrice * qty;

  if (!gstEnabled) {
    return {
      subtotal: totalItemPrice,
      gstAmount: 0,
      finalPrice: totalItemPrice,
    };
  }

  const gstRate = Number(gstPercent) || 0;
  let gstAmount = 0;
  let finalPrice = totalItemPrice;

  if (isGstInclusive) {
    const rateExcl = unitPrice / (1 + gstRate / 100);
    gstAmount = totalItemPrice - rateExcl * qty;
    finalPrice = totalItemPrice;
  } else {
    gstAmount = (gstRate / 100) * totalItemPrice;
    finalPrice = totalItemPrice + gstAmount;
  }

  return {
    subtotal: Number((finalPrice - gstAmount).toFixed(2)),
    gstAmount: Number(gstAmount.toFixed(2)),
    finalPrice: Number(finalPrice.toFixed(2)),
  };
}
```

---

## 5. UI Behavior Checklist

### A. Company Settings Page (Admin Panel)
- [ ] Add a **"Enable GST"** toggle switch that calls `PATCH /v1/panel/api/company/{company_id}/toggle-gst/`.
- [ ] If the user toggles GST **ON** and `company.gst_in` is empty (`null` or `""`), show a modal/input asking for the **GSTIN Number** (`gst_in`) before submitting, or handle the `400` response `"GST Number is required to enable GST."`.
- [ ] Persist `gst_enabled` in your app state/store so the UI updates immediately without needing a full reload.

### B. Product Create / Edit Forms (Admin Panel)
- [ ] When `gst_enabled` is `false`, hide or disable the `gst_percentage` and `is_gst_inclusive` inputs.
- [ ] When `gst_enabled` is `true`, show `gst_percentage` and `is_gst_inclusive` for products and variants.

### C. Counter POS, QR Menu & Captain App
- [ ] Check whether `gst_percent` / `gst_percentage` exists on fetched products.
- [ ] **When GST is disabled:**
  - Hide GST % tags on product cards.
  - Hide the `GST / Tax` row in the Cart summary and Bill preview (or display `₹0.00` only if required by layout).
  - Do not display `GSTIN` on customer-facing receipts/bills if GST is disabled.
- [ ] **When GST is enabled:**
  - Show `GST` breakdown in Cart summary (`Inclusive` vs `Exclusive` handled via `calculateItemTotals`).
  - Display `company.gst_in` / `outlet.gst_number` and tax breakdown on printed bills/receipts.

---

## 6. Quick Integration Snippet (Axios)

```javascript
export const toggleCompanyGst = async (companyId, gstEnabled, gstIn = null) => {
  const payload = { gst_enabled: gstEnabled };
  if (gstEnabled && gstIn) {
    payload.gst_in = gstIn;
  }

  const response = await api.patch(
    `/v1/panel/api/company/${companyId}/toggle-gst/`,
    payload
  );
  return response.data; // { error: false, message: "...", gst_enabled: true/false }
};
```
