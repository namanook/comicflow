# Comic Flow - Next.js Integration Guide

This document provides a comprehensive guide for integrating the **Comic Flow API** with a Next.js frontend. It covers authentication, API flows, credit management, and real-time streaming (SSE).

---

## 🔒 1. Authentication

The API uses stateless **JWT Authentication**. You must provide a valid token in every request.

### Supported Methods:
1.  **Header**: `Authorization: Bearer <YOUR_JWT_TOKEN>`
2.  **Header**: `X-Session-Token: <YOUR_JWT_TOKEN>`
3.  **Cookie**: A cookie named `token` containing the JWT.

### Next.js Client Implementation Example:
```typescript
const fetchWithAuth = async (url: string, options: any = {}) => {
  const token = localStorage.getItem('token'); // or from cookies
  return fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      'Authorization': `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
  });
};
```

---

## 💰 2. Credit Flow & Costs

The API has a built-in credit system. Credits are checked **before** generation and deducted **after** success.

### Current Costs:
- **Story Generation**: 40 Credits
- **Script Generation**: 40 Credits
- **Image Generation** (Character/Panel): 1000 Credits per image

### Check Balance API:
- **Endpoint**: `GET /api/v1/credits/balance`
- **Response**:
```json
{
  "credits": 50000,
  "user_id": "user_123",
  "costs": {
    "story": 40,
    "script": 40,
    "character_image": 1000,
    "panel_image": 1000
  }
}
```

---

## 🌊 3. Core API Flow (Step-by-Step)

### Step 1: Create Project
Initialize a new comic project with a concept.
- **Endpoint**: `POST /api/v1/project`
- **Payload**: `{"concept": "A tech-noir story about a detective robot."}`
- **Response**: `{"project_id": "697daeff..."}`

### Step 2: Generate Story (Streaming)
The story is expanded from the concept in real-time.
- **Endpoint**: `GET /api/v1/stream/story/generate/{project_id}`
- **Method**: SSE (Server-Sent Events)
- **Events**:
    - `chunk`: Contains a text fragment.
    - `complete`: Returns the full story text.
- **Next.js Hook Example**:
```typescript
const [story, setStory] = useState("");
const eventSource = new EventSource(`${API_URL}/api/v1/stream/story/generate/${projectId}?token=${token}`);

eventSource.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.type === 'chunk') setStory(prev => prev + data.data);
  if (data.type === 'complete') eventSource.close();
};
```

### Step 3: Approve Story
Lock the story to enable script generation.
- **Endpoint**: `POST /api/v1/story/approve/{project_id}`
- **Response**: `{"approved": true}`

### Step 4: Generate Script (Streaming)
AI breaks the story into exactly 8 panels (for standard stories).
- **Endpoint**: `GET /api/v1/stream/script/generate/{project_id}`
- **Method**: SSE
- **Events**:
    - `chunk`: Progress text or JSON partials.
    - `complete`: `{"panels": [...], "min_panels": 8}`

### Step 5: Approve Script
- **Endpoint**: `POST /api/v1/script/approve/{project_id}`
- **Response**: `{"approved": true}`

### Step 6: Generate Characters (Streaming)
Generates high-quality character sheets from the script.
- **Endpoint**: `GET /api/v1/stream/characters/generate/{project_id}`
- **Method**: SSE
- **Output**: Returns character IDs, names, and `image_url`.

### Step 7: Generate Comic Panels (Streaming)
Generates the actual comic art for each script panel.
- **Endpoint**: `GET /api/v1/stream/panels/generate/{project_id}`
- **Method**: SSE
- **Output**: Returns `panel_id`, `image_url` (R2), and `thumb_url`.

### Step 8: Generate PDF (Async)
Stitches everything into a final PDF.
- **Endpoint**: `POST /api/v1/pdf/generate-async/{project_id}`
- **Response**: `{"status": "generating", "message": "..."}`
- **Check Status**: `GET /api/v1/pdf/status/{project_id}`
- **Final Result**: `{"pdf_url": "https://media.xelta.ai/uploads/...", "status": "ready"}`

---

## 🖼️ 4. Image Presentation & Padding

When rendering panels in the PDF or UI, the system ensures **"Visible Whole"** logic:
- Images are **centered** within cells.
- **20px Padding** is applied globally.
- Subtle **Clean Borders** (light grey) are drawn around images.

---

## 🛠️ 5. Handling Server-Sent Events (SSE) in Next.js

Since SSE doesn't natively support headers like `Authorization`, you should pass the token as a query parameter or ensure the token is in a **Cookie**.

**Recommendation**: Use a library like `fetch-event-source` if you need complex headers, or stick to Cookies for easier `EventSource` integration.

---

## 📂 6. Media Hosting (R2)

- **Images/PDFs** are hosted on Cloudflare R2.
- **Public URL**: `https://media.xelta.ai/uploads/{date}/{filename}`
- **Internal Fetching**: The backend uses Direct R2 Access for PDF generation to bypass 403 Forbidden errors.

---

## 🏮 7. Common Payload Examples

### Panel Object:
```json
{
  "panel_id": "panel_01",
  "image_url": "https://media.xelta.ai/uploads/2026-02-06/output/panel_01.png",
  "thumb_url": "https://media.xelta.ai/uploads/2026-02-06/thumbnails/panel_01_thumb.png",
  "characters": ["Bot Detective", "Mayor X"]
}
```

### Async PDF Status:
```json
{
  "pdf_status": "generating",
  "pdf_url": null,
  "pages_complete": 2,
  "total_pages": 3,
  "project_id": "697daeff..."
}
```

---

## ⚠️ 8. Error Codes

- `401 Unauthorized`: Token missing or expired.
- `402 Payment Required`: Insufficient credits for the requested operation.
- `404 Not Found`: Project or Resource does not exist.
- `429 Too Many Requests`: Rate limit exceeded (typically 5/min for generation).
- `500 Internal Server Error`: AI engine or storage error.

---

## 🗃️ 9. Project Schema (State Management)

The `GET /api/v1/project/{id}` endpoint returns the full state of the comic. This is useful for resuming work or rendering the dashboard.

### Example Response:
```json
{
  "_id": "697daeff...",
  "user_id": "user_123",
  "concept": "A tech-noir story...",
  "status": "panels_ready",
  "story": "In the neon-drenched streets...",
  "story_approved": true,
  "script": [
    {
      "panel_id": "panel_01",
      "description": "Detective Bot in a rainy alley.",
      "dialogue": "Narrator: Heavy rain...",
      "characters": ["Bot"]
    }
  ],
  "script_approved": true,
  "characters": [
    {
      "character_id": "Bot",
      "image_url": "...",
      "status": "complete"
    }
  ],
  "panels": [
    {
      "panel_id": "panel_01",
      "image_url": "...",
      "status": "complete"
    }
  ],
  "pdf_url": "...",
  "pdf_status": "ready"
}
```

---

**Antigravity Design Team**
*Building the future of AI Comics.*
