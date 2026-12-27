# KOT App Frontend Integration Guide (WebSocket Login Flow)

This document outlines the exact sequence of events, API endpoints, and WebSocket connections the frontend team must implement to support the new secure QR-based login flow for the Kitchen Order Ticket (KOT) App.

---

## The Core Flow

Instead of typing a username and password directly into the KOT Tablet, the login process has been shifted to a secure WebSocket handshake using a mobile phone.

### Step 1: Generate Device ID & QR Code (On the Tablet)

When the KOT tablet app boots up and is logged out, it must:
1. Generate a unique `device_id` (e.g., `tablet-uuid-1234`).
2. Generate a URL that the manager will scan: `https://<frontend-domain>/login?device_id=tablet-uuid-1234`
3. Display this URL as a **QR Code** on the screen.

### Step 2: Open WebSocket Connection (On the Tablet)

At the exact same time the QR code is displayed, the tablet must connect to the backend WebSocket channel and listen for events.

**WebSocket URL:** 
`ws://dev.mantrapos.cloud/ws/kot/login/<device_id>/`

```javascript
// Example Tablet WebSocket Implementation
const deviceId = "tablet-uuid-1234";
const socket = new WebSocket(`ws://dev.mantrapos.cloud/ws/kot/login/${deviceId}/`);

socket.onmessage = (event) => {
    const data = JSON.parse(event.data);
    
    if (data.status === "success") {
        // The manager successfully logged in via their phone!
        // Move to Step 4.
        fetchFullKotStatus(deviceId); 
    } else if (data.status === "error") {
        // Display the error on the tablet screen (e.g. "Device already registered" or "Plan expired")
        alert(data.message);
    }
};
```

### Step 3: Mobile Phone Login (Manager Action)

The manager scans the QR code on the tablet, opening the web browser on their phone to `https://<frontend-domain>/login?device_id=tablet-uuid-1234`.

When they fill out their email/phone and password, the phone makes a standard HTTP POST request to the backend:

**Endpoint:** `POST /api/kot/login/`

**Request Body:**
```json
{
    "username": "manager@mantrapos.com",
    "password": "securepassword123",
    "device_id": "tablet-uuid-1234"
}
```

The backend automatically verifies:
1. Credentials are correct.
2. The user has an active plan that supports KOT (`has_kot === true`).
3. The user does not already have another device registered.

If successful, the backend automatically sends the `{"status": "success"}` message to the tablet's WebSocket.

### Step 4: Fetch Final Details (On the Tablet)

Once the tablet's WebSocket receives the `"success"` message, the tablet is officially authorized. However, it still needs the API token and outlet details.

The tablet must immediately make an HTTP GET request to the Status endpoint:

**Endpoint:** `GET /api/kot/status/?device_id=tablet-uuid-1234`
*(No Authorization header required for this specific request)*

**Success Response (200 OK):**
```json
{
    "error": false,
    "device_id": "tablet-uuid-1234",
    "is_logged_in": true,
    "is_active": true,
    "token": "9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b",
    "employee": {
        "id": 1,
        "name": "John Doe",
        // ...
    },
    "outlets": [
        {
            "id": 5,
            "name": "Main Kitchen",
            // ...
        }
    ],
    "plan": {
        "plan_name": "Premium",
        "has_kot": true,
        "valid_till": "2026-12-31"
    }
}
```

**Final Action:**
The tablet must extract the `token` from this response, save it to local storage (`localStorage.setItem('token', response.token)`), and redirect to the Kitchen Display dashboard. All subsequent API calls made by the tablet must include this raw token in the `Authorization` header.
