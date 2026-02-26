# Team Image Upload - S3 Integration

## Overview
The teams module now supports high-performance S3 image uploads with CloudFront CDN delivery for optimal performance.

## Features

### ✅ Optimized Performance
- **WebP Support**: Supports WebP format for up to 30% smaller file sizes
- **CloudFront CDN**: Images served through CloudFront for global low-latency delivery
- **Automatic URL Generation**: Public URLs automatically generated in API responses
- **File Size Limit**: 3MB maximum (optimized for web performance)

### ✅ Supported Formats
- JPEG (image/jpeg)
- PNG (image/png)
- WebP (image/webp) - **Recommended for best performance**

## API Endpoints

### 1. Upload Team Member Image
**Endpoint**: `POST /teams/admin/{team_id}/upload-image`

**Authentication**: Admin role required

**Request**:
```
Content-Type: multipart/form-data

file: [image file]
```

**Response**:
```json
{
  "message": "Image uploaded successfully",
  "object_key": "uploads/teams/{team_id}/images/{timestamp}.webp",
  "public_url": "https://your-cloudfront-url.cloudfront.net/uploads/teams/{team_id}/images/{timestamp}.webp",
  "team_member": {
    "id": "uuid",
    "name": "John Doe",
    "position": "CTO",
    "image_path": "uploads/teams/{team_id}/images/{timestamp}.webp"
  }
}
```

### 2. Get Team Members (with images)
**Endpoint**: `GET /teams/`

**Response**:
```json
{
  "Technical Team": [
    {
      "id": "uuid",
      "name": "John Doe",
      "position": "CTO",
      "section": "Technical Team",
      "linkedin_url": "https://linkedin.com/in/johndoe",
      "image_path": "uploads/teams/{team_id}/images/{timestamp}.webp",
      "public_image_url": "https://your-cloudfront-url.cloudfront.net/uploads/teams/{team_id}/images/{timestamp}.webp"
    }
  ]
}
```

### 3. Alternative: Use Generic Upload Endpoint
**Endpoint**: `POST /images/presign`

**Request**:
```
Content-Type: multipart/form-data

file: [image file]
upload_type: team_image
entity_id: {team_id}
```

## Usage Examples

### Using cURL
```bash
# Upload team member image
curl -X POST "http://localhost:8000/teams/admin/{team_id}/upload-image" \
  -H "Authorization: Bearer {admin_token}" \
  -F "file=@team-member-photo.webp"
```

### Using Python (requests)
```python
import requests

# Upload team member image
url = f"http://localhost:8000/teams/admin/{team_id}/upload-image"
headers = {"Authorization": f"Bearer {admin_token}"}
files = {"file": open("team-member-photo.webp", "rb")}

response = requests.post(url, headers=headers, files=files)
print(response.json())
```

### Using JavaScript (fetch)
```javascript
// Upload team member image
const formData = new FormData();
formData.append('file', fileInput.files[0]);

const response = await fetch(`/teams/admin/${teamId}/upload-image`, {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${adminToken}`
  },
  body: formData
});

const result = await response.json();
console.log(result.public_url);
```

## Performance Optimizations

### 1. Use WebP Format
WebP provides superior compression compared to JPEG/PNG:
- **30-50% smaller** file sizes
- **Faster loading** times
- **Better user experience**

### 2. CloudFront CDN
All images are automatically served through CloudFront:
- **Global edge locations** for low latency
- **Automatic caching** for faster subsequent loads
- **HTTPS by default** for security

### 3. Optimized File Size Limit
3MB maximum ensures:
- Fast upload times
- Reasonable storage costs
- Good enough quality for profile images

## Best Practices

### Image Preparation
1. **Resize before upload**: Recommended dimensions: 400x400px or 800x800px
2. **Use WebP format**: Convert images to WebP for best performance
3. **Optimize quality**: 80-85% quality is usually sufficient

### Frontend Integration
```javascript
// Example: Display team member image with fallback
function getTeamImageUrl(teamMember) {
  return teamMember.public_image_url || '/default-avatar.png';
}

// Example: Lazy loading for better performance
<img 
  src={teamMember.public_image_url} 
  alt={teamMember.name}
  loading="lazy"
  width="400"
  height="400"
/>
```

## Database Schema

The `teams` table includes:
```sql
image_path VARCHAR(500) NULL  -- S3 object key
```

The API response automatically includes:
- `image_path`: S3 object key (for internal use)
- `public_image_url`: Full CloudFront URL (for frontend display)

## Error Handling

### Common Errors
1. **Invalid file type**: Only JPEG, PNG, and WebP are supported
2. **File too large**: Maximum 3MB
3. **Team member not found**: Invalid team_id
4. **Unauthorized**: Admin role required

### Example Error Response
```json
{
  "detail": "Invalid file type 'image/gif'. Allowed: ['image/jpeg', 'image/png', 'image/webp']"
}
```

## Testing

### Test Image Upload
1. Create a team member
2. Upload an image using the endpoint
3. Verify the `public_image_url` is accessible
4. Check the image displays correctly in your frontend

### Verify Upload
```bash
# Get team members and check image URLs
curl -X GET "http://localhost:8000/teams/"
```

## Security

- **Admin-only**: Only admins can upload team images
- **File validation**: MIME type and size validation
- **S3 bucket**: Private bucket with CloudFront OAC
- **Presigned URLs**: Temporary, secure upload URLs

## Migration Notes

If you have existing team members without images:
1. Images are optional (nullable field)
2. `public_image_url` returns `null` if no image
3. Frontend should handle missing images gracefully

## Performance Metrics

Expected performance:
- **Upload time**: 1-3 seconds (depending on file size and network)
- **First load**: 200-500ms (CloudFront cache miss)
- **Subsequent loads**: 50-100ms (CloudFront cache hit)
- **Global latency**: <100ms from CloudFront edge locations
