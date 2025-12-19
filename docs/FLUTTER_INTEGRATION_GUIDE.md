# Comic Flow API - Flutter Integration Guide

This document provides a comprehensive guide for integrating the **Comic Flow API** (`https://comicflow.xelta.ai`) into a Flutter application. It includes API specifications, Dart model classes, and a service controller.

## 🚀 Base Configuration

- **High-Level URL**: `https://comicflow.xelta.ai`
- **Base API Path**: `https://comicflow.xelta.ai/api/v1`
- **Content-Type**: `application/json`

---

## 🛠️ Flutter Dependencies

Add these to your `pubspec.yaml`:

```yaml
dependencies:
  http: ^1.1.0
  flutter_client_sse: ^1.1.0  # For Story & Script streaming
  path_provider: ^2.1.1       # For PDF downloading
  url_launcher: ^6.2.1        # To open the final PDF
```

---

## 📦 Data Models (Dart)

### Project Model
```dart
class ComicProject {
  final String id;
  final String userId;
  final String status;
  final String concept;
  final String? story;
  final List<dynamic>? script;
  final List<ComicCharacter>? characters;
  final List<ComicPanel>? panels;
  final String? pdfUrl;

  ComicProject({
    required this.id,
    required this.userId,
    required this.status,
    required this.concept,
    this.story,
    this.script,
    this.characters,
    this.panels,
    this.pdfUrl,
  });

  factory ComicProject.fromJson(Map<String, dynamic> json) {
    return ComicProject(
      id: json['_id'],
      userId: json['user_id'],
      status: json['status'],
      concept: json['concept'],
      story: json['story'],
      script: json['script'],
      characters: (json['characters'] as List?)
          ?.map((c) => ComicCharacter.fromJson(c))
          .toList(),
      panels: (json['panels'] as List?)
          ?.map((p) => ComicPanel.fromJson(p))
          .toList(),
      pdfUrl: json['pdf_url'],
    );
  }
}
```

### Character Model
```dart
class ComicCharacter {
  final String characterId;
  final String name;
  final String? description;
  final String? imageUrl;
  final String? thumbUrl;

  ComicCharacter({
    required this.characterId,
    required this.name,
    this.description,
    this.imageUrl,
    this.thumbUrl,
  });

  factory ComicCharacter.fromJson(Map<String, dynamic> json) {
    return ComicCharacter(
      characterId: json['character_id'],
      name: json['name'],
      description: json['description'],
      imageUrl: json['image_url'],
      thumbUrl: json['thumb_url'],
    );
  }
}
```

---

## 📡 API Service (ComicApiService)

```dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:flutter_client_sse/flutter_client_sse.dart';

class ComicApiService {
  static const String baseUrl = "https://comicflow.xelta.ai/api/v1";

  // 1. Create Project
  Future<String> createProject(String userId, String concept) async {
    final response = await http.post(
      Uri.parse('$baseUrl/project'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'user_id': userId, 'concept': concept}),
    );
    if (response.statusCode == 201) {
      return jsonDecode(response.body)['project_id'];
    }
    throw Exception('Failed to create project');
  }

  // 2. Fetch Project State (Resume)
  Future<ComicProject> getProject(String projectId) async {
    final response = await http.get(Uri.parse('$baseUrl/project/$projectId'));
    if (response.statusCode == 200) {
      return ComicProject.fromJson(jsonDecode(response.body));
    }
    throw Exception('Project not found');
  }

  // 3. Story Streaming (SSE)
  Stream<String> streamStory(String projectId) {
    return SSEClient.subscribeToSSE(
      method: SSEMother.GET,
      url: '$baseUrl/stream/story/generate/$projectId',
      header: {},
    ).map((event) {
      final decoded = jsonDecode(event.data ?? '{}');
      return decoded['story'] ?? '';
    });
  }

  // 4. Approve Story
  Future<void> approveStory(String projectId) async {
    await http.post(Uri.parse('$baseUrl/story/approve/$projectId'));
  }

  // 5. Script Generation (SSE)
  Stream<String> streamScript(String projectId) {
    return SSEClient.subscribeToSSE(
      method: SSEMother.GET,
      url: '$baseUrl/stream/script/generate/$projectId',
      header: {},
    ).map((event) {
      final decoded = jsonDecode(event.data ?? '{}');
      return decoded['script'] ?? '';
    });
  }

  // 6. Character Generation (Async Polling)
  Future<void> startCharacterGen(String projectId, String characterId) async {
    await http.post(
      Uri.parse('$baseUrl/characters/generate-single/$projectId'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'character_id': characterId}),
    );
  }

  Future<Map<String, dynamic>> checkCharacterStatus(String projectId, String characterId) async {
    final res = await http.get(Uri.parse('$baseUrl/characters/status/$projectId/$characterId'));
    return jsonDecode(res.body);
  }

  // 7. Panel Generation (Async Polling)
  Future<void> startPanelGen(String projectId, String panelId) async {
    await http.post(
      Uri.parse('$baseUrl/panels/regenerate'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'project_id': projectId, 'panel_id': panelId}),
    );
  }

  Future<Map<String, dynamic>> checkPanelStatus(String panelId) async {
    final res = await http.get(Uri.parse('$baseUrl/panels/$panelId/status'));
    return jsonDecode(res.body);
  }

  // 8. PDF Generation (Async Polling)
  Future<void> startPdfGen(String projectId) async {
    await http.post(Uri.parse('$baseUrl/pdf/generate-async/$projectId'));
  }

  Future<Map<String, dynamic>> checkPdfStatus(String projectId) async {
    final res = await http.get(Uri.parse('$baseUrl/pdf/status/$projectId'));
    return jsonDecode(res.body);
  }
}
```

---

## 🏎️ Integration Workflow & Polling Pattern

Since heavy AI tasks (Characters, Panels, PDF) are asynchronous to avoid 30s timeouts, use this pattern:

### Async Generation Logic
```dart
Future<String?> generateCharacter(String projectId, String charId) async {
  final api = ComicApiService();
  
  // 1. Trigger the background generation
  await api.startCharacterGen(projectId, charId);
  
  // 2. Poll the status endpoint until complete
  while (true) {
    await Future.delayed(Duration(seconds: 3));
    final status = await api.checkCharacterStatus(projectId, charId);
    
    if (status['status'] == 'complete') {
      return status['image_url'];
    }
    if (status['status'] == 'error') {
      throw Exception('Generation failed');
    }
    // Continue polling if 'generating'
  }
}
```

---

## 📝 API Endpoint Reference (Requests/Responses)

### 1. Create Project
- **Endpoint**: `POST /api/v1/project`
- **Request**: `{"user_id": "naman", "concept": "Pirate adventure"}`
- **Response**: `{"project_id": "69439963...", "status": "concept_created"}`

### 2. Story Generation (Stream)
- **Endpoint**: `GET /api/v1/stream/story/generate/{project_id}`
- **SSE Data**: `{"story": "Once upon a time...", "status": "generating"}`

### 3. Character Status
- **Endpoint**: `GET /api/v1/characters/status/{project_id}/{character_id}`
- **Response (Generating)**: `{"status": "generating"}`
- **Response (Complete)**: 
  ```json
  {
    "status": "complete",
    "image_url": "https://pub-xxx.r2.dev/characters/image.png",
    "thumb_url": "https://pub-xxx.r2.dev/characters/thumb.png"
  }
  ```

### 4. PDF Status
- **Endpoint**: `GET /api/v1/pdf/status/{project_id}`
- **Response**: 
  ```json
  {
    "status": "complete",
    "pdf_url": "https://pub-xxx.r2.dev/pdf/comic.pdf",
    "pages": [{"page_number": 1, "panel_ids": ["panel_01", "panel_02"]}]
  }
  ```

---

## 🔒 Security Note
The production API currently does not require JWT for testing. If authentication is added in the future, include the token in the headers of the `ComicApiService`:
```dart
headers: {
  'Content-Type': 'application/json',
  'Authorization': 'Bearer $yourToken'
}
```

Developed by **Antigravity AI Team** 🚀
