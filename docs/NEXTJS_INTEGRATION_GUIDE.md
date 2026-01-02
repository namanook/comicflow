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
2. Backend creates a session in `user_sessions` collection (MongoDB `xelta-dev` database)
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
  type: 'deduction' | 'refund';
  service: string;
  balanceAfter: number;
  createdAt: string;
}
```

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

  // 1. Create Project (user_id auto-extracted!)
  async createProject(concept: string): Promise<string> {
    const response = await fetch(`${BASE_URL}/project`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ concept }),
    });

    if (!response.ok) {
      throw new Error(`Failed to create project: ${response.statusText}`);
    }

    const data = await response.json();
    return data.project_id;
  }

  // 2. Get Project
  async getProject(projectId: string): Promise<ComicProject> {
    const response = await fetch(`${BASE_URL}/project/${projectId}`, {
      headers: this.authHeaders,
    });

    if (!response.ok) {
      throw new Error('Project not found');
    }

    return response.json();
  }

  // 3. Story Streaming (SSE)
  streamStory(
    projectId: string,
    onChunk: (text: string) => void,
    onComplete: (fullStory: string) => void,
    onError: (error: Error) => void
  ): () => void {
    const EventSource = require('eventsource');
    const eventSource = new EventSource(
      `https://comicflow.xelta.ai/api/v1/stream/story/generate/${projectId}`,
      {
        headers: {
          'Authorization': `Bearer ${this.bearerToken}`,
        },
      }
    );

    let accumulatedStory = '';

    eventSource.onmessage = (event: MessageEvent) => {
      try {
        const data = JSON.parse(event.data);
        
        if (data.type === 'chunk') {
          accumulatedStory += data.data;
          onChunk(data.data);
        } else if (data.type === 'complete') {
          accumulatedStory = data.data;
          onComplete(accumulatedStory);
          eventSource.close();
        }
      } catch (err) {
        onError(err as Error);
      }
    };

    eventSource.onerror = (error: any) => {
      onError(new Error('Story streaming error'));
      eventSource.close();
    };

    // Return cleanup function
    return () => eventSource.close();
  }

  // 4. Approve Story
  async approveStory(projectId: string): Promise<void> {
    const response = await fetch(`${BASE_URL}/story/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });

    if (!response.ok) {
      throw new Error('Failed to approve story');
    }
  }

  // 5. Script Streaming (SSE)
  streamScript(
    projectId: string,
    onChunk: (data: any) => void,
    onComplete: (script: ScriptPanel[]) => void,
    onError: (error: Error) => void
  ): () => void {
    const EventSource = require('eventsource');
    const eventSource = new EventSource(
      `https://comicflow.xelta.ai/api/v1/stream/script/generate/${projectId}`,
      {
        headers: {
          'Authorization': `Bearer ${this.bearerToken}`,
        },
      }
    );

    eventSource.onmessage = (event: MessageEvent) => {
      try {
        const data = JSON.parse(event.data);
        
        if (data.type === 'chunk') {
          onChunk(data.data);
        } else if (data.type === 'complete') {
          onComplete(data.data.panels);
          eventSource.close();
        }
      } catch (err) {
        onError(err as Error);
      }
    };

    eventSource.onerror = () => {
      onError(new Error('Script streaming error'));
      eventSource.close();
    };

    return () => eventSource.close();
  }

  // 6. Approve Script
  async approveScript(projectId: string): Promise<void> {
    await fetch(`${BASE_URL}/script/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
  }

  // 7. Extract Characters
  async extractCharacters(projectId: string): Promise<ComicCharacter[]> {
    const response = await fetch(`${BASE_URL}/characters/extract/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });

    const data = await response.json();
    return data.characters;
  }

  // 8. Generate Single Character (Async)
  async startCharacterGen(projectId: string, characterId: string): Promise<void> {
    await fetch(`${BASE_URL}/characters/generate-single/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ character_id: characterId }),
    });
  }

  // 9. Check Character Status (Polling)
  async checkCharacterStatus(
    projectId: string,
    characterId: string
  ): Promise<{
    status: string;
    image_url?: string;
    thumb_url?: string;
    error?: string;
  }> {
    const response = await fetch(
      `${BASE_URL}/characters/status/${projectId}/${characterId}`,
      { headers: this.authHeaders }
    );
    return response.json();
  }

  // 10. Approve Characters
  async approveCharacters(projectId: string): Promise<void> {
    await fetch(`${BASE_URL}/characters/approve/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
  }

  // 11. Generate Panel (Async)
  async startPanelGen(projectId: string, panelId: string): Promise<void> {
    await fetch(`${BASE_URL}/panels/regenerate`, {
      method: 'POST',
      headers: this.authHeaders,
      body: JSON.stringify({ project_id: projectId, panel_id: panelId }),
    });
  }

  // 12. Check Panel Status
  async checkPanelStatus(panelId: string): Promise<{
    status: string;
    image_url?: string;
    thumb_url?: string;
  }> {
    const response = await fetch(`${BASE_URL}/panels/${panelId}/status`, {
      headers: this.authHeaders,
    });
    return response.json();
  }

  // 13. Generate PDF (Async)
  async startPdfGen(projectId: string): Promise<void> {
    await fetch(`${BASE_URL}/pdf/generate-async/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });
  }

  // 14. Check PDF Status
  async checkPdfStatus(projectId: string): Promise<{
    status: string;
    pdf_url?: string;
    error?: string;
  }> {
    const response = await fetch(`${BASE_URL}/pdf/status/${projectId}`, {
      headers: this.authHeaders,
    });
    return response.json();
  }

  // 💰 15. Credit System Endpoints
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
}
```

---

## 🎯 React Hook for Comic Generation

Create `hooks/useComicGeneration.ts`:

```typescript
'use client';

import { useState, useCallback, useEffect } from 'react';
import { ComicApiService } from '@/lib/api/comicApi';
import type { ComicProject, ComicCharacter } from '@/types/comic';

export function useComicGeneration(sessionToken: string) {
  const [api] = useState(() => new ComicApiService(sessionToken));
  const [projectId, setProjectId] = useState<string | null>(null);
  const [project, setProject] = useState<ComicProject | null>(null);
  const [story, setStory] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Create Project
  const createProject = useCallback(async (concept: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const id = await api.createProject(concept);
      setProjectId(id);
      return id;
    } catch (err) {
      setError((err as Error).message);
      throw err;
    } finally {
      setIsLoading(false);
    }
  }, [api]);

  // Generate Story (Streaming)
  const generateStory = useCallback((
    projectId: string,
    onProgress?: (chunk: string) => void
  ) => {
    setIsLoading(true);
    setError(null);
    setStory('');

    return new Promise<string>((resolve, reject) => {
      const cleanup = api.streamStory(
        projectId,
        (chunk) => {
          setStory((prev) => prev + chunk);
          onProgress?.(chunk);
        },
        (fullStory) => {
          setStory(fullStory);
          setIsLoading(false);
          resolve(fullStory);
        },
        (err) => {
          setError(err.message);
          setIsLoading(false);
          reject(err);
        }
      );

      // Return cleanup function
      return cleanup;
    });
  }, [api]);

  // Approve Story
  const approveStory = useCallback(async (projectId: string) => {
    await api.approveStory(projectId);
  }, [api]);

  // Generate Character with Polling
  const generateCharacter = useCallback(
    async (projectId: string, characterId: string): Promise<string> => {
      await api.startCharacterGen(projectId, characterId);

      // Poll until complete
      while (true) {
        await new Promise((resolve) => setTimeout(resolve, 3000));
        const status = await api.checkCharacterStatus(projectId, characterId);

        if (status.status === 'complete') {
          return status.image_url!;
        }
        if (status.status === 'error') {
          throw new Error(status.error || 'Character generation failed');
        }
      }
    },
    [api]
  );

  return {
    api,
    projectId,
    project,
    story,
    isLoading,
    error,
    createProject,
    generateStory,
    approveStory,
    generateCharacter,
  };
}
```

---

## 🎨 Example Component

Create `app/comic/page.tsx`:

```typescript
'use client';

import { useState } from 'react';
import { useComicGeneration } from '@/hooks/useComicGeneration';

export default function ComicGeneratorPage() {
  const [concept, setConcept] = useState('');
  const [sessionToken] = useState('sess_YOUR_SESSION_TOKEN_HERE');
  
  const {
    projectId,
    story,
    isLoading,
    error,
    createProject,
    generateStory,
    approveStory,
  } = useComicGeneration(sessionToken);

  const handleCreateComic = async () => {
    if (!concept.trim()) return;

    try {
      // Step 1: Create Project
      const id = await createProject(concept);
      console.log('Project created:', id);

      // Step 2: Generate Story
      await generateStory(id, (chunk) => {
        console.log('Story chunk:', chunk);
      });

      // Step 3: Approve Story
      await approveStory(id);
      
      alert('Story approved! Proceed to script generation.');
    } catch (err) {
      console.error('Error:', err);
    }
  };

  return (
    <div className="max-w-4xl mx-auto p-6">
      <h1 className="text-3xl font-bold mb-6">Comic Flow Generator</h1>

      {/* Input */}
      <div className="mb-6">
        <label className="block text-sm font-medium mb-2">
          Comic Concept
        </label>
        <textarea
          value={concept}
          onChange={(e) => setConcept(e.target.value)}
          placeholder="Describe your comic story..."
          className="w-full p-3 border rounded-lg"
          rows={4}
        />
      </div>

      {/* Generate Button */}
      <button
        onClick={handleCreateComic}
        disabled={isLoading || !concept.trim()}
        className="bg-blue-600 text-white px-6 py-3 rounded-lg disabled:opacity-50"
      >
        {isLoading ? 'Generating...' : 'Generate Comic'}
      </button>

      {/* Error Display */}
      {error && (
        <div className="mt-4 p-4 bg-red-50 border border-red-200 rounded-lg text-red-700">
          {error}
        </div>
      )}

      {/* Story Display */}
      {story && (
        <div className="mt-6 p-6 bg-gray-50 rounded-lg">
          <h2 className="text-xl font-semibold mb-4">Generated Story</h2>
          <p className="whitespace-pre-wrap">{story}</p>
        </div>
      )}

      {/* Project ID */}
      {projectId && (
        <div className="mt-4 text-sm text-gray-600">
          Project ID: <code className="bg-gray-100 px-2 py-1 rounded">{projectId}</code>
        </div>
      )}
    </div>
  );
}
```

---

## 🔄 Complete Workflow Example

```typescript
async function completeComicWorkflow(
  api: ComicApiService,
  concept: string
): Promise<string> {
  // 1. Create Project
  const projectId = await api.createProject(concept);

  // 2. Generate & Approve Story
  await new Promise((resolve, reject) => {
    api.streamStory(
      projectId,
      (chunk) => console.log('Story:', chunk),
      async (story) => {
        await api.approveStory(projectId);
        resolve(story);
      },
      reject
    );
  });

  // 3. Generate & Approve Script
  await new Promise((resolve, reject) => {
    api.streamScript(
      projectId,
      (chunk) => console.log('Script chunk:', chunk),
      async (script) => {
        await api.approveScript(projectId);
        resolve(script);
      },
      reject
    );
  });

  // 4. Extract & Generate Characters
  const characters = await api.extractCharacters(projectId);
  
  for (const char of characters) {
    await api.startCharacterGen(projectId, char.character_id);
    
    // Poll until complete
    while (true) {
      await new Promise((resolve) => setTimeout(resolve, 3000));
      const status = await api.checkCharacterStatus(projectId, char.character_id);
      
      if (status.status === 'complete') {
        console.log(`Character ${char.name} ready:`, status.image_url);
        break;
      }
    }
  }
  
  await api.approveCharacters(projectId);

  // 5. Generate PDF
  await api.startPdfGen(projectId);
  
  while (true) {
    await new Promise((resolve) => setTimeout(resolve, 5000));
    const status = await api.checkPdfStatus(projectId);
    
    if (status.status === 'complete') {
      return status.pdf_url!;
    }
  }
}
```

---

## 🔒 Security & Auth

### Environment Variables (`.env.local`):
```bash
# User's session token (typically from your auth system)
NEXT_PUBLIC_COMIC_API_TOKEN=sess_YOUR_TOKEN_HERE
```

### Usage:
```typescript
const sessionToken = process.env.NEXT_PUBLIC_COMIC_API_TOKEN!;
const api = new ComicApiService(sessionToken);
```

### Important:
- **ALL endpoints require Bearer token**
- **user_id is auto-extracted** - never send manually
- **Token must be valid** in `xelta-dev` database
- Store tokens securely (HTTP-only cookies recommended)

---

## 📁 Storage Structure

All assets are stored in organized R2 buckets:
```
uploads/
└── 2025-12-19/
    ├── output/
    │   ├── 143015_Lila.png
    │   ├── 143020_panel_01.png
    │   └── 143030_comic_xyz.pdf
    └── thumbnails/
        ├── 143015_Lila_thumb.png
        └── 143020_panel_01_thumb.png
```

URLs returned:
```
https://pub-xxx.r2.dev/uploads/2025-12-19/output/143015_Lila.png
```

---

## 🚨 Error Handling

```typescript
try {
  const projectId = await api.createProject(concept);
} catch (error) {
  if (error.message.includes('401')) {
    // Token expired - redirect to login
    router.push('/login');
  } else if (error.message.includes('402')) {
    // Insufficient credits
    toast.error('Insufficient credits. Please top up your account.');
    openCreditModal();
  } else if (error.message.includes('500')) {
    // Server error
    toast.error('Server error - please try again');
  } else {
    // Other errors
    console.error('Unexpected error:', error);
  }
}
```

---

Developed by **Antigravity AI Team** 🚀

For questions or support: **matchbestsoftwareaiml@gmail.com**

**Last Updated:** December 31, 2025

---

## 🆕 NEW FEATURES (Dec 31, 2025)

**Major updates available! See [NEXTJS_FEATURE_UPDATE_DEC_31_2025.md](./NEXTJS_FEATURE_UPDATE_DEC_31_2025.md) for:**

- ✨ **Refine Story & Script** - Edit by prompt functionality
- ✨ **Async Panel Generation** - Non-blocking flow with polling
- ✨ **Character Editing** - Attribute modification and regeneration

