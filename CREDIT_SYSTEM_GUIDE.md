Comic Flow: Credit System & Billing Integration

Hi Suraj , 

I've just finished wrapping up the Dynamic Credit System for the Comic Flow API. This system is designed to be "success-only," meaning we only charge the user when the AI actually delivers a result. It's built to handle our async generation flow without double-charging or losing track of transactions.

Below is the breakdown of how everything works under the hood.

---
1. Pricing & Logic Table

We've moved to a "Pay-Per-Success" model. Credits are checked upfront (Guard), but only deducted once the BytePlus API and S3 upload are both confirmed.

| Feature | Cost | Logic Type |
| :--- | :--- | :--- |
| **Story Generation** | 40 Credits | Instant (On success) |
| **Script Generation** | 40 Credits | Instant (On success) |
| **Character Generation** | 1000 Credits | Instant (On success) |
| **Panel Generation** | 1000 Credits | **Async** (Deducted per-panel) |
| **Cover Generation** | 1000 Credits | **Async** (Deducted on completion) |

---

2. Architectural Flow

  A. The "Security Guard" (Middleware)
I've added a new decorator `@require_credits(amount)`.
- It sits right below `@require_auth`.
- It pulls the `user_id` from the global context and checks the `xelta` (Auth) database.
- If the balance is too low, it kills the request immediately with a `402 Payment Required` error so we don't waste AI costs on a user who can't pay.

 B. The Storage (MongoDB)
- User Balance: Stored in the `users` collection in the `xelta` database under the `credits` field.
- Audit Log: Every deduction creates a document in `credit_transactions`. This is vital for support—if a user says they lost credits, we can see exactly which prompt or panel triggered it.



 3. Reliability & Security

 Atomic Updates (Preventing "Double-Spending")
We aren't just doing `credits = credits - 1000`. We are using MongoDB's atomic `$inc` with a filter.
```python
db.users.update_one(
    {"_id": userId, "credits": {"$gte": amount}}, # Filter: Must have enough
    {"$inc": {"credits": -amount}}                # Action: Subtract
)

This means even if a user manages to fire 50 requests simultaneously, they can't go into a negative balance.

Handling Async Failures
For panels, we check for the *total* cost before starting. If the user wants 8 panels, they need 8000 credits. However, we only take the 1000 credits for Panel 

1 if Panel #1 actually finishes. If Panel #2 fails, the user keeps those 1000 credits. This is the fairest way to bill.



 4. Frontend Integration (New Endpoints)

The mobile and web apps should use these to keep the UI in sync:

1.  **`GET /api/v1/credits/balance`**
    - Returns: `{"credits": 4500, "user_id": "..."}`
    - Use this to show the "Coin Bucket" in the header.

2.  **`GET /api/v1/credits/history`**
    - Returns: A list of the last 50 transactions.
    - Perfect for a "Billing History" or "Recent Activity" tab.

3.  **Error Handling**
    - If the API returns `402`, the frontend should trigger the "Top-Up / Buy Credits" modal immediately.



5. Configuration (.env)
You can toggle the whole system off for local dev or internal testing:
- `ENABLE_CREDIT_SYSTEM=true/false`
- `COST_STORY=40`
- `COST_IMAGE=1000`




