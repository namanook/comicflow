# Comic Flow API - Next.js Integration Guide

This comprehensive guide shows how to integrate the **Comic Flow API** (`https://comicflow.xelta.ai`) into a Next.js application with **Bearer Token Authentication** and Server-Sent Events (SSE) support.

## 🚀 Base Configuration

- **Production URL**: `https://comicflow.xelta.ai`
- **Base API Path**: `https://comicflow.xelta.ai/api/v1`
- **Content-Type**: `application/json`
- **Authentication**: Bearer Token (Required on ALL endpoints)
- **Framework**: Next.js 14+ (App Router)

---

## 🔐 Authentication System

**ALL API endpoints require a valid Bearer token** from your session management system.

### How It Works:
1. User logs in through your auth system
2. Backend creates a session in `user_sessions` collection (MongoDB `xelta` database)
3. Frontend receives a `sessionToken`
4. This token is sent with **every API request** in the `Authorization` header
5. Backend auto-extracts `user_id` from the session (no need to send it manually!)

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
  balanceBefore: number;
  balanceAfter: number;
  createdAt: string;
  referenceId?: string;
}
```

---

## 💰 Credit System & Costs

The system tracks usage via the `xelta` database. Credits are deducted **only upon successful generation**.

| Service | Cost | Deduction Type | Notes |
| :--- | :--- | :--- | :--- |
| **Story Generation** | 40 | Single | Deducted after story completes. |
| **Script Generation** | 40 | Single | Deducted after script completes. |
| **Character Generation** | 1000 | Per Item | Batch check done before start. Deducted per character success. |
| **Panel Generation** | 1000 | Per Item | Batch check done before start. Deducted per panel success. |

---

## 📡 API Service Class

Create `lib/api/comicApi.ts`:

```typescript
import EventEmitter from 'eventemitter3';

const BASE_URL = 'https://comicflow.xelta.ai/api/v1';

export class ComicApiService {
  private bearerToken: string;

  constructor(bearerToken: string) {
    this.bearerToken = bearerToken;
  }

  private get authHeaders(): HeadersInit {
    return {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${this.bearerToken}`,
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

    if (!response.ok) throw new Error(`Failed to create project: ${response.statusText}`);
    const data = await response.json();
    return data.project_id;
  }

  // Get Project
  async getProject(projectId: string): Promise<ComicProject> {
    const response = await fetch(`${BASE_URL}/project/${projectId}`, {
      headers: this.authHeaders,
    });
    if (!response.ok) throw new Error('Project not found');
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
    return response.json();
  }

  // Approve Story
  async approveStory(projectId: string): Promise<void> {
    await fetch(`${BASE_URL}/story/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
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
    return response.json();
  }

  // Update Script (Manual Edit)
  async updateScript(projectId: string, script: ScriptPanel[]): Promise<any> {
    const response = await fetch(`${BASE_URL}/script/update/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ script }),
    });
    return response.json();
  }

  // Request More Panels
  async increasePanels(projectId: string, count: number): Promise<any> {
    const response = await fetch(`${BASE_URL}/script/increase-panels/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ panel_count: count }),
    });
    return response.json();
  }

  // Approve Script
  async approveScript(projectId: string): Promise<void> {
    await fetch(`${BASE_URL}/script/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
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
    await fetch(`${BASE_URL}/characters/regenerate/${projectId}/${characterId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ prompt }), // Optional custom prompt
    });
  }

  // Poll Character Status
  async checkCharacterStatus(projectId: string, characterId: string): Promise<ComicCharacter> {
    const response = await fetch(`${BASE_URL}/characters/status/${projectId}/${characterId}`, {
      headers: this.authHeaders,
    });
    return response.json();
  }

  // Approve Characters
  async approveCharacters(projectId: string): Promise<void> {
    await fetch(`${BASE_URL}/characters/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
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
    await fetch(`${BASE_URL}/panels/edit/${projectId}/${panelId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ prompt }),
    });
  }

  // ==========================================
  // 6. PDF & Finalization
  // ==========================================

  // Generate PDF Asynchronously
  async generatePdfAsync(projectId: string): Promise<void> {
    await fetch(`${BASE_URL}/pdf/generate-async/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
  }

  // Poll PDF Status
  async checkPdfStatus(projectId: string): Promise<{ status: string; pdf_url?: string }> {
    const response = await fetch(`${BASE_URL}/pdf/status/${projectId}`, {
      headers: this.authHeaders,
    });
    return response.json();
  }

  // ==========================================
  // 7. Credits
  // ==========================================

  async getCreditsBalance(): Promise<{ credits: number; user_id: string }> {
    const response = await fetch(`${BASE_URL}/credits/balance`, {
      headers: this.authHeaders,
    });
    return response.json();
  }

  async getCreditsHistory(): Promise<CreditTransaction[]> {
    const response = await fetch(`${BASE_URL}/credits/history`, {
      headers: this.authHeaders,
    });
    return response.json();
  }

  // ==========================================
  // Utility: SSE Helper
  // ==========================================
  private setupEventSource(
    url: string,
    onMessage: (data: any) => void,
    onError: (error: Error) => void
  ): () => void {
    const EventSource = require('eventsource');
    const eventSource = new EventSource(url, {
      headers: { 'Authorization': `Bearer ${this.bearerToken}` },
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

The API returns standard HTTP codes. You should handle specifically `402` for credits.

```typescript
try {
  await api.createProject(concept);
} catch (error) {
  if (error.message.includes('402') || error.status === 402) {
    // 🔴 INSUFFICIENT CREDITS
    showCreditTopUpModal(); 
  } else if (error.message.includes('401')) {
    // 🔴 AUTH FAILED
    redirectToLogin();
  } else {
    // 🔴 GENERAL ERROR
    toast.error(error.message);
  }
}
```

---

**Developed by Antigravity AI Team** 🚀
**Last Updated:** Jan 03, 2026
