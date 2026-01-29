# Implementation Specification: Atomic Postgres Credit System

## Overview
This document outlines the technical requirements for implementing a success-based, atomic credit billing system. The architecture relies on PostgreSQL for transaction integrity and SQLAlchemy for session management. It replaces legacy external API calls with direct database operations to ensure high reliability and concurrency safety.

---

## 1. Database Architecture

### User Balance Table (user_credit_balances)
This table tracks the current state of a user's funds. It must implement optimistic locking to prevent race conditions during rapid updates.
*   **userId** (String, Primary Key): Unique identifier from the authentication system.
*   **balance** (Integer): Current remaining credits.
*   **version** (Integer): Incremented on every update to facilitate version-based locking.
*   **updatedAt** (DateTime): Timestamp of the last transaction.

### Transaction Ledger Table (credit_transactions)
A write-only table that serves as the immutable audit trail for all financial activity.
*   **id** (UUID, Primary Key): Unique transaction identifier.
*   **userId** (String): Foreign reference to the user.
*   **amount** (Integer): Number of credits (negative for debits, positive for credits).
*   **direction** (Enum): 'credit' or 'debit'.
*   **reason** (String): Context for the charge (e.g., 'story_generation', 'panel_image').
*   **referenceId** (String, Unique): A business-logic ID used for idempotency (e.g., project_id_panel_01).
*   **balanceAfter** (Integer): The user's balance immediately following this transaction.
*   **metadata** (JSON): Optional context such as model names or project IDs.

---

## 2. Core Operational Logic

### Atomic Debit Service
The deduction logic must be contained within a single transactional block. The following sequence is mandatory for the implementation:
1.  **Row Locking**: Select the user's balance row using a "Select for Update" (Pessimistic Locking). This prevents other threads from reading or writing to this user's balance until the current transaction commits.
2.  **Idempotency Check**: Query the ledger for the provided `referenceId`. If the ID exists, the service must return success without deducting again, preventing duplicate charges for the same generated item.
3.  **Balance Verification**: Confirm the row's balance is greater than or equal to the required amount.
4.  **Balance Update**: Subtract the credits and update the row.
5.  **Ledger Insertion**: Record the transaction details.
6.  **Commit**: Finalize the database transaction.

### Retry Strategy
Due to the use of pessimistic locks, database wait-timeouts may occur under heavy load. The service should include a retry decorator (e.g., using the `tenacity` library or a custom loop) to attempt the transaction at least 3 times before returning a failure.

---

## 3. Integration Standards

### Success-Only Deduction
To protect user experience, credits must not be deducted before an AI operation. 
*   **Initial Check**: Use a middleware or controller-level check to verify the user has enough credits to start.
*   **Post-Process Execution**: The actual `deduct_credits_and_log` call must only trigger after the AI generation (Story, Script, or Image) has successfully returned a result and that result has been safely stored in the database or R2 storage.

### Middleware Implementation
Implement a decorator `@require_credits(amount)` to be placed on API routes. This middleware should:
1.  Verify the presence of a valid JWT.
2.  Extract the `user_id` from the JWT payload.
3.  Perform a read-only query to ensure the balance is sufficient.
4.  Throw a `402 Payment Required` error if the check fails.

---

## 4. Implementation Guidelines

### Infrastructure Requirements
- **PostgreSQL**: Required for ACID compliance. Do not use MongoDB or Redis as the primary source of truth for credit balances.
- **SQLAlchemy Engine**: Use a scoped session factory to ensure each request has a clean, isolated database connection.
- **Service Layer**: All billing logic must reside in a dedicated `credits` service to avoid leaking database logic into the API controllers.

### Engineering Best Practices
- **Explicit Column Mapping**: Map Python's PEP8 compliant `user_id` to the database's `userId` column specifically to maintain legacy schema compatibility.
- **UUID Usage**: Use native PostgreSQL UUID types for transaction IDs to optimize indexing performance.
- **Statelessness**: Always derive the user identity from the JWT. Never accept a `user_id` from the request body, as this allows for malicious account impersonation.
- **Reference IDs**: Always generate a unique `referenceId` for every task (e.g., `{project_id}_{panel_index}`) to ensure the system is side-effect free on retries.
