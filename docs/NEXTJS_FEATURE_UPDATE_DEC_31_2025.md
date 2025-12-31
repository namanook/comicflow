# 🆕 NEW FEATURES - Next.js Integration (December 31, 2025)

## 📋 Updates in This Release

### 1. **Async Panel Generation** ✨
Panel generation no longer blocks HTTP requests. Backend returns immediately with `status: "generating"` and panels are generated in background threads.

### 2. **Character Editing** ✨  
New endpoints to view and modify character attributes with simple descriptions.

---

## 🎨 Feature 1: Async Panel Generation for Next.js

### Changes from Previous Version

**❌ OLD Behavior (Deprecated):**
- Panel generation blocked for 2-6 minutes
- Frontend would timeout waiting for response
- No way to show progress

**✅ NEW Behavior:**
- POST `/panels/generate/{project_id}` returns IMMEDIATELY
- Returns panels with `status: "generating"`
- Frontend MUST poll `/panels/status/{project_id}/{panel_id}` to check progress
- Shows real-time progress to users

---

### Updated API Service Methods

#### Add These Methods to `ComicApiService` Class

```typescript
// lib/api/comicApi.ts

export class ComicApiService {
  // ... existing methods ...

  // NEW: Generate All Panels (Async - Returns Immediately)
  async generateAllPanels(projectId: string): Promise<{
    status: string;
    message: string;
    panels: ComicPanel[];
  }> {
    const response = await fetch(`${BASE_URL}/panels/generate/${projectId}`, {
      method: 'POST',
      headers: this.authHeaders,
    });

    if (!response.ok) {
      throw new Error('Failed to start panel generation');
    }

    return response.json();
  }

  // NEW: Check Panel Status (For Polling)
  async getPanelStatus(projectId: string, panelId: string): Promise<{
    panel_id: string;
    status: 'generating' | 'complete' | 'error';
    image_url?: string;
    thumb_url?: string;
    error?: string;
    panel: ComicPanel;
  }> {
    const response = await fetch(
      `${BASE_URL}/panels/status/${projectId}/${panelId}`,
      { headers: this.authHeaders }
    );

    if (!response.ok) {
      throw new Error('Failed to get panel status');
    }

    return response.json();
  }

  // NEW: Wait for All Panels to Complete (Helper Method)
  async waitForAllPanels(
    projectId: string,
    panelIds: string[],
    onProgress?: (completed: number, total: number) => void
  ): Promise<ComicPanel[]> {
    const completedPanels: ComicPanel[] = [];
    const pendingPanels = new Set(panelIds);

    while (pendingPanels.size > 0) {
      // Wait 5 seconds before checking again
      await new Promise(resolve => setTimeout(resolve, 5000));

      // Check each pending panel
      for (const panelId of Array.from(pendingPanels)) {
        try {
          const status = await this.getPanelStatus(projectId, panelId);

          if (status.status === 'complete') {
            completedPanels.push(status.panel);
            pendingPanels.delete(panelId);

            // Report progress
            onProgress?.(completedPanels.length, panelIds.length);
          } else if (status.status === 'error') {
            console.error(`Panel ${panelId} failed:`, status.error);
            pendingPanels.delete(panelId);
          }
        } catch (error) {
          console.error(`Error checking panel ${panelId}:`, error);
        }
      }
    }

    return completedPanels;
  }
}
```

---

### Updated TypeScript Types

Add to `types/comic.ts`:

```typescript
export interface ComicPanel {
  panel_id: string;
  image_url?: string;
  thumb_url?: string;
  prompt?: string;
  status?: 'generating' | 'complete' | 'error';
  error?: string | null;
}

export interface PanelGenerationResponse {
  project_id: string;
  status: 'generating';
  message: string;
  panels: ComicPanel[];
}
```

---

### React Hook with Async Panel Support

Update `hooks/useComicGeneration.ts`:

```typescript
'use client';

import { useState, useCallback } from 'react';
import { ComicApiService } from '@/lib/api/comicApi';
import type { ComicPanel } from '@/types/comic';

export function useComicGeneration(sessionToken: string) {
  const [api] = useState(() => new ComicApiService(sessionToken));
  
  // Panel states
  const [panels, setPanels] = useState<ComicPanel[]>([]);
  const [panelProgress, setPanelProgress] = useState<{
    completed: number;
    total: number;
  }>({ completed: 0, total: 0 });
  const [isPanelGenerating, setIsPanelGenerating] = useState(false);

  // Generate Panels with Progress Tracking
  const generatePanels = useCallback(async (projectId: string) => {
    setIsPanelGenerating(true);
    
    try {
      // 1. Start generation (returns immediately)
      const response = await api.generateAllPanels(projectId);
      
      const panelIds = response.panels.map(p => p.panel_id);
      setPanelProgress({ completed: 0, total: panelIds.length });
      
      // 2. Wait for all panels with progress updates
      const completedPanels = await api.waitForAllPanels(
        projectId,
        panelIds,
        (completed, total) => {
          setPanelProgress({ completed, total });
        }
      );
      
      setPanels(completedPanels);
      return completedPanels;
      
    } catch (error) {
      console.error('Panel generation error:', error);
      throw error;
    } finally {
      setIsPanelGenerating(false);
    }
  }, [api]);

  return {
    // ... other existing methods ...
    panels,
    panelProgress,
    isPanelGenerating,
    generatePanels,
  };
}
```

---

### Next.js Component with Real-time Progress

```typescript
'use client';

import { useState } from 'react';
import { useComicGeneration } from '@/hooks/useComicGeneration';
import Image from 'next/image';

export default function PanelGenerationPage({ projectId }: { projectId: string }) {
  const sessionToken = 'sess_YOUR_TOKEN';
  
  const {
    panels,
    panelProgress,
    isPanelGenerating,
    generatePanels,
  } = useComicGeneration(sessionToken);

  const handleGeneratePanels = async () => {
    try {
      const completedPanels = await generatePanels(projectId);
      alert(`✅ ${completedPanels.length} panels generated successfully!`);
    } catch (error) {
      alert(`❌ Panel generation failed: ${error.message}`);
    }
  };

  const progressPercent = panelProgress.total > 0
    ? (panelProgress.completed / panelProgress.total) * 100
    : 0;

  return (
    <div className="max-w-6xl mx-auto p-6">
      <h1 className="text-3xl font-bold mb-6">Panel Generation</h1>

      {/* Progress Bar */}
      {isPanelGenerating && (
        <div className="mb-6">
          <div className="flex justify-between mb-2">
            <span className="text-sm font-medium">
              Generating Panels...
            </span>
            <span className="text-sm font-medium">
              {panelProgress.completed} / {panelProgress.total}
            </span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-4">
            <div
              className="bg-blue-600 h-4 rounded-full transition-all duration-300"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>
      )}

      {/* Generate Button */}
      <button
        onClick={handleGeneratePanels}
        disabled={isPanelGenerating}
        className="bg-blue-600 text-white px-6 py-3 rounded-lg disabled:opacity-50 mb-6"
      >
        {isPanelGenerating ? 'Generating...' : 'Generate Panels'}
      </button>

      {/* Panel Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
        {panels.map((panel) => (
          <div
            key={panel.panel_id}
            className="border rounded-lg overflow-hidden"
          >
            {panel.image_url ? (
              <Image
                src={panel.thumb_url || panel.image_url}
                alt={panel.panel_id}
                width={300}
                height={300}
                className="w-full h-auto"
              />
            ) : (
              <div className="w-full aspect-square bg-gray-100 animate-pulse flex items-center justify-center">
                <span className="text-gray-400">Loading...</span>
              </div>
            )}
            <div className="p-2 bg-gray-50">
              <p className="text-sm font-medium text-center">
                {panel.panel_id}
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
```

---

## 🎨 Feature 2: Character Editing for Next.js

### New API Service Methods

Add to `ComicApiService` class:

```typescript
// lib/api/comicApi.ts

export class ComicApiService {
  // ... existing methods ...

  // NEW: Get Character Details with Editable Attributes
  async getCharacterDetails(projectId: string, characterId: string): Promise<{
    character_id: string;
    character: ComicCharacter;
    attributes: {
      name: string;
      full_prompt: string;
      description: string;  // Editable part only
      status: string;
      image_url: string;
      thumb_url: string;
    };
    help: string;
  }> {
    const response = await fetch(
      `${BASE_URL}/characters/${projectId}/${characterId}`,
      { headers: this.authHeaders }
    );

    if (!response.ok) {
      throw new Error('Failed to get character details');
    }

    return response.json();
  }

  // ENHANCED: Regenerate Character with Simple Description
  async regenerateCharacter(
    projectId: string,
    characterId: string,
    description: string  // Just the description, not full prompt!
  ): Promise<{ status: string; message: string }> {
    const response = await fetch(
      `${BASE_URL}/characters/regenerate/${projectId}/${characterId}`,
      {
        method: 'POST',
        headers: this.authHeaders,
        body: JSON.stringify({ description }),  // Backend auto-formats!
      }
    );

    if (!response.ok) {
      throw new Error('Failed to regenerate character');
    }

    return response.json();
  }

  // NEW: Wait for Character to Complete
  async waitForCharacter(
    projectId: string,
    characterId: string
  ): Promise<ComicCharacter> {
    while (true) {
      await new Promise(resolve => setTimeout(resolve, 3000));

      const status = await this.checkCharacterStatus(projectId, characterId);

      if (status.status === 'complete') {
        return status.character;
      } else if (status.status === 'error') {
        throw new Error(status.error || 'Character generation failed');
      }
    }
  }
}
```

---

### Character Editing Component

```typescript
'use client';

import { useState, useEffect } from 'react';
import { ComicApiService } from '@/lib/api/comicApi';
import Image from 'next/image';

interface CharacterEditModalProps {
  projectId: string;
  characterId: string;
  sessionToken: string;
  onClose: () => void;
  onSuccess: (updatedCharacter: any) => void;
}

export function CharacterEditModal({
  projectId,
  characterId,
  sessionToken,
  onClose,
  onSuccess,
}: CharacterEditModalProps) {
  const [api] = useState(() => new ComicApiService(sessionToken));
  
  const [isLoading, setIsLoading] = useState(true);
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [characterData, setCharacterData] = useState<any>(null);
  const [description, setDescription] = useState('');

  // Load character details
  useEffect(() => {
    loadCharacterDetails();
  }, []);

  const loadCharacterDetails = async () => {
    try {
      const details = await api.getCharacterDetails(projectId, characterId);
      setCharacterData(details);
      setDescription(details.attributes.description);
      setIsLoading(false);
    } catch (error) {
      console.error('Failed to load character:', error);
      setIsLoading(false);
    }
  };

  const handleRegenerate = async () => {
    setIsRegenerating(true);

    try {
      // Start regeneration
      await api.regenerateCharacter(projectId, characterId, description);

      // Wait for completion
      const updatedCharacter = await api.waitForCharacter(projectId, characterId);

      // Success!
      alert(`✅ ${characterId} regenerated successfully!`);
      onSuccess(updatedCharacter);
      onClose();
    } catch (error) {
      alert(`❌ Regeneration failed: ${error.message}`);
      setIsRegenerating(false);
    }
  };

  if (isLoading) {
    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center">
        <div className="bg-white rounded-lg p-6">
          <div className="animate-spin h-8 w-8 border-4 border-blue-600 border-t-transparent rounded-full" />
        </div>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-lg max-w-2xl w-full max-h-[90vh] overflow-y-auto">
        <div className="p-6">
          {/* Header */}
          <h2 className="text-2xl font-bold mb-4">
            Edit {characterId}
          </h2>

          {/* Current Image */}
          {characterData?.attributes.image_url && (
            <div className="mb-6">
              <p className="text-sm font-medium mb-2">Current Character:</p>
              <div className="border rounded-lg overflow-hidden">
                <Image
                  src={characterData.attributes.image_url}
                  alt={characterId}
                  width={400}
                  height={400}
                  className="w-full h-auto"
                />
              </div>
            </div>
          )}

          {/* Editable Description */}
          <div className="mb-6">
            <label className="block text-sm font-medium mb-2">
              Character Description:
            </label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="female warrior, red hair, golden armor"
              className="w-full p-3 border rounded-lg resize-none"
              rows={4}
            />
            <p className="text-xs text-gray-500 mt-1">
              Describe hair, clothing, expression, pose, etc.
            </p>
          </div>

          {/* Action Buttons */}
          <div className="flex justify-end gap-3">
            <button
              onClick={onClose}
              disabled={isRegenerating}
              className="px-4 py-2 border rounded-lg hover:bg-gray-50 disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              onClick={handleRegenerate}
              disabled={isRegenerating || !description.trim()}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
            >
              {isRegenerating ? (
                <span className="flex items-center gap-2">
                  <div className="animate-spin h-4 w-4 border-2 border-white border-t-transparent rounded-full" />
                  Regenerating...
                </span>
              ) : (
                'Regenerate'
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
```

---

### Usage in Parent Component

```typescript
'use client';

import { useState } from 'react';
import { CharacterEditModal } from '@/components/CharacterEditModal';

export default function CharactersPage({ projectId }: { projectId: string }) {
  const [editingCharacter, setEditingCharacter] = useState<string | null>(null);
  const [characters, setCharacters] = useState<any[]>([]);

  return (
    <div>
      {/* Character Grid */}
      <div className="grid grid-cols-3 gap-4">
        {characters.map((char) => (
          <div key={char.character_id}>
            <img src={char.thumb_url} alt={char.name} />
            <button onClick={() => setEditingCharacter(char.character_id)}>
              Edit Character
            </button>
          </div>
        ))}
      </div>

      {/* Edit Modal */}
      {editingCharacter && (
        <CharacterEditModal
          projectId={projectId}
          characterId={editingCharacter}
          sessionToken={sessionToken}
          onClose={() => setEditingCharacter(null)}
          onSuccess={(updated) => {
            // Update character in UI
            setCharacters(chars =>
              chars.map(c =>
                c.character_id === updated.character_id ? updated : c
              )
            );
          }}
        />
      )}
    </div>
  );
}
```

---

## ⚠️ Migration Guide

### Breaking Changes

**Panel Generation Response Format Changed:**

Before (v1.0):
```typescript
// ❌ OLD - Won't work anymore
const response = await api.generateAllPanels(projectId);
const panels = response.panels; // Images will be empty!
showPanels(panels); // UI shows blank
```

After (v2.0):
```typescript
// ✅ NEW - Required approach
// 1. Start generation
const response = await api.generateAllPanels(projectId);
const panelIds = response.panels.map(p => p.panel_id);

// 2. Wait for completion with progress
const completedPanels = await api.waitForAllPanels(
  projectId,
  panelIds,
  (completed, total) => {
    console.log(`Progress: ${completed}/${total}`);
  }
);

// 3. Show completed panels
showPanels(completedPanels);
```

---

## 📊 Performance Benchmarks

| Operation | Time | Notes |
|-----------|------|-------|
| Character Generation | ~25-30s | Single character |
| Panel Generation | ~3 min/panel | 8 panels = ~24 min total |
| Cover Generation | ~25-30s | Single image |
| PDF Generation | ~10-20s | Full comic assembly |

**Note:** Panels take longer due to complex prompts and BytePlus sensitive content retry logic (up to 4 attempts).

---

## 🔧 Complete Updated Workflow (2025)

```typescript
async function generateCompleteComic(
  api: ComicApiService,
  concept: string
): Promise<string> {
  // 1. Create Project
  const projectId = await api.createProject(concept);

  // 2. Generate & Approve Story (SSE)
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

  // 3. Generate & Approve Script (SSE)
  await new Promise((resolve, reject) => {
    api.streamScript(
      projectId,
      (chunk) => console.log('Script:', chunk),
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
    await api.waitForCharacter(projectId, char.character_id);
  }
  
  // 5. (OPTIONAL) Edit character if needed
  await api.regenerateCharacter(
    projectId,
    'Lira',
    'female knight, red hair, silver armor'
  );
  await api.waitForCharacter(projectId, 'Lira');
  
  await api.approveCharacters(projectId);

  // 6. Generate Panels (NEW ASYNC FLOW)
  const panelResponse = await api.generateAllPanels(projectId);
  const panelIds = panelResponse.panels.map(p => p.panel_id);
  
  const completedPanels = await api.waitForAllPanels(
    projectId,
    panelIds,
    (completed, total) => {
      console.log(`Panels: ${completed}/${total}`);
    }
  );
  
  console.log(`✅ All ${completedPanels.length} panels generated!`);

  // 7. Generate Cover
  await api.startCoverGen(projectId);
  await api.waitForCover(projectId);
  await api.approveCover(projectId);

  // 8. Generate PDF
  await api.startPdfGen(projectId);
  
  while (true) {
    await new Promise(resolve => setTimeout(resolve, 5000));
    const status = await api.checkPdfStatus(projectId);
    
    if (status.status === 'complete') {
      return status.pdf_url!;
    }
  }
}
```

---

## 📚 Additional Resources

- **GitHub Repo:** https://github.com/matchbest-group/comic-flow
- **Support:** nmatchbestsoftwareaiml@gmail.com
- **Production API:** https://comicflow.xelta.ai

---

**Last Updated: December 31, 2025**  
**Version: 2.0.0**  
**Breaking Changes: Yes (See Migration Guide)**
