# Comic Flow API - Flutter Quick Start (Jan 2026)

This guide provides the minimal code needed to integrate the Comic Flow API into a Flutter app.

## 📦 Dependencies
```yaml
dependencies:
  http: ^1.1.0
  flutter_client_sse: ^1.1.0 # For real-time streaming
  flutter_secure_storage: ^9.0.0 # To store the JWT
```

---

## 🔐 1. Authentication
The API uses **Stateless JWT**. You must include the token in every request.

```dart
// Preferred Header format
Map<String, String> get headers => {
  'Content-Type': 'application/json',
  'Authorization': 'Bearer $myStoredJwt',
};
```

---

## 🚀 2. Create Project
**Endpoint**: `POST /api/v1/project`
*Note: user_id is NOT required in the body!*

```dart
Future<String> startProject(String concept) async {
  final response = await http.post(
    Uri.parse('$apiBase/project'),
    headers: headers,
    body: jsonEncode({'concept': concept}),
  );
  
  if (response.statusCode == 201) {
    return jsonDecode(response.body)['project_id'];
  }
  throw Exception('Failed: ${response.body}');
}
```

---

## 🎭 3. Character Generation (Parallel)
Character generation now runs in background threads to avoid API timeouts.

**Step 1: Extract Placeholders**
```dart
await http.post(Uri.parse('$apiBase/characters/extract/$projectId'), headers: headers);
```

**Step 2: Generate All (Async)**
```dart
await http.post(Uri.parse('$apiBase/characters/generate/$projectId'), headers: headers);
```

**Step 3: Poll Status**
Listen to the project update or poll:
```dart
// GET /api/v1/characters/status/$projectId/$charId
```

---

## 🖼️ 4. Panel Generation (Success-Only Credits)
Generating a whole comic can take time. We use background processing.

```dart
Future<void> triggerPanels(String projectId) async {
  final res = await http.post(
    Uri.parse('$apiBase/panels/generate/$projectId'),
    headers: headers,
  );
  // Returns immediately with {"status": "generating"}
}
```
**Credit Logic**: Credits are deducted **per-panel** as they succeed. If a panel fails, no credit is lost.

---

## 💰 5. Credit Balance
Check the user's current "bank" balance.

```dart
Future<int> getBalance() async {
  final res = await http.get(Uri.parse('$apiBase/credits/balance'), headers: headers);
  return jsonDecode(res.body)['credits'] as int;
}
```

---

## 🌍 Production Endpoint
- **Base URL**: `https://comic.xelta.ai/api/v1`
- **Rate Limit**: 5-10 generations per minute.

---
**Last Updated**: Jan 21, 2026
