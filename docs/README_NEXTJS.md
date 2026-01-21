# Comic Flow API - Next.js Quick Start (Jan 2026)

This guide provides the minimal code needed to integrate the Comic Flow API into a Next.js / React application.

## 📦 Authentication (JWT)
The API uses **Stateless JWT**. In Next.js, you can manage this via `HttpOnly` cookies or local state.

```javascript
// Example helper for fetch
const authFetch = (url, options = {}) => {
  const token = localStorage.getItem('token');
  return fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`
    }
  });
};
```

---

## 🚀 1. Project Initialization
**Step**: Send a concept to start.
**Endpoint**: `POST /api/v1/project`
*Note: user_id is NOT required in the body!*

```javascript
const createProject = async (concept) => {
  const res = await authFetch(`/api/v1/project`, {
    method: 'POST',
    body: JSON.stringify({ concept })
  });
  return await res.json(); // { project_id: "..." }
};
```

---

## 🎭 2. Character Generation (Async Background)
Character generation handles parallel asset creation and asynchronous credit deduction.

**Step 1: Extract**
```javascript
await authFetch(`/api/v1/characters/extract/${projectId}`, { method: 'POST' });
```

**Step 2: Start Generation**
```javascript
await authFetch(`/api/v1/characters/generate/${projectId}`, { method: 'POST' });
// This triggers background workers. Deductions happen as each character completes.
```

---

## 🖼️ 3. Panel Generation (Success-Only)
Generate the entire comic script into images.

```javascript
const triggerPanels = async (projectId) => {
  const res = await authFetch(`/api/v1/panels/generate/${projectId}`, {
    method: 'POST'
  });
  // Returns immediately. Frontend should check /project status for completion.
};
```

**Credit Logic**:
- **Cost**: 1000 per panel image.
- **Pay on Success**: If a generation fails, the user is NOT charged.

---

## 💰 4. Credit Balance
Display the user's current credit balance.

```javascript
const getBalance = async () => {
  const res = await authFetch(`/api/v1/credits/balance`);
  return await res.json(); // { credits: 5000, user_id: "..." }
};
```

---

## 🚨 Error Handling (402 & 429)
- **402 Payment Required**: User has insufficient credits. Response includes `required` and `available`.
- **429 Too Many Requests**: Rate limit hit (5-10 per minute for AI and 60 for API).

---
**Last Updated**: Jan 21, 2026
