# Comic Flow API - Modern Authentication Update (Jan 2026)

## 🚀 Transition to Stateless JWT
We have moved away from legacy session matching to a more robust **Stateless JWT** system. This improves reliability across deployment environments (Docker/K8s) and simplifies frontend implementation.

---

## 🔐 Priority Header Order
The backend now uses a flexible middleware that looks for authentication in the following order:

1.  **Authorization Bearer**: `Authorization: Bearer <jwt_token>` (Standard)
2.  **Raw Authorization**: `Authorization: <jwt_token>` (Ease of use)
3.  **X-Session-Token**: `X-Session-Token: <jwt_token>` (Legacy compatibility)
4.  **Cookies**: Checks for `token`, `accessToken`, `jwt`, or `authToken`. (Seamless for Web)

> **Pro Tip**: Use `Authorization: Bearer <token>` as your default for all new implementations.

---

## 📱 Frontend implementation Examples

### **Flutter (using Dio)**
```dart
// Global interceptor for all requests
dio.interceptors.add(InterceptorsWrapper(
  onRequest: (options, handler) async {
    final token = await storage.read(key: 'jwt_token');
    if (token != null) {
      options.headers['Authorization'] = 'Bearer $token'; // Standard format
    }
    return handler.next(options);
  },
));
```

### **Next.js / TypeScript**
```typescript
const fetchWithAuth = async (url: string, options: RequestInit = {}) => {
  const token = getCookie('token'); // or from global state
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

## ❌ Zero Body User IDs
**CRITICAL**: Do NOT send `user_id` in the request body anymore for endpoints like `/project`.
*   **Old**: `{"user_id": "123", "concept": "..."}`
*   **New**: `{"concept": "..."}`
The system **automatically** extracts the user identity from the token. Sending a manual `user_id` will be ignored or may cause a 400 error.

---

## 💰 External Credit System Sync
The credit system is now fully synchronized with `pmt.xelta.ai`.
- **Success-Only Deduction**: We only charge when an AI asset is successfully created.
- **Background Support**: For long-running tasks (Character/Panel batching), your JWT is passed into a background worker. This ensures that even in heavily parallelized tasks, the credit deduction is authenticated as YOU.
- **Error 402**: If you see this, the user needs more credits. The response will tell you the exact `required` vs `available` amount.

---

**Last Updated**: Jan 21, 2026
**Branch**: `hotfix/comic`
