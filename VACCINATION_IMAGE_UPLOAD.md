# Vaccination Image Upload Documentation

## 🎯 Overview
Vaccination records now support up to **6 images** per record. This allows users to upload multiple pages of a vaccination certificate or multiple angles of medical documents.

---

## 🚀 Presign API Update
The generic presign endpoint has been updated to support multiple file uploads specifically for vaccinations.

### Endpoint
`POST /images/presign`

**Content-Type**: `multipart/form-data`

### Request Parameters
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `files` | binary[] | ✅ Yes | One or more image files (max 6 for vaccinations) |
| `upload_type` | string | ✅ Yes | Must be `vaccination_image` |
| `entity_id` | UUID | ✅ Yes | The ID of the `PetVaccinationRecord` |

### Response (Multiple Files)
If multiple files are sent for `vaccination_image`:

```json
{
  "results": [
    {
      "object_key": "uploads/vaccinations/{record_id}/images/{uuid1}.jpg",
      "public_url": "https://cdn.example.com/uploads/vaccinations/{record_id}/images/{uuid1}.jpg"
    },
    {
      "object_key": "uploads/vaccinations/{record_id}/images/{uuid2}.jpg",
      "public_url": "https://cdn.example.com/uploads/vaccinations/{record_id}/images/{uuid2}.jpg"
    }
  ],
  "summary": "Successfully uploaded 2 files for vaccination_image."
}
```

### Response (Single File)
If only one file is sent, it returns the standard structure:

```json
{
  "object_key": "uploads/vaccinations/{record_id}/images/{uuid}.jpg",
  "upload_payload": { ... },
  "public_url": "https://cdn.example.com/uploads/vaccinations/{record_id}/images/{uuid}.jpg"
}
```

---

## 🛡️ Validation Rules
1. **Quantity**: Maximum 6 images per vaccination record.
2. **Size**: Max 5MB per image.
3. **Formats**: JPEG, PNG, WebP.
4. **Consistency**: For non-vaccination types, only the first file in the list is processed.

---

## 📊 Database Integration
Images are stored in the `pet_vaccination_records` table in a JSON column called `image_paths`.
The API automatically appends new uploads to this list (up to the limit of 6).

---

## 🛠️ Usage Example (Python)

```python
import requests

url = "http://api.pawspal.com/images/presign"
files = [
    ('files', ('vax1.jpg', open('vax1.jpg', 'rb'), 'image/jpeg')),
    ('files', ('vax2.jpg', open('vax2.jpg', 'rb'), 'image/jpeg'))
]
data = {
    'upload_type': 'vaccination_image',
    'entity_id': 'f9e8d7c6-b5a4-3210-fedc-ba0987654321'
}

response = requests.post(url, files=files, data=data)
print(response.json())
```

---

## ✅ Best Practices
- **Upload at once**: Send all 6 images in a single request for the best experience.
- **Progressive Upload**: You can also upload images one by one; the backend will append them until the limit of 6 is reached.
- **Size Optimization**: Prefer WebP format for smaller sizes and faster loading.
