# Frontend Credit API Integration Guide

## ⚠️ Critical Issue Found

The frontend is currently calling the **PMT Credit Service directly**, which is causing authentication failures.

### Current (Incorrect) Architecture
```
Frontend App → pmt.xelta.ai (Direct Call) ❌
```

**Problem:** The frontend sends a JWT token, but PMT expects an `internal-service-key` header that only backend services can provide.

**Result:** PMT logs show `verifyInternalService undefined` and returns 403 Forbidden.

---

## ✅ Correct Architecture

```
Frontend App → Comic Flow Backend → PMT Credit Service
```

**How it works:**
1. Frontend sends JWT to Comic Flow
2. Comic Flow verifies JWT
3. Comic Flow adds `internal-service-key` header
4. Comic Flow forwards request to PMT
5. PMT verifies internal key and returns data
6. Comic Flow returns data to Frontend

---

## 🔧 Required Frontend Changes

### ❌ **STOP using these URLs:**
```
https://pmt.xelta.ai/api/users/credits
https://pmt.xelta.ai/api/users/subscription
```

### ✅ **START using Comic Flow endpoints:**
```
https://your-comicflow-api.com/api/v1/credits
```

---

## 📋 API Endpoints

### Get User Credits
**Endpoint:** `GET /api/v1/credits`

**Headers:**
```http
Authorization: Bearer <your_jwt_token>
```

**Response:**
```json
{
  "success": true,
  "balance": 520,
  "user_id": "abc123..."
}
```

---

## 🔐 Authentication Flow

1. **Frontend**: Include JWT in `Authorization` header
   ```javascript
   const response = await fetch('https://comicflow-api/api/v1/credits', {
     headers: {
       'Authorization': `Bearer ${userToken}`
     }
   });
   ```

2. **Comic Flow Backend**: 
   - Verifies JWT
   - Extracts user ID
   - Calls PMT with `internal-service-key`
   - Returns credit balance

3. **Frontend**: Receives credit balance

---

## 📝 Summary

**Action Required:**
- Update frontend code to call **Comic Flow API** instead of PMT directly
- Ensure JWT token is sent in `Authorization: Bearer <token>` header
- Remove any direct references to `pmt.xelta.ai` in frontend code

**Why:**
- PMT is an **internal service** that requires service-to-service authentication
- Only backend services can authenticate with PMT
- Frontend should never call internal services directly

---

## 🆘 Support

If you encounter issues after making these changes, please provide:
- The exact API endpoint you're calling
- The headers being sent
- The response status and body

**Contact:** Backend Team
