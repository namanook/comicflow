# Comic Generation API - Next.js Integration Guide

This API allows you to build a Comic Generation application. It uses a mix of REST endpoints and Server-Sent Events (SSE) for real-time streaming of AI content.

## Base URL
```javascript
const API_BASE = "http://localhost:5000/api/v1";
```

## 1. Project Initialization
Start a new project with a concept.
```javascript
// POST /project
const startProject = async (userId, concept) => {
  const res = await fetch(`${API_BASE}/project`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_id: userId, concept: concept })
  });
  return await res.json(); // Returns { project_id: "..." }
};
```

## 2. Story Generation (Streaming)
The story is generated via AI streaming. Use `EventSource`.

```javascript
import { useState, useEffect } from 'react';

const useStoryStream = (projectId) => {
  const [story, setStory] = useState('');
  const [isComplete, setIsComplete] = useState(false);

  useEffect(() => {
    if (!projectId) return;

    // Connect to SSE Endpoint
    const eventSource = new EventSource(`${API_BASE}/stream/story/generate/${projectId}`);

    eventSource.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data.type === 'chunk') {
        setStory(prev => prev + data.data);
      } else if (data.type === 'complete') {
        setStory(data.data); // Final clean text
        setIsComplete(true);
        eventSource.close();
      } else if (data.type === 'error') {
        console.error("Stream Error", data.data);
        eventSource.close();
      }
    };

    return () => eventSource.close();
  }, [projectId]);

  return { story, isComplete };
};
```

### Approve Story
Once satisfied:
```javascript
// POST /story/approve/[project_id]
await fetch(`${API_BASE}/story/approve/${projectId}`, { method: 'POST' });
```

## 3. Script Generation (Streaming)
Similar to Story, but returns script text chunks. Logic is identical to Story Streaming.
Endpoint: `${API_BASE}/stream/script/generate/${projectId}`

### Parse & Edit Script
After streaming, you get the full JSON-like script.
If you need to edit or re-fetch:
- **Update**: `POST /script/update/${projectId}` body: `{ script: [...] }`
- **Approve**: `POST /script/approve/${projectId}`

## 4. Character Generation
You can stream character generation progress (images appearing one by one).

```javascript
const useCharacterStream = (projectId) => {
  const [characters, setCharacters] = useState([]);

  useEffect(() => {
    const es = new EventSource(`${API_BASE}/stream/characters/generate/${projectId}`);
    
    es.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      if (msg.type === 'character') {
         // msg.data contains { character_id, name, image_url ... }
         setCharacters(prev => [...prev, msg.data]);
      }
    };
    return () => es.close();
  }, [projectId]);
};
```

### Regenerate Character
To fix a specific character:
```javascript
// POST /characters/regenerate/[project_id]/[character_id]
// Body: { prompt: "Make him wear a red hat" }
```

## 5. Panel Generation
We support batch generation (e.g., page by page) to avoid timeouts.
**Note**: This is a standard POST request, not streaming.

```javascript
// POST /panels/generate-page/[project_id]
const generatePage = async (projectId, panelIds, pageNum) => {
   const res = await fetch(`${API_BASE}/panels/generate-page/${projectId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 
         panel_ids: panelIds, // Array of strings (from script)
         page_num: pageNum 
      })
   });
   return await res.json(); // Returns { panels: [ { image_url, ... } ] }
};
```

### Regenerate Panel
```javascript
// POST /panels/regenerate/[project_id]/[panel_id]
// Body: { prompt: "Zoom in on face" }
```

## 6. PDF Export
```javascript
// POST /pdf/generate/[project_id]
// Returns JSON with { pdf_url: "..." }
```
