# 🆕 NEW FEATURES - Next.js Integration (December 31, 2025)

## 📋 Updates in This Release

### 1. **Refine Story & Script (Edit by Prompt)** ✨
New endpoints to modify your story and script using natural language prompts. This allows users to "Refine" or "Tweak" the AI output.

### 2. **Async Panel Generation** ✨
Panel generation is now asynchronous. The API returns immediately with a `generating` status, and you poll for results.

### 3. **Character Editing** ✨  
Ability to tweak character descriptions and regenerate images.

---

## 📝 Feature: Refine Story & Script (Next.js)

### 1. Edit Story by Prompt
Modify the narrative based on specific user instructions.

**Endpoint:**
```
POST /api/v1/story/edit/{project_id}
```

**TypeScript Implementation:**
```typescript
// lib/api/comicApi.ts

async editStory(projectId: string, prompt: string, currentStory: string) {
  const response = await fetch(`${BASE_URL}/story/edit/${projectId}`, {
    method: 'POST',
    headers: this.authHeaders,
    body: JSON.stringify({
      prompt,
      current_story: currentStory
    }),
  });

  if (!response.ok) throw new Error('Failed to edit story');
  return response.json();
}
```

### 2. Edit Script by Prompt
Regenerate the dialogue, panels, or character assignments in the script.

**Endpoint:**
```
POST /api/v1/script/edit/{project_id}
```

**TypeScript Implementation:**
```typescript
// lib/api/comicApi.ts

async editScript(projectId: string, prompt: string) {
  const response = await fetch(`${BASE_URL}/script/edit/${projectId}`, {
    method: 'POST',
    headers: this.authHeaders,
    body: JSON.stringify({ prompt }),
  });

  if (!response.ok) throw new Error('Failed to edit script');
  return response.json();
}
```

---

## 🎨 Feature: Async Panel Generation

**Endpoint:** `POST /api/v1/panels/generate/{project_id}`

**Handling in Next.js:**
```typescript
const response = await api.generateAllPanels(projectId);
// returns { status: 'generating', panels: [...] }

// Then poll for status:
const status = await api.getPanelStatus(projectId, panelId);
```

---

## 🎨 Feature: Character Editing

**Endpoint:** `POST /api/v1/characters/regenerate/{project_id}/{character_id}`

**Request Body:**
```json
{
  "description": "short blonde hair, blue futuristic suit"
}
```

---

## 💰 Pricing / Credit Flow

- **Story/Script Edits:** 0 Credits (Included with initial generation)
- **Character Regeneration:** 15 Credits
- **Panel Regeneration:** 60 Credits

**Note:** Always check `/credits/balance` before initiating paid operations.
