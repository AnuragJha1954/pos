# Frontend Integration Guide: AI Menu Import

This guide outlines how to integrate the new AI-powered Menu Import feature. This endpoint allows a user to upload a photo of a physical menu, and the AI will automatically extract the categories, items, prices, and variants, saving them directly to the database.

---

## Endpoint Details

**POST** `/api/menu_import/upload/<outlet_id>/`

### Headers Required
- `Authorization`: `Token <your_auth_token>` (Or raw token if that is your global configuration).
- `Content-Type`: `multipart/form-data` (Do not set this manually if using `FormData` in JS/Axios; let the browser set it automatically with the boundary).

### Body (FormData)
You must send the image as a standard file upload field named `image`.

| Key | Type | Description |
| :--- | :--- | :--- |
| `image` | File (Blob/File) | The image of the menu (JPEG, PNG, etc.) |

---

## JavaScript / Axios Example

```javascript
// 1. Get the file from your file input element
const fileInput = document.getElementById('menuImageInput');
const file = fileInput.files[0];

// 2. Create FormData
const formData = new FormData();
formData.append('image', file);

// 3. Make the Request
const outletId = 123; // Replace with active outlet ID
const token = 'YOUR_USER_TOKEN';

axios.post(`https://dev.mantrapos.cloud/api/menu_import/upload/${outletId}/`, formData, {
    headers: {
        'Authorization': `Token ${token}`,
        // Axios will automatically set Content-Type to multipart/form-data
    }
})
.then(response => {
    console.log("Success!", response.data);
    alert(`Imported ${response.data.stats.products_imported} products!`);
})
.catch(error => {
    console.error("Error importing menu:", error.response.data);
    alert(error.response.data.message || "Something went wrong.");
});
```

---

## Expected Responses

### ✅ 200 OK (Success)
The AI successfully parsed the menu and saved everything to the database.
```json
{
    "error": false,
    "message": "Menu imported successfully using Google Gemini.",
    "stats": {
        "categories_imported": 3,
        "products_imported": 15,
        "variants_imported": 4
    }
}
```

### ❌ 400 Bad Request
You forgot to attach the image in the `FormData`.
```json
{
    "error": true,
    "message": "No image file provided."
}
```

### ❌ 403 Forbidden
The logged-in user does not have permission to modify this specific `outlet_id`, or their billing plan is expired.
```json
{
    "error": true,
    "message": "You do not have access to this outlet."
}
```

### ❌ 500 Internal Server Error
The Google AI failed to process the image, or the image was unreadable.
```json
{
    "error": true,
    "message": "AI Parsing failed or invalid image format."
}
```

---

## Behavior Notes for the UI Team
1. **Response Time:** Because this uses a Vision AI model, the request may take **5 to 15 seconds** to complete. Please ensure you show a **Loading Spinner** in the UI and disable the submit button so the user doesn't click it twice.
2. **Auto-Assignment:** All imported items are automatically assigned to an "Imported Main Menu". You do not need to make any secondary API calls to link them to a menu.
