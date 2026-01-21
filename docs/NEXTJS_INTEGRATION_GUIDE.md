# Comic Flow API - Next.js Integration Guide

This comprehensive guide shows how to integrate the **Comic Flow API** (`https://comicflow.xelta.ai`) into a Next.js application with **X-Session-Token Authentication** and Server-Sent Events (SSE) support.

## 🚀 Base Configuration

- **Production URL**: `https://comicflow.xelta.ai`
- **Base API Path**: `https://comicflow.xelta.ai/api/v1`
- **Content-Type**: `application/json`
- **Authentication**: `X-Session-Token` (Required on ALL endpoints)
- **Framework**: Next.js 14+ (App Router)

---

## 🔐 Authentication System

**ALL API endpoints require a valid Session Token** from your session management system.

### Global Authentication Headers
Next.js apps should use the standard **Authorization** header or **Cookies** for seamless auth.

**Standard Header (Recommended):**
```http
Authorization: Bearer <jwt_token>
```

**Cookies (Best for Server Components):**
The API automatically looks for a cookie named `token`, `accessToken`, or `jwt`.

**Legacy Header:**
```http
X-Session-Token: <jwt_token>
```

### How It Works:
1. User logs in through your auth system.
2. Backend creates a session in `user_sessions` collection.
3. Frontend receives a `sessionToken`.
4. This token is sent with **every API request** in the `X-Session-Token` header.
5. Backend auto-extracts `user_id` from the session.

---

## 🚦 Rate Limiting

The API implements rate limiting to ensure stability. If you exceed the limits, you will receive a `429 Too Many Requests` response.

| Endpoint Type | Default Limit | Example |
| :--- | :--- | :--- |
| **Generation (Expensive)** | 5-10 / minute | Story, Script, Image Generation |
| **Standard Operations** | 60 / minute | Health checks, status polling |
| **Lightweight** | 100 / minute | Fetching lists, simple GETs |

**Handling 429 Errors:**
Your client should handle `429` status codes by waiting briefly before retrying (exponential backoff recommended).

---

## 💰 Credit System & Costs

The system tracks usage via the `xelta` database. Credits are deducted **only upon successful generation**.

### 💸 Cost Table
| Service | Cost | Deduction Type | Notes |
| :--- | :--- | :--- | :--- |
| **Story Generation** | 40 | Success | Deducted after story completes. |
| **Story Refinement** | 40 | Success | Deducted after edit completes. |
| **Script Generation** | 40 | Success | Deducted after script completes. |
| **Character Gen** | 1000 | Item Success | Deducted per character *after* success. |
| **Panel Gen** | 1000 | Item Success | Deducted per panel *after* success. |

### 🔒 Secure Deduction Pipeline
The credit system is now integrated with an external service (`pmt.xelta.ai`).
- **Success-Only**: For batch jobs (Characters/Panels), each item is charged only after it's successfully uploaded to S3.
- **Fail-Safe**: If the credit API is unreachable, the system fails closed (0 credits) to prevent over-usage.
- **Atomic Log**: Every charge creates a permanent record in the external billing system for user transparency.
### 🔄 Credit Implementation Flow
1. **Pre-Check (Middleware)**: Every generation endpoint uses `@require_credits(amount)`. If the current balance is lower than the cost, the API immediately returns `402 Payment Required`.
2. **Execution**: The AI generation logic runs (can take 10-60s).
3. **Deduction (Atomic)**: If (and only if) the generation is successful, the backend calls `deduct_credits_and_log`. This deducts the credits and creates an audit record in `credit_transactions`.

---

---

## 🛠️ Dependencies

```bash
npm install eventemitter3 eventsource
# or
yarn add eventemitter3 eventsource
```

For TypeScript:
```bash
npm install -D @types/eventsource
```

---

## 📦 TypeScript Types

Create `types/comic.ts`:

```typescript
export interface ComicProject {
  _id: string;
  user_id: string;
  status: string;
  concept: string;
  story?: string;
  script?: ScriptPanel[];
  characters?: ComicCharacter[];
  panels?: ComicPanel[];
  pdf_url?: string;
  story_approved?: boolean;
  script_approved?: boolean;
  characters_approved?: boolean;
}

export interface ComicCharacter {
  character_id: string;
  name: string;
  description?: string;
  image_url?: string;
  thumb_url?: string;
  status?: 'pending' | 'generating' | 'complete' | 'error';
  error?: string;
}

export interface ScriptPanel {
  panel_id: string;
  description: string;
  dialogue: string;
  characters: string[];
}

export interface ComicPanel {
  panel_id: string;
  image_url?: string;
  thumb_url?: string;
  status?: 'pending' | 'generating' | 'complete' | 'error';
  error?: string;
  characters?: string[];
}

export interface ApiResponse<T = any> {
  success?: boolean;
  message?: string;
  data?: T;
  error?: string;
}

export interface CreditTransaction {
  _id: string;
  userId: string;
  amount: number;
  type: 'USAGE' | 'REFUND' | 'PURCHASE'; 
  service: string;
  balance: number;
  description: string;
  createdAt: string;
  resourceId?: string;
}
```

---

## 📡 API Service Class

Create `lib/api/comicApi.ts`:

```typescript
import EventEmitter from 'eventemitter3';

const BASE_URL = 'https://comicflow.xelta.ai/api/v1';

export class ComicApiService {
  private sessionToken: string;

  constructor(sessionToken: string) {
    this.sessionToken = sessionToken;
  }

  private get authHeaders(): HeadersInit {
    return {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${this.sessionToken}`,
    };
  }

  // ==========================================
  // 1. Project Management
  // ==========================================

  // Create Project
  async createProject(concept: string): Promise<string> {
    const response = await fetch(`${BASE_URL}/project`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ concept }),
    });

    if (!response.ok) this.handleError(response);
    const data = await response.json();
    return data.project_id;
  }

  // Get Project
  async getProject(projectId: string): Promise<ComicProject> {
    const response = await fetch(`${BASE_URL}/project/${projectId}`, {
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  // ==========================================
  // 2. Story Flow
  // ==========================================

  // Stream Story Generation (SSE)
  // URL: GET /api/v1/stream/story/generate/{id}
  streamStory(
    projectId: string,
    onChunk: (text: string) => void,
    onComplete: (fullStory: string) => void,
    onError: (error: Error) => void
  ): () => void {
    return this.setupEventSource(
      `${BASE_URL}/stream/story/generate/${projectId}`,
      (data) => {
        if (data.type === 'chunk') onChunk(data.data);
        else if (data.type === 'complete') onComplete(data.data);
      },
      onError
    );
  }

  // Edit Story (Sync)
  async editStory(projectId: string, prompt: string, currentStory: string): Promise<any> {
    const response = await fetch(`${BASE_URL}/story/edit/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ prompt, current_story: currentStory }),
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  // Approve Story
  async approveStory(projectId: string): Promise<void> {
    const response = await fetch(`${BASE_URL}/story/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
  }

  // ==========================================
  // 3. Script Flow
  // ==========================================

  // Stream Script Generation (SSE)
  // URL: GET /api/v1/stream/script/generate/{id}
  streamScript(
    projectId: string,
    onChunk: (data: any) => void,
    onComplete: (script: ScriptPanel[]) => void,
    onError: (error: Error) => void
  ): () => void {
    return this.setupEventSource(
      `${BASE_URL}/stream/script/generate/${projectId}`,
      (data) => {
        if (data.type === 'chunk') onChunk(data.data);
        else if (data.type === 'complete') onComplete(data.data.panels);
      },
      onError
    );
  }

  // Edit Script (Sync)
  async editScript(projectId: string, prompt: string): Promise<any> {
    const response = await fetch(`${BASE_URL}/script/edit/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ prompt }),
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  // Update Script (Manual Edit)
  async updateScript(projectId: string, script: ScriptPanel[]): Promise<any> {
    const response = await fetch(`${BASE_URL}/script/update/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ script }),
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  // Request More Panels
  async increasePanels(projectId: string, count: number): Promise<any> {
    const response = await fetch(`${BASE_URL}/script/increase-panels/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ panel_count: count }),
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  // Approve Script
  async approveScript(projectId: string): Promise<void> {
    const response = await fetch(`${BASE_URL}/script/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
  }

  // ==========================================
  // 4. Character Flow
  // ==========================================

  // Extract Characters (Sync)
  async extractCharacters(projectId: string): Promise<ComicCharacter[]> {
    const response = await fetch(`${BASE_URL}/characters/extract/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
    const data = await response.json();
    return data.characters;
  }

  // Stream Character Generation (Batch SSE)
  // URL: GET /api/v1/stream/characters/generate/{id}
  streamCharacterGeneration(
    projectId: string,
    onProgress: (current: number, total: number, name: string) => void,
    onCharacterComplete: (char: ComicCharacter) => void,
    onComplete: (chars: ComicCharacter[]) => void,
    onError: (error: Error) => void
  ): () => void {
    return this.setupEventSource(
      `${BASE_URL}/stream/characters/generate/${projectId}`,
      (data) => {
        if (data.type === 'progress') onProgress(data.current, data.total, data.name);
        else if (data.type === 'character') onCharacterComplete(data.data);
        else if (data.type === 'complete') onComplete(data.data);
      },
      onError
    );
  }

  // Regenerate Single Character (Async)
  async regenerateCharacter(projectId: string, characterId: string, prompt?: string): Promise<void> {
    const response = await fetch(`${BASE_URL}/characters/regenerate/${projectId}/${characterId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ prompt }), // Optional custom prompt
    });
    if (!response.ok) this.handleError(response);
  }

  // Poll Character Status
  async checkCharacterStatus(projectId: string, characterId: string): Promise<ComicCharacter> {
    const response = await fetch(`${BASE_URL}/characters/status/${projectId}/${characterId}`, {
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  // Approve Characters
  async approveCharacters(projectId: string): Promise<void> {
    const response = await fetch(`${BASE_URL}/characters/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
  }

  // ==========================================
  // 5. Panel Flow
  // ==========================================

  // Stream Panel Generation (Batch SSE)
  // URL: GET /api/v1/stream/panels/generate/{id}
  streamPanelGeneration(
    projectId: string,
    onProgress: (current: number, total: number, panelId: string) => void,
    onPanelComplete: (panel: ComicPanel) => void,
    onComplete: (panels: ComicPanel[]) => void,
    onError: (error: Error) => void
  ): () => void {
    return this.setupEventSource(
      `${BASE_URL}/stream/panels/generate/${projectId}`,
      (data) => {
        if (data.type === 'progress') onProgress(data.current, data.total, data.panel_id);
        else if (data.type === 'panel') onPanelComplete(data.data);
        else if (data.type === 'complete') onComplete(data.data);
      },
      onError
    );
  }

  // Regenerate Single Panel (Async)
  async regeneratePanel(projectId: string, panelId: string, prompt: string): Promise<void> {
    const response = await fetch(`${BASE_URL}/panels/edit/${projectId}/${panelId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ prompt }),
    });
    if (!response.ok) this.handleError(response);
  }

  // ==========================================
  // 6. PDF & Finalization
  // ==========================================

  // Generate PDF Asynchronously
  async generatePdfAsync(projectId: string): Promise<void> {
    const response = await fetch(`${BASE_URL}/pdf/generate-async/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
  }

  // Poll PDF Status
  async checkPdfStatus(projectId: string): Promise<{ status: string; pdf_url?: string }> {
    const response = await fetch(`${BASE_URL}/pdf/status/${projectId}`, {
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  // ==========================================
  // 7. Credits
  // ==========================================

  async getCreditsBalance(): Promise<{ credits: number; user_id: string }> {
    const response = await fetch(`${BASE_URL}/credits/balance`, {
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  async getCreditsHistory(): Promise<CreditTransaction[]> {
    const response = await fetch(`${BASE_URL}/credits/history`, {
      headers: this.authHeaders,
    });
    if (!response.ok) this.handleError(response);
    return response.json();
  }

  // ==========================================
  // Utility: SSE Helper & Error Handling
  // ==========================================

  private async handleError(response: Response) {
    if (response.status === 402) {
      throw new Error('402: Insufficient credits');
    }
    if (response.status === 401) {
       throw new Error('401: Unauthorized - Invalid Session');
    }
    if (response.status === 429) {
       throw new Error('429: Too Many Requests - Please try again later');
    }
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || response.statusText);
  }

  private setupEventSource(
    url: string,
    onMessage: (data: any) => void,
    onError: (error: Error) => void
  ): () => void {
    const EventSource = require('eventsource');
    const eventSource = new EventSource(url, {
      headers: { 'X-Session-Token': this.sessionToken },
    });

    eventSource.onmessage = (event: MessageEvent) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'error') {
          onError(new Error(data.message));
          eventSource.close();
        } else {
          onMessage(data);
        }
      } catch (err) {
        onError(err as Error);
      }
    };

    eventSource.onerror = (err: any) => {
      onError(new Error('Connection failed'));
      eventSource.close();
    };

    return () => eventSource.close();
  }
}
```

---

## 🚨 Error Handling Strategy

The API returns standard HTTP codes.

```typescript
try {
  await api.createProject(concept);
} catch (error) {
  if (error.message.includes('402')) {
    // 🔴 INSUFFICIENT CREDITS (Payment Required)
    // The cost of the action exceeds the user's current balance.
    showCreditTopUpModal({
      required: error.required,
      available: error.available
    }); 
  } else if (error.message.includes('401')) {
    // 🔴 AUTH FAILED
    redirectToLogin();
  } else if (error.message.includes('429')) {
    // 🔴 RATE LIMIT
    showRateLimitWarning("Slow down! You are sending too many requests.");
  } else {
    // 🔴 GENERAL ERROR
    toast.error(error.message);
  }
}
```

### 📊 Credit Transaction Object
When fetching history (`/credits/history`), you receive objects with this schema:

| Field | Type | Description |
| :--- | :--- | :--- |
| `amount` | `number` | **Negative** for usage (e.g., `-40`), Positive for top-ups. |
| `balance` | `number` | The snapshot of the balance **after** this transaction. |
| `description` | `string` | Human-readable log (e.g., "Used 40 credits for Story Refinement"). |
| `resourceId` | `string` | The ID of the project, character, or panel related to this charge. |
| `type` | `string` | Always "USAGE" for AI generation charges. |

---

---

**Developed by Antigravity AI Team** 🚀
**Last Updated:** Jan 21, 2026 (JWT & External Credit Refit)
