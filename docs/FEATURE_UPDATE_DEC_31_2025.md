# 🆕 NEW FEATURES - December 31, 2025

## 📋 Updates in This Release

### 1. **Async Panel Generation** ✨
Panel generation no longer blocks HTTP requests. Backend returns immediately with `status: "generating"` and panels are generated in background threads.

### 2. **Refine Story & Script (Edit by Prompt)** ✨
New endpoints to modify your story and script using natural language prompts without losing your current progress.

### 3. **Character Editing** ✨  
New endpoints to view and modify character attributes with simple descriptions.

---

## 📝 Feature: Refine Story & Script

### 1. Edit Story by Prompt
Use this to tweak the story based on user feedback.

**Endpoint:**
```
POST /api/v1/story/edit/{project_id}
```

**Request:**
```json
{
  "prompt": "Make the ending more hopeful and emphasize the hero's courage",
  "current_story": "The original story text goes here..."
}
```

**Flutter Implementation:**
```dart
Future<Map<String, dynamic>> editStory(String projectId, String prompt, String currentStory) async {
  final response = await http.post(
    Uri.parse('$baseUrl/story/edit/$projectId'),
    headers: _getAuthHeaders(),
    body: jsonEncode({
      'prompt': prompt,
      'current_story': currentStory,
    }),
  );
  return jsonDecode(response.body);
}
```

### 2. Edit Script by Prompt
Modify the dialogue or scene descriptions in the generated script.

**Endpoint:**
```
POST /api/v1/script/edit/{project_id}
```

**Request:**
```json
{
  "prompt": "Add more dialogue between Lira and the King in panel 2"
}
```

**Flutter Implementation:**
```dart
Future<Map<String, dynamic>> editScript(String projectId, String prompt) async {
  final response = await http.post(
    Uri.parse('$baseUrl/script/edit/$projectId'),
    headers: _getAuthHeaders(),
    body: jsonEncode({
      'prompt': prompt,
    }),
  );
  return jsonDecode(response.body);
}
```

---

## 🎨 Feature: Async Panel Generation

### Updated API Endpoints

#### 1. Generate All Panels (Async)

**Endpoint:**
```
POST /api/v1/panels/generate/{project_id}
```

**Response (Returns IMMEDIATELY):**
```json
{
  "project_id": "...",
  "status": "generating",
  "message": "Started generating panels in background",
  "panels": [
    {
      "panel_id": "panel_01",
      "status": "generating",
      "image_url": ""
    }
  ]
}
```

#### 2. Check Panel Status (Polling)

**Endpoint:**
```
GET /api/v1/panels/status/{project_id}/{panel_id}
```

---

## 🎨 Feature: Character Editing

#### 1. Get Editable Attributes
**Endpoint:**
```
GET /api/v1/characters/{project_id}/{character_id}
```

#### 2. Regenerate with Description
**Endpoint:**
```
POST /api/v1/characters/regenerate/{project_id}/{character_id}
```
**Body:** `{"description": "red hair, silver armor"}`

---

## 📊 Performance & Pricing

| Operation | Cost (Credits) | Time |
|-----------|----------------|------|
| Story Initial | 40 | ~30s |
| Story Edit | 0 (Included) | ~30s |
| Script Initial | 40 | ~40s |
| Script Edit | 0 (Included) | ~40s |
| Panels (Each) | 60 | ~3m |
| Characters | 15 | ~30s |

**Note:** Text edits are currently included in the initial generation cost to encourage refinement.
