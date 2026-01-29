# Comic Flow API - Complete Flutter Integration Guide

## 📋 Table of Contents
1. [Overview](#overview)
2. [Authentication & Security](#authentication--security)
3. [Setup & Dependencies](#setup--dependencies)
4. [Data Models](#data-models)
5. [API Service Implementation](#api-service-implementation)
6. [Complete API Reference](#complete-api-reference)
7. [End-to-End Workflow](#end-to-end-workflow)
8. [Error Handling](#error-handling)
9. [Billing & Credit System](#billing--credit-system)
10. [Storage Structure](#storage-structure)

---

## 🎯 Overview

### Base Configuration
- **Production URL**: `https://comicflow.xelta.ai`
- **Base API Path**: `https://comicflow.xelta.ai/api/v1` (Note: Avoid trailing slash)
- **Content-Type**: `application/json` (REQUIRED for all POST requests)
- **Authentication**: Stateless JWT (Bearer Token REQUIRED)
- **Service Billing**: Success-Only Model (Postgres-based transactions)

> [!IMPORTANT]
> **Avoid Double Slashes (`//`)**: Ensure your `baseUrl` is `https://comicflow.xelta.ai/api/v1` (NO trailing slash) and your endpoint calls are `endpoint` (NO leading slash). Double slashes like `api/v1//project` will be BLOCKED by the production Cloudflare WAF.

### Key Features
- ✅ **Stateless Auth**: Verified via JWT signature (High performance/WAF friendly)
- ✅ **Unified Auth**: All endpoints protected with standard Bearer tokens
- ✅ **Auto User Mapping**: `user_id` extracted from JWT (never send manually)
- ✅ **Production Ready**: Optimized for Cloudflare WAF and high concurrency
- ✅ **Real-time Streaming**: SSE for story & script generation
- ✅ **Async Processing**: Background jobs for heavy AI tasks

---

## 🔐 Authentication & Security

### How Authentication Works

```
┌─────────────┐         ┌──────────────┐         ┌─────────────┐
│   Flutter   │         │  Comic API   │         │   Local     │
│     App     │         │   Backend    │         │ (JWT Cache) │
└──────┬──────┘         └──────┬───────┘         └──────┬──────┘
       │                       │                        │
       │ 1. API Request        │                        │
       │ (Bearer Token)        │                        │
       │──────────────────────>│                        │
       │                       │ 2. Decode JWT          │
       │                       │ (No DB lookup req.)    │
       │                       │                        │
       │                       │ 3. Extract User Data   │
       │                       │ (Stateless)            │
       │                       │                        │
       │ 4. Service Response   │                        │
       │ (Auto-mapped user_id) │                        │
       │<──────────────────────│                        │
```

### Authentication Details
- **Protocol**: JSON Web Token (JWT)
- **Security**: HS256 Signed (Stateless)
- **Validation**: Server verifies signature using `JWT_SECRET`. No database round-trip is needed for identity verification, making the API extremely fast.

### Session Token Format
```
sess_NWZhZmExNjQyYWI0NGQ5YTU4NmU4ZTZjN2Q0NmNlZjk...
```

### Important Rules
- ✅ **Include token in ALL requests** - No exceptions
- ✅ **Never send `user_id` in request body** - It's auto-extracted
- ✅ **Store token securely** - Use Flutter Secure Storage
- ✅ **X-Session-Token header is NOT recommended** - Use standard `Authorization: Bearer <token>`
- ❌ **Avoid Double Slashes** - Ensure your Base URL is `https://comicflow.xelta.ai/api/v1` and you call `endpoint` (NOT `/endpoint`). Calling `baseUrl + "/project"` often results in `.../api/v1//project` which is invalid for Cloudflare WAF.

### Global Authentication Headers
You can provide the JWT token using any of the following methods. The backend will automatically check them in this priority order:

**Method 1: Authorization Header (Standard - Preferred)**
```http
Authorization: Bearer <jwt_token>
```
*Also supports raw token: `Authorization: <jwt_token>`*

**Method 2: Cookie (Browser/WebView - Seamless)**
```http
Cookie: token=<jwt_token>;
```
*Also supports `accessToken`, `jwt`, `authToken` cookie names.*

**Method 3: X-Session-Token (Legacy Compatibility)**
```http
X-Session-Token: <jwt_token>
```

**All methods are supported!** The backend extracts the `user_id` automatically from the token. Never send `user_id` manually in the request body.

---

## 💳 Billing & Credit System

The Comic Flow API uses a **"Success-Only"** credit model. Users are only charged when AI content is successfully generated and delivered to storage.

### 1. Credit Costs
| Operation | Cost (Credits) | Deduction Logic | Resource Type |
|-----------|----------------|----------------|---------------|
| **Story Generation** | 40 | Deducted after story creation | `story_generation` |
| **Story Refinement** | 40 | Deducted after successful edit | `story_refinement` |
| **Script Generation** | 40 | Deducted after script creation | `script_generation` |
| **Script Refinement** | 40 | Deducted after successful edit | `script_refinement` |
| **Character Image** | 1000 | **Success-Only**: After R2 Upload | `image_generation` |
| **Panel Image** | 1000 | **Success-Only**: After R2 Upload | `image_generation` |
| **Comic Cover** | 1000 | **Success-Only**: After R2 Upload | `image_generation` |

### 2. Implementation Flow (Atomic Postgres)
The credit system is now integrated directly into the backend using **PostgreSQL** with Row-Level Locking. This ensures 100% accurate balance tracking and prevents double-spending.

```mermaid
sequenceDiagram
    participant App as Flutter App
    participant API as Comic Flow Backend
    participant DB as Postgres (autocrop_db)

    App->>API: POST /api/v1/story/generate/id
    API->>API: Verify User JWT (Stateless)
    API->>DB: SELECT balance FROM user_credit_balances
    API->>API: Logic: Is balance >= 40?
    API->>API: Generate Story (AI)
    API->>DB: BEGIN TRANSACTION (Debit 40)
    API->>DB: INSERT credit_transactions (Ledger)
    API->>DB: COMMIT
    API-->>App: Return Story (Success)
```

### 3. Success-Only Deductions
- **Image Generation**: For **Character**, **Panel**, and **Cover** generation, credits are deducted ONLY after the image is successfully uploaded to R2 Cloud Storage.
- **Fail-Safe**: If the AI detects sensitive content or the cloud upload fails, **no credits are deducted**. 
- **Retry Logic**: If you encounter a 402 error, the frontend should immediately prompt the user to top-up, as the API performs an upfront balance check before initiating heavy AI tasks.

### 11. Credit Balance
Check current user balance and service costs.

**Endpoint**: `GET /credits/balance`

**Response** (200):
```json
{
  "credits": 5400,
  "user_id": "user_123",
  "costs": {
    "story": 40,
    "script": 40,
    "character_image": 1000,
    "panel_image": 1000
  }
}
```

### 12. Credit Costs
Retrieve all current service costs (useful for UI dialogs).

**Endpoint**: `GET /credits/costs`

**Response** (200):
```json
{
  "story": 40,
  "script": 40,
  "character_image": 1000,
  "panel_image": 1000,
  "image_generation": 1000
}
```

### 13. Transaction History
Lists recent credit activities.
**Endpoint:** `GET /api/v1/credits/history`  
**Headers:** `Authorization: Bearer <token>`  
**Response:** `List<CreditTransaction>`

### 5. Insufficient Credits (402 Error)
If a user's balance is lower than the required amount, the API returns:
- **Status Code**: `402 Payment Required`
- **Body**: 
```json
{
  "success": false,
  "message": "Insufficient credits",
  "required": 1000,
  "available": 50,
  "error_code": "INSUFFICIENT_CREDITS"
}
```


---

## �🛠️ Setup & Dependencies

### pubspec.yaml
```yaml
dependencies:
  flutter:
    sdk: flutter
  
  # HTTP & Networking
  http: ^1.1.0
  
  # Server-Sent Events (SSE)
  flutter_client_sse: ^1.1.0
  
  # Secure Storage
  flutter_secure_storage: ^9.0.0
  
  # State Management (optional)
  provider: ^6.1.1
  
  # File Operations
  path_provider: ^2.1.1
  url_launcher: ^6.2.1
```

### Installation
```bash
flutter pub add http flutter_client_sse flutter_secure_storage provider path_provider url_launcher
```

---

## 📦 Data Models

### lib/models/comic_project.dart
```dart
class ComicProject {
  final String id;
  final String userId;
  final String status;
  final String concept;
  final String? story;
  final bool storyApproved;
  final List<ScriptPanel>? script;
  final bool scriptApproved;
  final List<ComicCharacter>? characters;
  final bool charactersApproved;
  final List<ComicPanel>? panels;
  final CoverData? cover;
  final String? pdfUrl;
  final String? pdfStatus;

  ComicProject({
    required this.id,
    required this.userId,
    required this.status,
    required this.concept,
    this.story,
    this.storyApproved = false,
    this.script,
    this.scriptApproved = false,
    this.characters,
    this.charactersApproved = false,
    this.panels,
    this.cover,
    this.pdfUrl,
    this.pdfStatus,
  });

  factory ComicProject.fromJson(Map<String, dynamic> json) {
    return ComicProject(
      id: json['_id'] ?? json['project_id'],
      userId: json['user_id'],
      status: json['status'],
      concept: json['concept'],
      story: json['story'],
      storyApproved: json['story_approved'] ?? false,
      script: (json['script'] as List?)
          ?.map((s) => ScriptPanel.fromJson(s))
          .toList(),
      scriptApproved: json['script_approved'] ?? false,
      characters: (json['characters'] as List?)
          ?.map((c) => ComicCharacter.fromJson(c))
          .toList(),
      charactersApproved: json['characters_approved'] ?? false,
      panels: (json['panels'] as List?)
          ?.map((p) => ComicPanel.fromJson(p))
          .toList(),
      cover: json['cover'] != null ? CoverData.fromJson(json['cover']) : null,
      pdfUrl: json['pdf_url'],
      pdfStatus: json['pdf_status'],
    );
  }
}
```

### lib/models/comic_character.dart
```dart
class ComicCharacter {
  final String characterId;
  final String name;
  final String? description;
  final String? prompt;
  final String? imageUrl;
  final String? thumbUrl;
  final String status;
  final String? error;

  ComicCharacter({
    required this.characterId,
    required this.name,
    this.description,
    this.prompt,
    this.imageUrl,
    this.thumbUrl,
    this.status = 'pending',
    this.error,
  });

  factory ComicCharacter.fromJson(Map<String, dynamic> json) {
    return ComicCharacter(
      characterId: json['character_id'],
      name: json['name'],
      description: json['description'],
      prompt: json['prompt'],
      imageUrl: json['image_url'],
      thumbUrl: json['thumb_url'],
      status: json['status'] ?? 'pending',
      error: json['error'],
    );
  }

  bool get isGenerating => status == 'generating';
  bool get isComplete => status == 'complete';
  bool get hasError => status == 'error';
}
```

class CreditTransaction {
  final String id;
  final String userId;
  final int amount;
  final String type;
  final String service;
  final int balanceAfter;
  final DateTime createdAt;

  CreditTransaction({
    required this.id,
    required this.userId,
    required this.amount,
    required this.type,
    required this.service,
    required this.balanceAfter,
    required this.createdAt,
  });

  factory CreditTransaction.fromJson(Map<String, dynamic> json) {
    return CreditTransaction(
      id: json['_id'],
      userId: json['userId'] ?? json['user_id'],
      amount: json['amount'],
      type: json['type'],
      service: json['service'],
      balanceAfter: json['balanceAfter'] ?? json['balance_after'],
      createdAt: DateTime.parse(json['createdAt'] ?? json['created_at']),
    );
  }
}

### lib/models/script_panel.dart
```dart
class ScriptPanel {
  final String panelId;
  final String description;
  final String dialogue;
  final List<String> characters;

  ScriptPanel({
    required this.panelId,
    required this.description,
    required this.dialogue,
    required this.characters,
  });

  factory ScriptPanel.fromJson(Map<String, dynamic> json) {
    return ScriptPanel(
      panelId: json['panel_id'],
      description: json['description'],
      dialogue: json['dialogue'],
      characters: List<String>.from(json['characters'] ?? []),
    );
  }
}
```

### lib/models/comic_panel.dart
```dart
class ComicPanel {
  final String panelId;
  final String? imageUrl;
  final String? thumbUrl;
  final String? prompt;
  final String status;
  final String? error;

  ComicPanel({
    required this.panelId,
    this.imageUrl,
    this.thumbUrl,
    this.prompt,
    this.status = 'pending',
    this.error,
  });

  factory ComicPanel.fromJson(Map<String, dynamic> json) {
    return ComicPanel(
      panelId: json['panel_id'],
      imageUrl: json['image_url'],
      thumbUrl: json['thumb_url'],
      prompt: json['prompt'],
      status: json['status'] ?? 'pending',
      error: json['error'],
    );
  }

  bool get isGenerating => status == 'generating';
  bool get isComplete => status == 'complete';
  bool get hasError => status == 'error';
}
```

### lib/models/cover_data.dart
```dart
class CoverData {
  final String status;
  final String? imageUrl;
  final String? thumbUrl;
  final String? prompt;
  final bool approved;
  final String? error;

  CoverData({
    required this.status,
    this.imageUrl,
    this.thumbUrl,
    this.prompt,
    this.approved = false,
    this.error,
  });

  factory CoverData.fromJson(Map<String, dynamic> json) {
    return CoverData(
      status: json['status'],
      imageUrl: json['image_url'],
      thumbUrl: json['thumb_url'],
      prompt: json['prompt'],
      approved: json['approved'] ?? false,
      error: json['error'],
    );
  }

  bool get isGenerating => status == 'generating';
  bool get isComplete => status == 'complete';
  bool get hasError => status == 'error';
}
```

---

## 📡 API Service Implementation

### lib/services/comic_api_service.dart
```dart
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:flutter_client_sse/flutter_client_sse.dart';

class ComicApiService {
  static const String baseUrl = "https://comicflow.xelta.ai/api/v1";
  final String bearerToken;

  ComicApiService({required this.bearerToken});

  // Helper to build auth headers (using X-Session-Token)
  Map<String, String> get _authHeaders => {
    'Content-Type': 'application/json',
    'Authorization': 'Bearer $bearerToken',  // Now uses standard Bearer token
  };

  // Error handling helper
  void _handleError(http.Response response) {
    if (response.statusCode == 401) {
      throw Exception('Unauthorized: Token expired or invalid');
    } else if (response.statusCode == 404) {
      throw Exception('Not Found: Resource does not exist');
    } else if (response.statusCode >= 500) {
      throw Exception('Server Error: Please try again later');
    } else if (response.statusCode != 200 && response.statusCode != 201) {
      throw Exception('Error ${response.statusCode}: ${response.body}');
    }
  }

  // === PROJECT MANAGEMENT ===

  Future<String> createProject(String concept) async {
    final response = await http.post(
      Uri.parse('$baseUrl/project'),
      headers: _authHeaders,
      body: jsonEncode({'concept': concept}),
    );
    
    _handleError(response);
    return jsonDecode(response.body)['project_id'];
  }

  Future<ComicProject> getProject(String projectId) async {
    final response = await http.get(
      Uri.parse('$baseUrl/project/$projectId'),
      headers: _authHeaders,
    );
    
    _handleError(response);
    return ComicProject.fromJson(jsonDecode(response.body));
  }

  // === STORY GENERATION ===

  Stream<String> streamStory(String projectId) {
    return SSEClient.subscribeToSSE(
      method: SSERequestType.GET,
      url: '$baseUrl/stream/story/generate/$projectId',
      header: {'Authorization': 'Bearer $bearerToken'},
    ).map((event) {
      try {
        final decoded = jsonDecode(event.data ?? '{}');
        if (decoded['type'] == 'chunk') {
          return decoded['data'] as String;
        } else if (decoded['type'] == 'complete') {
          return decoded['data'] as String;
        }
        return '';
      } catch (e) {
        return '';
      }
    }).where((data) => data.isNotEmpty);
  }

  Future<void> approveStory(String projectId) async {
    final response = await http.post(
      Uri.parse('$baseUrl/story/approve/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
  }

  Future<Map<String, dynamic>> editStory(String projectId, String prompt) async {
    final response = await http.post(
      Uri.parse('$baseUrl/story/edit/$projectId'),
      headers: _authHeaders,
      body: jsonEncode({'prompt': prompt}),
    );
    _handleError(response);
    return jsonDecode(response.body);
  }

  // === SCRIPT GENERATION ===

  Stream<Map<String, dynamic>> streamScript(String projectId) {
    return SSEClient.subscribeToSSE(
      method: SSERequestType.GET,
      url: '$baseUrl/stream/script/generate/$projectId',
      header: {'Authorization': 'Bearer $bearerToken'},
    ).map((event) {
      return jsonDecode(event.data ?? '{}');
    });
  }

  Future<void> approveScript(String projectId) async {
    final response = await http.post(
      Uri.parse('$baseUrl/script/approve/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
  }

  Future<Map<String, dynamic>> editScript(String projectId, String prompt) async {
    final response = await http.post(
      Uri.parse('$baseUrl/script/edit/$projectId'),
      headers: _authHeaders,
      body: jsonEncode({'prompt': prompt}),
    );
    _handleError(response);
    return jsonDecode(response.body);
  }

  // === CHARACTER MANAGEMENT ===

  Future<List<ComicCharacter>> extractCharacters(String projectId) async {
    final response = await http.post(
      Uri.parse('$baseUrl/characters/extract/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
    
    final data = jsonDecode(response.body);
    return (data['characters'] as List)
        .map((c) => ComicCharacter.fromJson(c))
        .toList();
  }

  Future<void> startCharacterGen(String projectId, String characterId) async {
    final response = await http.post(
      Uri.parse('$baseUrl/characters/generate-single/$projectId'),
      headers: _authHeaders,
      body: jsonEncode({'character_id': characterId}),
    );
    _handleError(response);
  }

  Future<Map<String, dynamic>> checkCharacterStatus(
    String projectId,
    String characterId,
  ) async {
    final response = await http.get(
      Uri.parse('$baseUrl/characters/status/$projectId/$characterId'),
      headers: _authHeaders,
    );
    _handleError(response);
    return jsonDecode(response.body);
  }

  Future<void> regenerateCharacter(
    String projectId,
    String characterId, {
    String? customPrompt,
  }) async {
    final body = customPrompt != null ? {'prompt': customPrompt} : {};
    final response = await http.post(
      Uri.parse('$baseUrl/characters/regenerate/$projectId/$characterId'),
      headers: _authHeaders,
      body: jsonEncode(body),
    );
    _handleError(response);
  }

  Future<void> approveCharacters(String projectId) async {
    final response = await http.post(
      Uri.parse('$baseUrl/characters/approve/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
  }

  // === PANEL GENERATION ===

  Future<void> generateAllPanels(String projectId) async {
    final response = await http.post(
      Uri.parse('$baseUrl/panels/generate/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
  }

  Future<void> regeneratePanel(
    String projectId,
    String panelId, {
    String? customPrompt,
  }) async {
    final body = customPrompt != null ? {'prompt': customPrompt} : {};
    final response = await http.post(
      Uri.parse('$baseUrl/panels/regenerate/$projectId/$panelId'),
      headers: _authHeaders,
      body: jsonEncode(body),
    );
    _handleError(response);
  }

  Future<Map<String, dynamic>> checkPanelStatus(
    String projectId,
    String panelId,
  ) async {
    final response = await http.get(
      Uri.parse('$baseUrl/panels/status/$projectId/$panelId'),
      headers: _authHeaders,
    );
    _handleError(response);
    return jsonDecode(response.body);
  }

  // === COVER GENERATION ===

  Future<void> generateCover(String projectId, {String? customPrompt}) async {
    final body = customPrompt != null ? {'prompt': customPrompt} : {};
    final response = await http.post(
      Uri.parse('$baseUrl/cover/generate/$projectId'),
      headers: _authHeaders,
      body: jsonEncode(body),
    );
    _handleError(response);
  }

  Future<CoverData> checkCoverStatus(String projectId) async {
    final response = await http.get(
      Uri.parse('$baseUrl/cover/status/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
    return CoverData.fromJson(jsonDecode(response.body));
  }

  Future<void> approveCover(String projectId) async {
    final response = await http.post(
      Uri.parse('$baseUrl/cover/approve/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
  }

  // === PDF GENERATION ===

  Future<void> startPdfGen(String projectId) async {
    final response = await http.post(
      Uri.parse('$baseUrl/pdf/generate-async/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
  }

  Future<Map<String, dynamic>> checkPdfStatus(String projectId) async {
    final response = await http.get(
      Uri.parse('$baseUrl/pdf/status/$projectId'),
      headers: _authHeaders,
    );
    _handleError(response);
    return jsonDecode(response.body);
  }

  // ========== 💰 CREDIT SYSTEM ==========

  // Check current balance
  Future<Map<String, dynamic>> getCreditsBalance() async {
    final response = await http.get(
      Uri.parse('$baseUrl/credits/balance'),
      headers: _authHeaders,
    );
    _handleError(response);
    return jsonDecode(response.body); // returns {"credits": 5000, "user_id": "..."}
  }

  // Get transaction history (last 50)
  Future<List<CreditTransaction>> getCreditsHistory() async {
    final response = await http.get(
      Uri.parse('$baseUrl/credits/history'),
      headers: _authHeaders,
    );
    _handleError(response);
    final List<dynamic> data = jsonDecode(response.body);
    return data.map((item) => CreditTransaction.fromJson(item)).toList();
  }
}

```

---

## 📖 Complete API Reference

### 1. Create Project

**Endpoint**: `POST /api/v1/project`

**Request Headers**:
```
Content-Type: application/json
Authorization: Bearer sess_NWZhZmEx...
```

**Request Body**:
```json
{
  "concept": "A superhero discovers their powers in Times Square"
}
```

**Response** (201):
```json
{
  "project_id": "69452c2fb9a5cde5f8a59c7d"
}
```

**Notes**:
- ❌ **Do NOT send `user_id`** - It's auto-extracted from token
- ✅ Only send `concept`

---

### 2. Get Project

**Endpoint**: `GET /api/v1/project/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
{
  "_id": "69452c2fb9a5cde5f8a59c7d",
  "user_id": "692403bd956fdfc6228647a4",
  "status": "story_pending_approval",
  "concept": "A superhero discovers their powers in Times Square",
  "story": "On a rain-slicked 6 train platform...",
  "story_approved": false,
  "script": null,
  "script_approved": false,
  "characters": null,
  "characters_approved": false,
  "panels": null,
  "cover": null,
  "pdf_url": null,
  "pdf_status": null
}
```

---

### 3. Stream Story Generation

**Endpoint**: `GET /api/v1/stream/story/generate/{project_id}` (SSE)

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**SSE Events**:
```
data: {"type": "chunk", "data": "On"}

data: {"type": "chunk", "data": " a"}

data: {"type": "chunk", "data": " rain"}

data: {"type": "chunk", "data": "-slicked"}

data: {"type": "complete", "data": "On a rain-slicked 6 train platform, Emma Rivera felt the flicker..."}
```

---

### 4. Approve Story

**Endpoint**: `POST /api/v1/story/approve/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
{
  "approved": true,
  "project_id": "69452c2fb9a5cde5f8a59c7d"
}
```

---

### 5. Stream Script Generation

**Endpoint**: `GET /api/v1/stream/script/generate/{project_id}` (SSE)

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**SSE Events**:
```
data: {"type": "progress", "current": 1, "total": 12}

data: {"type": "panel", "data": {"panel_id": "panel_01", "description": "...", "dialogue": "...", "characters": ["Emma"]}}

data: {"type": "complete", "data": {"panels": [...], "min_panels": 12}}
```

---

### 6. Approve Script

**Endpoint**: `POST /api/v1/script/approve/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
{
  "approved": true,
  "project_id": "69452c2fb9a5cde5f8a59c7d"
}
```

---

### 7. Extract Characters

**Endpoint**: `POST /api/v1/characters/extract/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
{
  "project_id": "69452c2fb9a5cde5f8a59c7d",
  "characters": [
    {
      "character_id": "Emma",
      "name": "Emma",
      "description": null,
      "prompt": null,
      "image_url": null,
      "thumb_url": null,
      "status": "pending"
    },
    {
      "character_id": "Villain",
      "name": "Villain",
      "status": "pending"
    }
  ]
}
```

---

### 8. Generate Character (Async)

**Endpoint**: `POST /api/v1/characters/generate-single/{project_id}`

**Request Headers**:
```
Content-Type: application/json
Authorization: Bearer sess_NWZhZmEx...
```

**Request Body**:
```json
{
  "character_id": "Emma"
}
```

**Response** (200):
```json
{
  "status": "generating",
  "message": "Character generation started"
}
```

---

### 9. Check Character Status

**Endpoint**: `GET /api/v1/characters/status/{project_id}/{character_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response (Generating)**:
```json
{
  "character_id": "Emma",
  "status": "generating"
}
```

**Response (Complete)**:
```json
{
  "character_id": "Emma",
  "status": "complete",
  "image_url": "https://pub-bcb54cc0223593a8f751faa29df2e541.r2.dev/uploads/2025-12-19/output/143015_Emma.png",
  "thumb_url": "https://pub-bcb54cc0223593a8f751faa29df2e541.r2.dev/uploads/2025-12-19/thumbnails/143015_Emma_thumb.png"
}
```

---

### 10. Approve Characters

**Endpoint**: `POST /api/v1/characters/approve/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
{
  "status": "approved"
}
```

---

### 11. Generate All Panels

**Endpoint**: `POST /api/v1/panels/generate/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
{
  "project_id": "69452c2fb9a5cde5f8a59c7d",
  "panels": [...],
  "status": "generating",
  "message": "Started generating 12 panels in background"
}
```

---

### 12. Check Panel Status

**Endpoint**: `GET /api/v1/panels/status/{project_id}/{panel_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response (Complete)**:
```json
{
  "panel_id": "panel_01",
  "status": "complete",
  "image_url": "https://pub-xxx.r2.dev/uploads/2025-12-19/output/143020_panel_01.png",
  "thumb_url": "https://pub-xxx.r2.dev/uploads/2025-12-19/thumbnails/143020_panel_01_thumb.png"
}
```

---

### 13. Generate Cover

**Endpoint**: `POST /api/v1/cover/generate/{project_id}`

**Request Headers**:
```
Content-Type: application/json
Authorization: Bearer sess_NWZhZmEx...
```

**Request Body (Optional)**:
```json
{
  "prompt": "Epic superhero cover with dramatic lighting"
}
```

**Response** (200):
```json
{
  "status": "generating",
  "message": "Cover generation started"
}
```

---

### 14. Check Cover Status

**Endpoint**: `GET /api/v1/cover/status/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response (Complete)**:
```json
{
  "status": "complete",
  "image_url": "https://pub-xxx.r2.dev/uploads/2025-12-19/output/161430_cover_69452c2f.png",
  "thumb_url": "https://pub-xxx.r2.dev/uploads/2025-12-19/thumbnails/161430_cover_69452c2f_thumb.png",
  "approved": false
}
```

---

### 15. Generate PDF

**Endpoint**: `POST /api/v1/pdf/generate-async/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
{
  "status": "generating",
  "message": "PDF generation started"
}
```

---

### 16. Check PDF Status

**Endpoint**: `GET /api/v1/pdf/status/{project_id}`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response (Complete)**:
```json
{
  "project_id": "69452c2fb9a5cde5f8a59c7d",
  "status": "complete",
  "pdf_url": "https://pub-xxx.r2.dev/uploads/2025-12-19/output/161500_comic_69452c2f.pdf",
  "pages": [
    {
      "page_number": 1,
      "panel_ids": ["panel_01", "panel_02", "panel_03", "panel_04"]
    }
  ]
}
```

---

### 17. Get Credits Balance

**Endpoint**: `GET /api/v1/credits/balance`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
{
  "credits": 5000,
  "user_id": "692403bd956fdfc6228647a4"
}
```

---

### 18. Get Credits History

**Endpoint**: `GET /api/v1/credits/history`

**Request Headers**:
```
Authorization: Bearer sess_NWZhZmEx...
```

**Response** (200):
```json
[
  {
    "id": "txn_123",
    "user_id": "692403bd956fdfc6228647a4",
    "type": "purchase",
    "amount": 10000,
    "description": "Credit pack purchase",
    "timestamp": "2025-12-19T10:00:00Z"
  },
  {
    "id": "txn_124",
    "user_id": "692403bd956fdfc6228647a4",
    "type": "deduction",
    "amount": -500,
    "description": "Story generation",
    "timestamp": "2025-12-19T10:05:00Z"
  }
]
```

---

## 🔄 End-to-End Workflow

### Complete Comic Generation Flow

```dart
class ComicGenerationWorkflow {
  final ComicApiService api;
  String? projectId;

  ComicGenerationWorkflow({required String sessionToken})
      : api = ComicApiService(bearerToken: sessionToken);

  Future<void> generateCompleteComic(String concept) async {
    try {
      // === STEP 1: CREATE PROJECT ===
      print('📝 Creating project...');
      projectId = await api.createProject(concept);
      print('✅ Project created: $projectId');

      // === STEP 2: GENERATE STORY ===
      print('\n📖 Generating story...');
      String fullStory = '';
      await for (final chunk in api.streamStory(projectId!)) {
        fullStory += chunk;
        print('Story chunk: $chunk');
      }
      print('✅ Story complete: ${fullStory.length} characters');

      // Approve story
      await api.approveStory(projectId!);
      print('✅ Story approved');

      // === STEP 3: GENERATE SCRIPT ===
      print('\n📜 Generating script...');
      List<ScriptPanel> script = [];
      await for (final event in api.streamScript(projectId!)) {
        if (event['type'] == 'panel') {
          script.add(ScriptPanel.fromJson(event['data']));
          print('Panel ${script.length}:${event['data']['description']}');
        } else if (event['type'] == 'complete') {
          print('✅ Script complete: ${script.length} panels');
          break;
        }
      }

      // Approve script
      await api.approveScript(projectId!);
      print('✅ Script approved');

      // === STEP 4: EXTRACT & GENERATE CHARACTERS ===
      print('\n👤 Extracting characters...');
      final characters = await api.extractCharacters(projectId!);
      print('✅ Found ${characters.length} characters');

      for (var char in characters) {
        print('\n🎨 Generating character: ${char.name}');
        await api.startCharacterGen(projectId!, char.characterId);

        // Poll until complete
        while (true) {
          await Future.delayed(Duration(seconds: 3));
          final status = await api.checkCharacterStatus(
            projectId!,
            char.characterId,
          );

          if (status['status'] == 'complete') {
            print('✅ ${char.name} ready: ${status['image_url']}');
            break;
          } else if (status['status'] == 'error') {
            print('❌ ${char.name} failed: ${status['error']}');
            break;
          } else {
            print('⏳ Generating ${char.name}...');
          }
        }
      }

      // Approve characters
      await api.approveCharacters(projectId!);
      print('\n✅ All characters approved');

      // === STEP 5: GENERATE PANELS ===i mean
      print('\n🖼️ Generating all panels...');
      await api.generateAllPanels(projectId!);

      // Poll panels (check first panel as indicator)
      while (true) {
        await Future.delayed(Duration(seconds: 5));
        final status = await api.checkPanelStatus(projectId!, 'panel_01');

        if (status['status'] == 'complete') {
          print('✅ All panels complete');
          break;
        } else {
          print('⏳ Generating panels...');
        }
      }

      // === STEP 6: GENERATE COVER ===
      print('\n📕 Generating cover...');
      await api.generateCover(projectId!);

      while (true) {
        await Future.delayed(Duration(seconds: 5));
        final cover = await api.checkCoverStatus(projectId!);

        if (cover.isComplete) {
          print('✅ Cover ready: ${cover.imageUrl}');
          await api.approveCover(projectId!);
          break;
        } else if (cover.hasError) {
          print('❌ Cover failed: ${cover.error}');
          break;
        }
      }

      // === STEP 7: GENERATE PDF ===
      print('\n📄 Generating PDF...');
      await api.startPdfGen(projectId!);

      while (true) {
        await Future.delayed(Duration(seconds: 5));
        final status = await api.checkPdfStatus(projectId!);

        if (status['status'] == 'complete') {
          print('✅ PDF ready: ${status['pdf_url']}');
          print('\n🎉 Comic generation complete!');
          return;
        } else if (status['status'] == 'error') {
          print('❌ PDF failed: ${status['error']}');
          return;
        }
      }
    } catch (e) {
      print('❌ Error: $e');
      rethrow;
    }
  }
}
```

### Usage Example
```dart
Future<void> main() async {
  final sessionToken = 'sess_NWZhZmEx...'; // From your login system
  final workflow = ComicGenerationWorkflow(sessionToken: sessionToken);

  await workflow.generateCompleteComic(
    'A superhero discovers their powers in Times Square'
  );
}
```

---

## 🚨 Error Handling

### Error Response Format
```json
{
  "error": "Token expired or invalid"
}
```

### Common HTTP Status Codes
- **200**: Success
- **201**: Resource created
- **401**: Unauthorized (invalid/expired token)
- **402**: Payment Required (insufficient credits)
- **404**: Resource not found
- **500**: Server error

### Flutter Error Handling Pattern
```dart
try {
  final projectId = await api.createProject(concept);
} on Exception catch (e) {
  if (e.toString().contains('401') || e.toString().contains('Session expired')) {
    // Token expired - logout and redirect to login
    await logout();
    Navigator.pushReplacementNamed(context, '/login');
  } else if (e.toString().contains('402') || e.toString().contains('Insufficient credits')) {
    // Insufficient credits - show top-up dialog
    showErrorDialog('Insufficient credits. Please top up your account.');
  } else if (e.toString().contains('500') || e.toString().contains('Server error')) {
    // Server error - show retry dialog
    showErrorDialog('Server error. Please try again.');
  } else {
    // Other errors
    showErrorDialog(e.toString());
  }
}
```

---

## 📁 Storage Structure

### R2 Bucket Organization
```
uploads/
└── 2025-12-19/                    # Date-based folder
    ├── output/                     # Generated content
    │   ├── 143015_Emma.png         # Character (HHMMSS_name)
    │   ├── 143020_panel_01.png     # Panel (HHMMSS_panelId)
    │   ├── 161430_cover_69452.png  # Cover (HHMMSS_cover_projectId)
    │   └── 161500_comic_69452.pdf  # PDF (HHMMSS_comic_projectId)
    └── thumbnails/                 # Auto-generated thumbnails
        ├── 143015_Emma_thumb.png
        ├── 143020_panel_01_thumb.png
        └── 161430_cover_69452_thumb.png
```

### URL Format
```
https://pub-bcb54cc0223593a8f751faa29df2e541.r2.dev/uploads/2025-12-19/output/143015_Emma.png
```

### Benefits
- ✅ **Date-organized**: Easy to find assets by date
- ✅ **Descriptive names**: Human-readable filenames
- ✅ **Timestamped**: No naming conflicts
- ✅ **Auto-thumbnails**: Optimized for mobile display

---

## 🔐 Security Best Practices

### 1. Secure Token Storage
```dart
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class AuthService {
  final storage = FlutterSecureStorage();

  Future<void> saveToken(String token) async {
    await storage.write(key: 'session_token', value: token);
  }

  Future<String?> getToken() async {
    return await storage.read(key: 'session_token');
  }

  Future<void> deleteToken() async {
    await storage.delete(key: 'session_token');
  }
}
```

### 2. Token Validation
```dart
Future<bool> validateToken(String token) async {
  try {
    final api = ComicApiService(bearerToken: token);
    await api.getProject('test'); // This will fail if token is invalid
    return true;
  } catch (e) {
    return false;
  }
}
```

### 3. Auto-Logout on 401
```dart
class ComicApiService {
  // ... existing code ...

  void _handleError(http.Response response) {
    if (response.statusCode == 401) {
      // Trigger logout
      onUnauthorized?.call();
      throw Exception('Session expired. Please login again.');
    } else if (response.statusCode == 402) {
      throw Exception('Insufficient credits. Please top up your account.');
    }
    // ... rest of error handling
  }

  void _handleDioError(DioException error) {
    if (error.response != null) {
      if (error.response!.statusCode == 401) {
        onUnauthorized?.call();
        throw Exception('Session expired. Please login again.');
      } else if (error.response!.statusCode == 402) {
        throw Exception('Insufficient credits. Please top up your account.');
      }
    }
    // ... rest of error handling
  }
}
```

---

## 📱 Sample UI Integration

### Project Creation Screen
```dart
class CreateProjectScreen extends StatefulWidget {
  @override
  _CreateProjectScreenState createState() => _CreateProjectScreenState();
}

class _CreateProjectScreenState extends State<CreateProjectScreen> {
  final _conceptController = TextEditingController();
  bool _isLoading = false;
  String? _error;

  Future<void> _createProject() async {
    if (_conceptController.text.trim().isEmpty) return;

    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final token = await AuthService().getToken();
      final api = ComicApiService(bearerToken: token!);
      
      final projectId = await api.createProject(_conceptController.text);
      
      // Navigate to story generation
      Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => StoryGenerationScreen(projectId: projectId),
        ),
      );
    } catch (e) {
      setState(() {
        _error = e.toString();
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('Create Comic')),
      body: Padding(
        padding: EdgeInsets.all(16),
        child: Column(
          children: [
            TextField(
              controller: _conceptController,
              decoration: InputDecoration(
                labelText: 'Comic Concept',
                hintText: 'Describe your comic story...',
              ),
              maxLines: 4,
            ),
            SizedBox(height: 16),
            if (_error != null)
              Text(_error!, style: TextStyle(color: Colors.red)),
            SizedBox(height: 16),
            ElevatedButton(
              onPressed: _isLoading ? null : _createProject,
              child: _isLoading
                  ? CircularProgressIndicator()
                  : Text('Generate Comic'),
            ),
          ],
        ),
      ),
    );
  }
}
```

---

## 🎯 Quick Reference

### Authentication Checklist
- [ ] Get session token from login system
- [ ] Store token securely with FlutterSecureStorage
- [ ] Include token in Authorization header for ALL requests
- [ ] Never send `user_id` in request body
- [ ] Handle 401 errors by redirecting to login

### Workflow Checklist
- [ ] 1. Create Project → Get `project_id`
- [ ] 2. Generate Story (SSE) → Approve
- [ ] 3. Generate Script (SSE) → Approve
- [ ] 4. Extract Characters → Generate each → Approve all
- [ ] 5. Generate Panels (async) → Poll status
- [ ] 6. Generate Cover (async) → Poll status → Approve
- [ ] 7. Generate PDF (async) → Poll status → Download

### Polling Pattern
```dart
while (true) {
  await Future.delayed(Duration(seconds: 3));
  final status = await api.checkStatus(...);
  
  if (status['status'] == 'complete') break;
  if (status['status'] == 'error') throw Exception(...);
}
```

---

**Developed by Antigravity AI Team** 🚀

**Contact**: matchbestsoftwareaiml@gmail.com

**Last Updated**: January 28, 2026
