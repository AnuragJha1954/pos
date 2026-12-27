# POS System - Reports & Analytics Frontend Integration Guide

> **Version:** 1.0.0  
> **Target Audience:** Frontend Web & Mobile Developers (React, Next.js, Vue, Angular, React Native, Flutter)  
> **Base URL:** `https://dev.mantrapos.cloud/v1/panel/api/` (or your local/staging base URL e.g. `http://localhost:8000/v1/panel/api/`)

---

## 1. Architecture & Design Principles

The Reports API is built using a **two-tier architecture** for every report module:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           REPORT MODULE WORKFLOW                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  1. Analytics & Overview Endpoint (/reports/<module>/{outlet_id}/)          │
│     ├── overview_stats  ──> Top KPI Summary Cards (revenue, orders, etc.)    │
│     ├── graphs          ──> Ready-to-render data for Chart.js / Recharts    │
│     └── table_data      ──> Quick preview rows (Top 100)                    │
│                                                                             │
│  2. Tabular Data Dump Endpoint (/reports/<module>/{outlet_id}/tabular/)     │
│     ├── summary         ──> Summary statistics for filtered dataset         │
│     └── data            ──> Full flat records for DataTables, Pagination,   │
│                             Search, Column Sorting, and CSV/Excel Export    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Global Rules & Conventions
1. **HTTP Method:** All report endpoints use `GET`.
2. **Date Parameters:**
   - `start_date` (`YYYY-MM-DD`)
   - `end_date` (`YYYY-MM-DD`)
   - **Default Behavior:** If omitted, backend automatically defaults to the **last 30 days** (`start_date = today - 30 days`, `end_date = today`).
3. **Outlet Scoping:** Pass `{outlet_id}` (integer) as a URL path parameter.
4. **Headers:**
   ```http
   Content-Type: application/json
   Authorization: Bearer <JWT_ACCESS_TOKEN>
   ```

---

## 2. Quick Endpoint Reference Matrix

| # | Module | Analytics & Charts Route | Tabular & Export Route | Supported Filters |
|---|---|---|---|---|
| **1** | **Sales & Revenue** | `GET /reports/sales/{outlet_id}/` | `GET /reports/sales/{outlet_id}/tabular/` | `start_date`, `end_date`, `search`, `status`, `order_type`, `payment_mode` |
| **2** | **Menu & Products** | `GET /reports/menu/{outlet_id}/` | `GET /reports/menu/{outlet_id}/tabular/` | `start_date`, `end_date`, `search`, `category` |
| **3** | **Kitchen & KOTs** | `GET /reports/kitchen/{outlet_id}/` | `GET /reports/kitchen/{outlet_id}/tabular/` | `start_date`, `end_date`, `search` |
| **4** | **Tables & Dine-In** | `GET /reports/tables/{outlet_id}/` | `GET /reports/tables/{outlet_id}/tabular/` | `start_date`, `end_date`, `search`, `status` |
| **5** | **Customers & Retention**| `GET /reports/customers/{outlet_id}/` | `GET /reports/customers/{outlet_id}/tabular/` | `start_date`, `end_date`, `search` |
| **6** | **Payments & Cash Flow**| `GET /reports/payments/{outlet_id}/` | `GET /reports/payments/{outlet_id}/tabular/` | `start_date`, `end_date`, `search`, `payment_mode` |
| **7** | **Expense & Profit** | `GET /reports/expenses/{outlet_id}/` | `GET /reports/expenses/{outlet_id}/tabular/` | `start_date`, `end_date`, `search` |
| **8** | **Staff & Performance** | `GET /reports/staff/{outlet_id}/` | `GET /reports/staff/{outlet_id}/tabular/` | `search`, `role` |
| **9** | **Inventory & Stockouts**| `GET /reports/inventory/{outlet_id}/` | `GET /reports/inventory/{outlet_id}/tabular/` | `search`, `category`, `stock_status` |
| **10**| **Discounts & Coupons** | `GET /reports/discounts/{outlet_id}/` | `GET /reports/discounts/{outlet_id}/tabular/` | `start_date`, `end_date`, `search` |

---

## 3. Detailed Module Specifications

---

### Module 1: Sales & Revenue Analytics

#### 1A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/sales/{outlet_id}/`
- **Query Params:** `start_date` *(optional)*, `end_date` *(optional)*

##### Response:
```json
{
  "overview_stats": {
    "total_revenue": 145250.00,
    "total_orders": 642,
    "avg_order_value": 226.24,
    "total_gst": 7262.50
  },
  "graphs": {
    "daily_trend": [
      {
        "date": "2026-09-01",
        "revenue": 5200.0,
        "orders": 24
      },
      {
        "date": "2026-09-02",
        "revenue": 6150.0,
        "orders": 28
      }
    ],
    "order_type_split": [
      { "name": "Dine-in", "value": 98400.0 },
      { "name": "Takeaway", "value": 46850.0 }
    ]
  },
  "table_data": [
    {
      "order_number": "ORD-20260901-001",
      "date": "2026-09-01 14:32",
      "type": "Dine-in",
      "total_price": 450.0,
      "gst": 22.5,
      "payment_mode": "upi"
    }
  ]
}
```

##### UI Widget Recommendations:
- `overview_stats`: 4 Top Metric Cards (Total Sales ₹, Total Orders, Average Order Value ₹, GST Collected ₹).
- `graphs.daily_trend`: Dual-axis Line Chart (Left Y: Revenue in ₹, Right Y: Orders count, X: Date).
- `graphs.order_type_split`: Donut / Pie Chart showing Dine-in vs Takeaway split.

---

#### 1B. Full Tabular Data Dump & Export
- **Endpoint:** `GET /v1/panel/api/reports/sales/{outlet_id}/tabular/`
- **Query Params:**
  - `start_date` (`YYYY-MM-DD`)
  - `end_date` (`YYYY-MM-DD`)
  - `search` (Search by order number, payment mode, or status)
  - `status` (`completed`, `settled`, `pending`, `cancelled`, etc.)
  - `order_type` (`dine_in` or `takeaway`)
  - `payment_mode` (`upi`, `cash`, `coupon`)

##### Response:
```json
{
  "report_type": "Sales & Revenue Tabular Dump",
  "outlet_id": 1,
  "start_date": "2026-08-25",
  "end_date": "2026-09-24",
  "summary": {
    "total_records": 642,
    "total_revenue": 145250.00,
    "total_gst": 7262.50
  },
  "data": [
    {
      "id": 1042,
      "order_number": "ORD-20260924-008",
      "order_date": "2026-09-24 19:45:10",
      "order_type": "Dine-in",
      "table_number": "T-04",
      "status": "settled",
      "total_price": 540.0,
      "gst": 27.0,
      "payment_mode": "upi",
      "payment_status": "success",
      "note": "Extra spicy"
    }
  ]
}
```

---

### Module 2: Menu & Product Performance

#### 2A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/menu/{outlet_id}/`
- **Query Params:** `start_date`, `end_date`

##### Response:
```json
{
  "overview_stats": {
    "total_items_sold": 1845,
    "total_product_revenue": 142800.0,
    "top_selling_item": "Irani Chai",
    "lowest_selling_item": "Egg puff"
  },
  "graphs": {
    "top_10_products": [
      {
        "name": "Irani Chai",
        "category": "Beverages",
        "qty": 412,
        "revenue": 10300.0
      },
      {
        "name": "Punugulu",
        "category": "Snacks",
        "qty": 180,
        "revenue": 9900.0
      }
    ],
    "revenue_by_category": [
      { "name": "Beverages", "value": 58200.0 },
      { "name": "Snacks", "value": 84600.0 }
    ]
  },
  "table_data": [ ... ]
}
```

##### UI Widget Recommendations:
- `overview_stats`: 4 Stat Badges (Total Items Sold, Product Revenue ₹, Best Performer, Slowest Performer).
- `graphs.top_10_products`: Horizontal Bar Chart ranked by `qty` or `revenue`.
- `graphs.revenue_by_category`: Donut Chart showing % share of each category.

---

#### 2B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/menu/{outlet_id}/tabular/`
- **Query Params:** `start_date`, `end_date`, `search`, `category`

##### Response:
```json
{
  "report_type": "Menu & Product Performance Tabular Dump",
  "outlet_id": 1,
  "start_date": "2026-08-25",
  "end_date": "2026-09-24",
  "summary": {
    "total_records": 18,
    "total_quantity_sold": 1845,
    "total_revenue": 142800.0
  },
  "data": [
    {
      "item_id": "P_12",
      "item_name": "Bun maska",
      "item_type": "Product",
      "category": "Beverages",
      "quantity_sold": 145,
      "total_revenue": 7975.0,
      "last_sold_price": 55.0
    },
    {
      "item_id": "V_4",
      "item_name": "Irani Chai - Full",
      "item_type": "Variant",
      "category": "Beverages",
      "quantity_sold": 220,
      "total_revenue": 5500.0,
      "last_sold_price": 25.0
    }
  ]
}
```

---

### Module 3: Kitchen Efficiency & KOT Analytics

#### 3A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/kitchen/{outlet_id}/`
- **Query Params:** `start_date`, `end_date`

##### Response:
```json
{
  "overview_stats": {
    "total_kots": 512,
    "avg_prep_time_mins": "Not Tracked",
    "peak_kitchen_hour": "2026-09-24 19:00"
  },
  "graphs": {
    "kot_hourly_volume": [
      { "time": "2026-09-24 17:00", "kots": 14 },
      { "time": "2026-09-24 18:00", "kots": 35 },
      { "time": "2026-09-24 19:00", "kots": 62 },
      { "time": "2026-09-24 20:00", "kots": 58 }
    ]
  },
  "table_data": [ ... ]
}
```

##### UI Widget Recommendations:
- `overview_stats`: Cards for Total KOTs Generated, Peak Kitchen Rush Hour.
- `graphs.kot_hourly_volume`: Bar or Area Heatmap Chart showing hourly load on the kitchen.

---

#### 3B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/kitchen/{outlet_id}/tabular/`
- **Query Params:** `start_date`, `end_date`, `search` (Search KOT number or Order number)

##### Response:
```json
{
  "report_type": "Kitchen Efficiency & KOT Tabular Dump",
  "outlet_id": 1,
  "start_date": "2026-08-25",
  "end_date": "2026-09-24",
  "summary": {
    "total_records": 512
  },
  "data": [
    {
      "kot_id": 890,
      "kot_number": "KOT-0890",
      "order_number": "ORD-20260924-008",
      "table_number": "1",
      "created_at": "2026-09-24 19:42:15",
      "items_count": 3,
      "items_detail": [
        { "name": "Irani Chai", "quantity": 2, "variant": "Full" },
        { "name": "Punugulu", "quantity": 1, "variant": null }
      ],
      "order_status": "processing"
    }
  ]
}
```

---

### Module 4: Table & Dine-in Utilization

#### 4A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/tables/{outlet_id}/`
- **Query Params:** `start_date`, `end_date`

##### Response:
```json
{
  "overview_stats": {
    "total_dine_in_orders": 435,
    "most_profitable_table": "Table 3",
    "avg_dine_in_order_value": 248.50,
    "total_dine_in_revenue": 108097.50
  },
  "graphs": {
    "revenue_by_table": [
      { "table_no": "Table 3", "total_orders": 98, "total_revenue": 24500.0 },
      { "table_no": "Table 1", "total_orders": 85, "total_revenue": 21250.0 },
      { "table_no": "Table 2", "total_orders": 74, "total_revenue": 18500.0 }
    ]
  },
  "table_data": [ ... ]
}
```

---

#### 4B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/tables/{outlet_id}/tabular/`
- **Query Params:** `start_date`, `end_date`, `search`, `status` (`empty`, `occupied`, `billed`)

##### Response:
```json
{
  "report_type": "Table & Dine-in Utilization Tabular Dump",
  "outlet_id": 1,
  "start_date": "2026-08-25",
  "end_date": "2026-09-24",
  "summary": {
    "total_records": 12,
    "total_dine_in_orders": 435,
    "total_dine_in_revenue": 108097.50
  },
  "data": [
    {
      "table_id": 5,
      "table_number": "1",
      "table_code": "TBL-001",
      "location": "AC Hall",
      "current_status": "Empty",
      "period_orders_count": 85,
      "period_revenue": 21250.0
    }
  ]
}
```

---

### Module 5: Customer Retention & Loyalty

#### 5A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/customers/{outlet_id}/`
- **Query Params:** `start_date`, `end_date`

##### Response:
```json
{
  "overview_stats": {
    "total_unique_customers": 320,
    "repeat_customers_pct": 34.69,
    "new_customers": 209,
    "avg_customer_lifetime_value": 453.90
  },
  "graphs": {
    "new_vs_repeat": [
      { "name": "New", "value": 209 },
      { "name": "Repeat", "value": 111 }
    ]
  },
  "table_data": [ ... ]
}
```

---

#### 5B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/customers/{outlet_id}/tabular/`
- **Query Params:** `start_date`, `end_date`, `search` (Search customer name or phone number)

##### Response:
```json
{
  "report_type": "Customer Retention & Loyalty Tabular Dump",
  "outlet_id": 1,
  "start_date": "2026-08-25",
  "end_date": "2026-09-24",
  "summary": {
    "total_records": 320,
    "total_customers": 320,
    "repeat_customers": 111,
    "total_customer_spend": 145250.00
  },
  "data": [
    {
      "name": "Rahul Sharma",
      "phone_number": "9876543210",
      "customer_type": "Repeat",
      "total_visits": 6,
      "total_spend": 2140.0,
      "avg_order_value": 356.67,
      "last_visit_date": "2026-09-24 18:20"
    },
    {
      "name": "Walk-in Customer",
      "phone_number": "N/A",
      "customer_type": "New",
      "total_visits": 1,
      "total_spend": 120.0,
      "avg_order_value": 120.0,
      "last_visit_date": "2026-09-24 16:10"
    }
  ]
}
```

---

### Module 6: Payment & Cash Flow Analytics

#### 6A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/payments/{outlet_id}/`
- **Query Params:** `start_date`, `end_date`

##### Response:
```json
{
  "overview_stats": {
    "total_collected": 145250.0,
    "total_refunded": 1200.0,
    "net_cash_flow": 144050.0
  },
  "graphs": {
    "revenue_by_mode": [
      { "name": "upi", "value": 105250.0 },
      { "name": "cash", "value": 38000.0 },
      { "name": "coupon", "value": 2000.0 }
    ]
  },
  "table_data": [ ... ]
}
```

---

#### 6B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/payments/{outlet_id}/tabular/`
- **Query Params:** `start_date`, `end_date`, `search` (Search order number or transaction ID), `payment_mode` (`upi`, `cash`, `coupon`)

##### Response:
```json
{
  "report_type": "Payment & Cash Flow Tabular Dump",
  "outlet_id": 1,
  "start_date": "2026-08-25",
  "end_date": "2026-09-24",
  "summary": {
    "total_records": 642,
    "total_collected": 145250.0
  },
  "data": [
    {
      "payment_id": 501,
      "order_number": "ORD-20260924-008",
      "date": "2026-09-24 19:46:02",
      "payment_mode": "UPI",
      "amount": 540.0,
      "transaction_id": "UPI-TXN-984321245",
      "order_status": "settled"
    }
  ]
}
```

---

### Module 7: Expense & Profitability Report

#### 7A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/expenses/{outlet_id}/`
- **Query Params:** `start_date`, `end_date`

##### Response:
```json
{
  "overview_stats": {
    "total_revenue": 145250.0,
    "total_expenses": 32400.0,
    "net_profit": 112850.0
  },
  "graphs": {
    "daily_expenses": [
      { "date": "2026-09-01", "expense": 1200.0 },
      { "date": "2026-09-02", "expense": 850.0 }
    ]
  },
  "table_data": [ ... ]
}
```

---

#### 7B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/expenses/{outlet_id}/tabular/`
- **Query Params:** `start_date`, `end_date`, `search` (Search title or description)

##### Response:
```json
{
  "report_type": "Expense & Profitability Tabular Dump",
  "outlet_id": 1,
  "start_date": "2026-08-25",
  "end_date": "2026-09-24",
  "summary": {
    "total_records": 15,
    "total_expense_amount": 32400.0
  },
  "data": [
    {
      "expense_id": 34,
      "title": "Milk and Dairy Supplies",
      "description": "50L Milk and Amul Butter for Chai and Bun Maska",
      "amount": 3400.0,
      "expense_date": "2026-09-24 09:00:00",
      "created_at": "2026-09-24 09:15:30"
    }
  ]
}
```

---

### Module 8: Staff & Shift Performance Report

#### 8A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/staff/{outlet_id}/`
- **Query Params:** None (Calculates based on company/outlet employees)

##### Response:
```json
{
  "overview_stats": {
    "total_staff": 8,
    "active_staff": 7,
    "top_performer": "bliss_counter",
    "avg_orders_per_staff": 0
  },
  "graphs": {
    "role_distribution": [
      { "name": "waiter", "value": 4 },
      { "name": "pos_staff", "value": 2 },
      { "name": "manager", "value": 1 },
      { "name": "store_admin", "value": 1 }
    ]
  },
  "table_data": [ ... ]
}
```

---

#### 8B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/staff/{outlet_id}/tabular/`
- **Query Params:** `search` (Search name, employee code, email, phone), `role` (`manager`, `store_admin`, `pos_staff`, `waiter`)

##### Response:
```json
{
  "report_type": "Staff & Shift Performance Tabular Dump",
  "outlet_id": 1,
  "summary": {
    "total_records": 8,
    "active_staff": 7
  },
  "data": [
    {
      "employee_id": 12,
      "employee_code": "EMP-001",
      "first_name": "Arun",
      "last_name": "Kumar",
      "full_name": "Arun Kumar",
      "email": "arun@blisscafe.com",
      "phone_number": "9999999902",
      "role": "pos_staff",
      "role_display": "POS Staff",
      "is_active": true
    }
  ]
}
```

---

### Module 9: Inventory & Stockout Impact Report

#### 9A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/inventory/{outlet_id}/`
- **Query Params:** None

##### Response:
```json
{
  "overview_stats": {
    "active_stockouts": 2,
    "est_revenue_lost": 0
  },
  "graphs": {
    "stockouts": []
  },
  "table_data": [
    {
      "product_name": "Egg puff",
      "price": 30.0
    }
  ]
}
```

---

#### 9B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/inventory/{outlet_id}/tabular/`
- **Query Params:**
  - `search` (Search product or variant name)
  - `category` (Filter by category name)
  - `stock_status` (`stock_out`, `in_stock`, `all`)

##### Response:
```json
{
  "report_type": "Inventory & Stockout Impact Tabular Dump",
  "outlet_id": 1,
  "summary": {
    "total_records": 24,
    "stock_out_items": 2
  },
  "data": [
    {
      "product_id": 15,
      "item_type": "Product",
      "name": "Egg puff",
      "category": "Snacks",
      "price": 30.0,
      "is_veg": false,
      "is_stock_out": true
    },
    {
      "product_id": 8,
      "item_type": "Variant",
      "name": "Irani Chai - Full",
      "category": "Beverages",
      "price": 25.0,
      "is_veg": true,
      "is_stock_out": false
    }
  ]
}
```

---

### Module 10: Discount & Coupon Impact Report

#### 10A. Analytics & Charts
- **Endpoint:** `GET /v1/panel/api/reports/discounts/{outlet_id}/`
- **Query Params:** `start_date`, `end_date`

##### Response:
```json
{
  "overview_stats": {
    "total_coupon_uses": 42,
    "total_discount_given": 2100.0
  },
  "graphs": {
    "coupon_trend": []
  },
  "table_data": [ ... ]
}
```

---

#### 10B. Full Tabular Data Dump
- **Endpoint:** `GET /v1/panel/api/reports/discounts/{outlet_id}/tabular/`
- **Query Params:** `start_date`, `end_date`, `search` (Search order number or coupon reference)

##### Response:
```json
{
  "report_type": "Discount & Coupon Impact Tabular Dump",
  "outlet_id": 1,
  "start_date": "2026-08-25",
  "end_date": "2026-09-24",
  "summary": {
    "total_records": 42,
    "total_discount_given": 2100.0
  },
  "data": [
    {
      "id": 18,
      "order_number": "ORD-20260924-003",
      "date": "2026-09-24 13:10:00",
      "discount_type": "Coupon",
      "coupon_code_or_ref": "WELCOME50",
      "discount_amount": 50.0,
      "order_total": 300.0
    }
  ]
}
```

---

## 4. Frontend Integration Snippets (JavaScript / TypeScript)

### 4.1 Axios API Client Setup
Create `src/api/reportsApi.js`:

```javascript
import axios from 'axios';

const api = axios.create({
  baseURL: process.env.REACT_APP_API_BASE_URL || 'https://dev.mantrapos.cloud/v1/panel/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach Auth Token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const ReportsAPI = {
  // 1. Sales
  getSalesReport: (outletId, params) => api.get(`/reports/sales/${outletId}/`, { params }),
  getSalesTabular: (outletId, params) => api.get(`/reports/sales/${outletId}/tabular/`, { params }),

  // 2. Menu
  getMenuReport: (outletId, params) => api.get(`/reports/menu/${outletId}/`, { params }),
  getMenuTabular: (outletId, params) => api.get(`/reports/menu/${outletId}/tabular/`, { params }),

  // 3. Kitchen
  getKitchenReport: (outletId, params) => api.get(`/reports/kitchen/${outletId}/`, { params }),
  getKitchenTabular: (outletId, params) => api.get(`/reports/kitchen/${outletId}/tabular/`, { params }),

  // 4. Tables
  getTablesReport: (outletId, params) => api.get(`/reports/tables/${outletId}/`, { params }),
  getTablesTabular: (outletId, params) => api.get(`/reports/tables/${outletId}/tabular/`, { params }),

  // 5. Customers
  getCustomersReport: (outletId, params) => api.get(`/reports/customers/${outletId}/`, { params }),
  getCustomersTabular: (outletId, params) => api.get(`/reports/customers/${outletId}/tabular/`, { params }),

  // 6. Payments
  getPaymentsReport: (outletId, params) => api.get(`/reports/payments/${outletId}/`, { params }),
  getPaymentsTabular: (outletId, params) => api.get(`/reports/payments/${outletId}/tabular/`, { params }),

  // 7. Expenses
  getExpensesReport: (outletId, params) => api.get(`/reports/expenses/${outletId}/`, { params }),
  getExpensesTabular: (outletId, params) => api.get(`/reports/expenses/${outletId}/tabular/`, { params }),

  // 8. Staff
  getStaffReport: (outletId, params) => api.get(`/reports/staff/${outletId}/`, { params }),
  getStaffTabular: (outletId, params) => api.get(`/reports/staff/${outletId}/tabular/`, { params }),

  // 9. Inventory
  getInventoryReport: (outletId, params) => api.get(`/reports/inventory/${outletId}/`, { params }),
  getInventoryTabular: (outletId, params) => api.get(`/reports/inventory/${outletId}/tabular/`, { params }),

  // 10. Discounts
  getDiscountsReport: (outletId, params) => api.get(`/reports/discounts/${outletId}/`, { params }),
  getDiscountsTabular: (outletId, params) => api.get(`/reports/discounts/${outletId}/tabular/`, { params }),
};

export default api;
```

---

### 4.2 Universal CSV / Excel Export Helper
Frontend teams can plug this utility directly into any "Export to CSV" button:

```javascript
/**
 * Export JSON array to a downloadable CSV file
 * @param {Array<Object>} data - The rows array from response.data.data
 * @param {string} filename - Desired download file name
 */
export function exportToCSV(data, filename = 'report.csv') {
  if (!data || !data.length) {
    alert('No data available to export');
    return;
  }

  const headers = Object.keys(data[0]);
  const csvRows = [];

  // Header row
  csvRows.push(headers.join(','));

  // Data rows
  for (const row of data) {
    const values = headers.map((header) => {
      let val = row[header];
      if (val === null || val === undefined) val = '';
      if (typeof val === 'object') val = JSON.stringify(val);
      const escaped = ('' + val).replace(/"/g, '""');
      return `"${escaped}"`;
    });
    csvRows.push(values.join(','));
  }

  const csvString = csvRows.join('\n');
  const blob = new Blob([csvString], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.setAttribute('href', url);
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}
```

---

### 4.3 React Component Example: Sales & Revenue Page
```jsx
import React, { useState, useEffect } from 'react';
import { ReportsAPI } from './api/reportsApi';
import { exportToCSV } from './utils/export';

export default function SalesReportView({ outletId }) {
  const [dateRange, setDateRange] = useState({
    start_date: '2026-09-01',
    end_date: '2026-09-24',
  });
  const [analytics, setAnalytics] = useState(null);
  const [tabularData, setTabularData] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  const fetchReports = async () => {
    setLoading(true);
    try {
      // 1. Fetch Analytics for KPI Cards & Graphs
      const resAnalytics = await ReportsAPI.getSalesReport(outletId, dateRange);
      setAnalytics(resAnalytics.data);

      // 2. Fetch Tabular Data for Table & Export
      const resTabular = await ReportsAPI.getSalesTabular(outletId, {
        ...dateRange,
        search,
      });
      setTabularData(resTabular.data.data);
    } catch (err) {
      console.error('Failed to load sales report', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports();
  }, [dateRange, search]);

  return (
    <div className="p-6 space-y-6">
      {/* Date Pickers & Search */}
      <div className="flex gap-4 items-center">
        <input
          type="date"
          value={dateRange.start_date}
          onChange={(e) => setDateRange({ ...dateRange, start_date: e.target.value })}
        />
        <input
          type="date"
          value={dateRange.end_date}
          onChange={(e) => setDateRange({ ...dateRange, end_date: e.target.value })}
        />
        <input
          type="text"
          placeholder="Search Order Number / Mode..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <button
          className="bg-blue-600 text-white px-4 py-2 rounded"
          onClick={() => exportToCSV(tabularData, `Sales_Report_${dateRange.start_date}_to_${dateRange.end_date}.csv`)}
        >
          Export CSV
        </button>
      </div>

      {/* KPI Cards */}
      {analytics && (
        <div className="grid grid-cols-4 gap-4">
          <div className="p-4 bg-white shadow rounded">
            <p className="text-gray-500">Total Revenue</p>
            <h3 className="text-2xl font-bold">₹{analytics.overview_stats.total_revenue.toLocaleString()}</h3>
          </div>
          <div className="p-4 bg-white shadow rounded">
            <p className="text-gray-500">Total Orders</p>
            <h3 className="text-2xl font-bold">{analytics.overview_stats.total_orders}</h3>
          </div>
          <div className="p-4 bg-white shadow rounded">
            <p className="text-gray-500">Avg Order Value</p>
            <h3 className="text-2xl font-bold">₹{analytics.overview_stats.avg_order_value}</h3>
          </div>
          <div className="p-4 bg-white shadow rounded">
            <p className="text-gray-500">GST Collected</p>
            <h3 className="text-2xl font-bold">₹{analytics.overview_stats.total_gst}</h3>
          </div>
        </div>
      )}

      {/* Table Section */}
      <div className="bg-white rounded shadow p-4">
        <h4 className="font-semibold mb-3">Order Transactions</h4>
        <table className="w-full text-left border">
          <thead>
            <tr className="bg-gray-100 border-b">
              <th className="p-2">Order #</th>
              <th className="p-2">Date</th>
              <th className="p-2">Type</th>
              <th className="p-2">Table</th>
              <th className="p-2">Mode</th>
              <th className="p-2">Total</th>
              <th className="p-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {tabularData.map((row) => (
              <tr key={row.id} className="border-b hover:bg-gray-50">
                <td className="p-2 font-medium">{row.order_number}</td>
                <td className="p-2">{row.order_date}</td>
                <td className="p-2">{row.order_type}</td>
                <td className="p-2">{row.table_number}</td>
                <td className="p-2 uppercase">{row.payment_mode}</td>
                <td className="p-2 font-semibold">₹{row.total_price}</td>
                <td className="p-2">
                  <span className={`px-2 py-1 text-xs rounded ${row.status === 'settled' ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'}`}>
                    {row.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
```

---

## 5. HTTP Error Handling & Status Codes

| Status Code | Meaning | What Frontend Should Do |
|---|---|---|
| **`200 OK`** | Success | Parse JSON and render widgets/table. |
| **`400 Bad Request`** | Invalid date format or parameter | Ensure `start_date` and `end_date` are formatted as `YYYY-MM-DD`. |
| **`401 Unauthorized`** | Missing or expired token | Redirect user to the login screen. |
| **`404 Not Found`** | Outlet ID does not exist | Verify that the currently selected outlet ID is valid. |
| **`500 Internal Server Error`** | Server error | Show a friendly retry alert ("Unable to generate report at this moment"). |

---

## 6. Summary Checklist for Frontend Team

- [ ] Set `baseURL` to `https://dev.mantrapos.cloud/v1/panel/api/`.
- [ ] Connect the Date Range Picker to `start_date` and `end_date` in `YYYY-MM-DD` format.
- [ ] Use `/reports/<module>/{outlet_id}/` to feed:
  - KPI Stat Cards (`overview_stats`)
  - Line/Bar/Pie Charts (`graphs`)
- [ ] Use `/reports/<module>/{outlet_id}/tabular/` to feed:
  - Searchable, filterable DataTables (`data`)
  - Total records & sum totals (`summary`)
  - One-click CSV/Excel Export buttons (`data`)
- [ ] Remember that debouncing search inputs (300ms) will optimize API performance.
