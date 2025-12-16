# Comic Generation API - Flutter Integration Guide

This guide explains how to consume the Comic Generator API in a Flutter application, focusing on handling Server-Sent Events (SSE) for real-time AI feedback.

## Dependencies
Recommended packages:
```yaml
dependencies:
  http: ^1.1.0
  flutter_client_sse: ^1.1.0 # Or any SSE client logic
  dio: ^5.4.0 # Optional, but good for POST requests
```

## Base URL
```dart
const String apiBase = "http://localhost:5000/api/v1";
```
*Note: For Android Emulator, use `http://10.0.2.2:5000`.*

---

## 1. Create Project
```dart
Future<String> startProject(String userId, String concept) async {
  final response = await http.post(
    Uri.parse('$apiBase/project'),
    headers: {'Content-Type': 'application/json'},
    body: jsonEncode({'user_id': userId, 'concept': concept}),
  );
  
  if (response.statusCode == 201) {
    return jsonDecode(response.body)['project_id'];
  }
  throw Exception('Failed to start project');
}
```

---

## 2. Story Streaming (SSE)
Use a Stream to listen to real-time text updates.

```dart
import 'package:flutter_client_sse/flutter_client_sse.dart';

Stream<String> streamStory(String projectId) {
  // Returns a stream of text chunks
  return SSEClient.subscribeToSSE(
    method: SSEMother.GET,
    url: '$apiBase/stream/story/generate/$projectId',
    header: {},
  ).map((SSEModel event) {
    final data = jsonDecode(event.data ?? '{}');
    if (data['type'] == 'chunk') {
      return data['data']; // The text fragment
    } else if (data['type'] == 'complete') {
      // Optional: Store full final text
      return ''; 
    }
    return '';
  });
}

// Usage in Widget:
// StreamBuilder<String>(stream: myStoryStream, ...)
// Note: You need to accumulate the chunks manually in a StringBuffer if you want to display the whole text growing.
```

**Approval**:
```dart
await http.post(Uri.parse('$apiBase/story/approve/$projectId'));
```

---

## 3. Script Streaming
Similar to Story, connect to:
`$apiBase/stream/script/generate/$projectId`

The stream events are identical (`type: chunk`).
At the end (`type: complete`), the backend also sends the parsed `panels` JSON in the data field.

---

## 4. Characters
Stream character generation to show cards popping up one by one.

**Endpoint**: `$apiBase/stream/characters/generate/$projectId`

**Event Structure**:
- `type`: `character`
- `data`: 
  ```json
  {
    "character_id": "char_hero",
    "name": "Hero",
    "image_url": "http://...",
    "thumb_url": "http://..."
  }
  ```

**Regenerate Character**:
```dart
Future<Character> regenerateChar(String projectId, String charId, String prompt) async {
  final res = await http.post(
    Uri.parse('$apiBase/characters/regenerate/$projectId/$charId'),
    body: jsonEncode({'prompt': prompt}),
    // ...
  );
  // Returns updated character object
}
```

---

## 5. Panel Generation (Batch)
Since image generation is heavy, we generate Page by Page using a standard (non-streaming) POST request.

```dart
Future<List<Panel>> generatePage(String projectId, List<String> panelIds, int pageNum) async {
  // Join panel IDs with comma
  String idsStr = panelIds.join(',');
  
  final res = await http.post(
    Uri.parse('$apiBase/panels/generate-page/$projectId'),
    headers: {'Content-Type': 'application/json'},
    body: jsonEncode({
      'panel_ids': idsStr,
      'page_num': pageNum
    }),
  );
  
  // Returns { "panels": [ ... ] }
}
```

---

## 6. PDF Generation
```dart
Future<String> generatePdf(String projectId) async {
   final res = await http.post(Uri.parse('$apiBase/pdf/generate/$projectId'));
   return jsonDecode(res.body)['pdf_url'];
}
```
