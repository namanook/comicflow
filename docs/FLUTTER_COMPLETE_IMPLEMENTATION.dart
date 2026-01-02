// ============================================================================
// COMIC FLOW - Complete Flutter Implementation Example
// ============================================================================
// This file demonstrates the complete workflow for Comic Flow API integration
// with proper Bearer token authentication using Dio
// ============================================================================

import 'dart:convert';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

// ============================================================================
// 1. CONFIGURATION
// ============================================================================

class ApiConfig {
  static const String baseUrl = 'https://comicflow.xelta.ai/api/v1';
  static const String storageKey = 'comic_session_token';
}

// ============================================================================
// 2. DATA MODELS
// ============================================================================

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
  final String? pdfUrl;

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
    this.pdfUrl,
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
      pdfUrl: json['pdf_url'],
    );
  }
}

class ComicCharacter {
  final String characterId;
  final String name;
  final String? imageUrl;
  final String? thumbUrl;
  final String status;

  ComicCharacter({
    required this.characterId,
    required this.name,
    this.imageUrl,
    this.thumbUrl,
    this.status = 'pending',
  });

  factory ComicCharacter.fromJson(Map<String, dynamic> json) {
    return ComicCharacter(
      characterId: json['character_id'],
      name: json['name'],
      imageUrl: json['image_url'],
      thumbUrl: json['thumb_url'],
      status: json['status'] ?? 'pending',
    );
  }

  bool get isComplete => status == 'complete';
  bool get isGenerating => status == 'generating';
}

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
      userId: json['userId'],
      amount: json['amount'],
      type: json['type'],
      service: json['service'],
      balanceAfter: json['balanceAfter'],
      createdAt: DateTime.parse(json['createdAt']),
    );
  }
}

// ============================================================================
// 3. API SERVICE WITH PROPER AUTHENTICATION
// ============================================================================

class ComicApiService {
  late Dio _dio;
  final FlutterSecureStorage _storage = const FlutterSecureStorage();

  ComicApiService() {
    _dio = Dio(BaseOptions(
      baseUrl: ApiConfig.baseUrl,
      connectTimeout: const Duration(seconds: 30),
      receiveTimeout: const Duration(seconds: 30),
      headers: {
        'Content-Type': 'application/json',
      },
    ));

    // Add interceptor for automatic token injection
    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
        // Get token from secure storage
        final token = await _storage.read(key: ApiConfig.storageKey);
        
        if (token != null && token.isNotEmpty) {
          // Add X-Session-Token header (frontend standard)
          options.headers['X-Session-Token'] = token;
          print('🔑 Token added to request: X-Session-Token ${token.substring(0, 20)}...');
        } else {
          print('⚠️ WARNING: No token found in storage!');
        }
        
        return handler.next(options);
      },
      onResponse: (response, handler) {
        print('✅ Response ${response.statusCode}: ${response.requestOptions.path}');
        return handler.next(response);
      },
      onError: (DioException e, handler) async {
        print('❌ Error ${e.response?.statusCode}: ${e.message}');
        
        if (e.response?.statusCode == 401) {
          print('🚫 Unauthorized - Token may be expired or invalid');
          // Clear token and redirect to login
          await _storage.delete(key: ApiConfig.storageKey);
        }
        
        return handler.next(e);
      },
    ));
  }

  // Save token to secure storage
  Future<void> saveToken(String token) async {
    await _storage.write(key: ApiConfig.storageKey, value: token);
    print('💾 Token saved to secure storage');
  }

  // Get token from secure storage
  Future<String?> getToken() async {
    return await _storage.read(key: ApiConfig.storageKey);
  }

  // Clear token (logout)
  Future<void> clearToken() async {
    await _storage.delete(key: ApiConfig.storageKey);
    print('🗑️ Token cleared from storage');
  }

  // ========== PROJECT ENDPOINTS ==========

  Future<String> createProject(String concept) async {
    try {
      final response = await _dio.post(
        '/project',
        data: {
          'concept': concept,
          // ❌ DO NOT send user_id - it's auto-extracted from token!
        },
      );
      
      return response.data['project_id'];
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  Future<ComicProject> getProject(String projectId) async {
    try {
      final response = await _dio.get('/project/$projectId');
      return ComicProject.fromJson(response.data);
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  // ========== STORY ENDPOINTS ==========

  Future<void> approveStory(String projectId) async {
    try {
      await _dio.post('/story/approve/$projectId');
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  // ========== SCRIPT ENDPOINTS ==========

  Future<void> approveScript(String projectId) async {
    try {
      await _dio.post('/script/approve/$projectId');
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  // ========== CHARACTER ENDPOINTS ==========

  Future<List<ComicCharacter>> extractCharacters(String projectId) async {
    try {
      final response = await _dio.post('/characters/extract/$projectId');
      final List<dynamic> charactersJson = response.data['characters'];
      return charactersJson.map((json) => ComicCharacter.fromJson(json)).toList();
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  Future<void> generateCharacter(String projectId, String characterId) async {
    try {
      await _dio.post(
        '/characters/generate-single/$projectId',
        data: {'character_id': characterId},
      );
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  Future<Map<String, dynamic>> checkCharacterStatus(
    String projectId,
    String characterId,
  ) async {
    try {
      final response = await _dio.get(
        '/characters/status/$projectId/$characterId',
      );
      return response.data;
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  Future<void> approveCharacters(String projectId) async {
    try {
      await _dio.post('/characters/approve/$projectId');
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  // ========== PANEL ENDPOINTS ==========

  Future<void> generateAllPanels(String projectId) async {
    try {
      await _dio.post('/panels/generate/$projectId');
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  // ========== COVER ENDPOINTS ==========

  Future<void> generateCover(String projectId) async {
    try {
      await _dio.post('/cover/generate/$projectId');
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  Future<Map<String, dynamic>> checkCoverStatus(String projectId) async {
    try {
      final response = await _dio.get('/cover/status/$projectId');
      return response.data;
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  // ========== PDF ENDPOINTS ==========

  Future<void> generatePdf(String projectId) async {
    try {
      await _dio.post('/pdf/generate-async/$projectId');
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  Future<Map<String, dynamic>> checkPdfStatus(String projectId) async {
    try {
      final response = await _dio.get('/pdf/status/$projectId');
      return response.data;
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  // ========== 💰 CREDIT ENDPOINTS ==========

  Future<Map<String, dynamic>> getCreditsBalance() async {
    try {
      final response = await _dio.get('/credits/balance');
      return response.data;
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  Future<List<CreditTransaction>> getCreditsHistory() async {
    try {
      final response = await _dio.get('/credits/history');
      final List<dynamic> historyJson = response.data;
      return historyJson.map((json) => CreditTransaction.fromJson(json)).toList();
    } on DioException catch (e) {
      throw _handleError(e);
    }
  }

  // ========== ERROR HANDLING ==========

  String _handleError(DioException e) {
    if (e.response != null) {
      final statusCode = e.response!.statusCode;
      final message = e.response!.data['message'] ?? e.response!.data['error'];
      
      switch (statusCode) {
        case 401:
          return 'Unauthorized: $message. Please login again.';
        case 402:
          return 'Insufficient Credits: $message. Please top up your account.';
        case 404:
          return 'Not Found: Resource does not exist';
        case 500:
          return 'Server Error: Please try again later';
        default:
          return 'Error $statusCode: $message';
      }
    } else {
      return 'Network Error: ${e.message}';
    }
  }
}

// ============================================================================
// 4. COMIC GENERATION WORKFLOW CONTROLLER
// ============================================================================

class ComicWorkflowController extends ChangeNotifier {
  final ComicApiService _api = ComicApiService();

  String? _projectId;
  String? _error;
  bool _isLoading = false;
  String _currentStep = 'idle';
  double _progress = 0.0;
  String _statusMessage = '';

  String? get projectId => _projectId;
  String? get error => _error;
  bool get isLoading => _isLoading;
  String get currentStep => _currentStep;
  double get progress => _progress;
  String get statusMessage => _statusMessage;

  // Set the session token (call this after login)
  Future<void> setToken(String token) async {
    await _api.saveToken(token);
    print('✅ Token configured for API service');
  }

  // Complete comic generation workflow
  Future<String?> generateCompleteComic(String concept) async {
    try {
      _isLoading = true;
      _error = null;
      notifyListeners();

      // ===== STEP 1: CREATE PROJECT =====
      _updateProgress(0.05, 'Creating project...', 'create_project');
      _projectId = await _api.createProject(concept);
      print('📝 Project created: $_projectId');

      // ===== STEP 2: GENERATE STORY =====
      // Note: In production, use SSE stream for real-time updates
      _updateProgress(0.15, 'Generating story...', 'generate_story');
      await Future.delayed(const Duration(seconds: 2)); // Wait for story generation
      await _api.approveStory(_projectId!);
      print('✅ Story approved');

      // ===== STEP 3: GENERATE SCRIPT =====
      _updateProgress(0.30, 'Generating script...', 'generate_script');
      await Future.delayed(const Duration(seconds: 2)); // Wait for script generation
      await _api.approveScript(_projectId!);
      print('✅ Script approved');

      // ===== STEP 4: EXTRACT & GENERATE CHARACTERS =====
      _updateProgress(0.45, 'Extracting characters...', 'extract_characters');
      final characters = await _api.extractCharacters(_projectId!);
      print('👤 Found ${characters.length} characters');

      // Generate each character
      for (int i = 0; i < characters.length; i++) {
        final char = characters[i];
        final charProgress = 0.45 + (0.25 * (i / characters.length));
        _updateProgress(
          charProgress,
          'Generating character ${i + 1}/${characters.length}: ${char.name}',
          'generate_character',
        );

        await _api.generateCharacter(_projectId!, char.characterId);

        // Poll until character is complete
        while (true) {
          await Future.delayed(const Duration(seconds: 3));
          final status = await _api.checkCharacterStatus(_projectId!, char.characterId);

          if (status['status'] == 'complete') {
            print('✅ ${char.name} generated: ${status['image_url']}');
            break;
          } else if (status['status'] == 'error') {
            throw Exception('Character generation failed: ${status['error']}');
          }
        }
      }

      await _api.approveCharacters(_projectId!);
      print('✅ All characters approved');

      // ===== STEP 5: GENERATE PANELS =====
      _updateProgress(0.70, 'Generating panels...', 'generate_panels');
      await _api.generateAllPanels(_projectId!);
      print('✅ Panels generated');

      // ===== STEP 6: GENERATE COVER =====
      _updateProgress(0.85, 'Generating cover...', 'generate_cover');
      await _api.generateCover(_projectId!);

      // Poll cover status
      while (true) {
        await Future.delayed(const Duration(seconds: 5));
        final coverStatus = await _api.checkCoverStatus(_projectId!);

        if (coverStatus['status'] == 'complete') {
          print('✅ Cover generated: ${coverStatus['image_url']}');
          break;
        } else if (coverStatus['status'] == 'error') {
          throw Exception('Cover generation failed');
        }
      }

      // ===== STEP 7: GENERATE PDF =====
      _updateProgress(0.95, 'Generating PDF...', 'generate_pdf');
      await _api.generatePdf(_projectId!);

      // Poll PDF status
      String? pdfUrl;
      while (true) {
        await Future.delayed(const Duration(seconds: 5));
        final pdfStatus = await _api.checkPdfStatus(_projectId!);

        if (pdfStatus['status'] == 'complete') {
          pdfUrl = pdfStatus['pdf_url'];
          print('✅ PDF generated: $pdfUrl');
          break;
        } else if (pdfStatus['status'] == 'error') {
          throw Exception('PDF generation failed');
        }
      }

      _updateProgress(1.0, 'Complete! 🎉', 'complete');
      _isLoading = false;
      notifyListeners();

      return pdfUrl;
    } catch (e) {
      _error = e.toString();
      _isLoading = false;
      _currentStep = 'error';
      notifyListeners();
      print('❌ Workflow error: $e');
      return null;
    }
  }

  void _updateProgress(double progress, String message, String step) {
    _progress = progress;
    _statusMessage = message;
    _currentStep = step;
    notifyListeners();
    print('⏳ [$step] $message (${(progress * 100).toInt()}%)');
  }

  void reset() {
    _projectId = null;
    _error = null;
    _isLoading = false;
    _currentStep = 'idle';
    _progress = 0.0;
    _statusMessage = '';
    notifyListeners();
  }
}

// ============================================================================
// 5. SAMPLE UI SCREENS
// ============================================================================

// Login Screen (to get session token)
class LoginScreen extends StatefulWidget {
  const LoginScreen({Key? key}) : super(key: key);

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _tokenController = TextEditingController();

  void _saveToken() async {
    if (_tokenController.text.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter a session token')),
      );
      return;
    }

    final api = ComicApiService();
    await api.saveToken(_tokenController.text);

    if (!mounted) return;
    Navigator.pushReplacement(
      context,
      MaterialPageRoute(builder: (_) => const ComicGeneratorScreen()),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Comic Flow Login')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Text(
              'Enter Your Session Token',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 20),
            TextField(
              controller: _tokenController,
              decoration: const InputDecoration(
                labelText: 'Session Token',
                hintText: 'sess_NWZhZmEx...',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 20),
            ElevatedButton(
              onPressed: _saveToken,
              child: const Text('Save Token & Continue'),
            ),
            const SizedBox(height: 20),
            const Text(
              'Get your session token from your authentication system',
              style: TextStyle(fontSize: 12, color: Colors.grey),
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }
}

// Comic Generator Screen
class ComicGeneratorScreen extends StatefulWidget {
  const ComicGeneratorScreen({Key? key}) : super(key: key);

  @override
  State<ComicGeneratorScreen> createState() => _ComicGeneratorScreenState();
}

class _ComicGeneratorScreenState extends State<ComicGeneratorScreen> {
  final _conceptController = TextEditingController();
  final _controller = ComicWorkflowController();

  @override
  void dispose() {
    _conceptController.dispose();
    _controller.dispose();
    super.dispose();
  }

  void _generateComic() async {
    if (_conceptController.text.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter a comic concept')),
      );
      return;
    }

    final pdfUrl = await _controller.generateCompleteComic(_conceptController.text);

    if (pdfUrl != null && mounted) {
      showDialog(
        context: context,
        builder: (_) => AlertDialog(
          title: const Text('🎉 Comic Generated!'),
          content: Text('PDF URL: $pdfUrl'),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('OK'),
            ),
          ],
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Generate Comic')),
      body: AnimatedBuilder(
        animation: _controller,
        builder: (context, _) {
          return Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                // Input Field
                TextField(
                  controller: _conceptController,
                  decoration: const InputDecoration(
                    labelText: 'Comic Concept',
                    hintText: 'A superhero discovers their powers...',
                    border: OutlineInputBorder(),
                  ),
                  maxLines: 3,
                  enabled: !_controller.isLoading,
                ),
                const SizedBox(height: 20),

                // Generate Button
                ElevatedButton(
                  onPressed: _controller.isLoading ? null : _generateComic,
                  child: Text(_controller.isLoading ? 'Generating...' : 'Generate Comic'),
                ),
                const SizedBox(height: 40),

                // Progress Indicator
                if (_controller.isLoading) ...[
                  LinearProgressIndicator(value: _controller.progress),
                  const SizedBox(height: 10),
                  Text(
                    _controller.statusMessage,
                    style: const TextStyle(fontSize: 16),
                    textAlign: TextAlign.center,
                  ),
                  Text(
                    '${(_controller.progress * 100).toInt()}%',
                    style: const TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.bold,
                    ),
                    textAlign: TextAlign.center,
                  ),
                ],

                // Error Display
                if (_controller.error != null) ...[
                  const SizedBox(height: 20),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.red[50],
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: Colors.red),
                    ),
                    child: Text(
                      _controller.error!,
                      style: const TextStyle(color: Colors.red),
                    ),
                  ),
                ],

                // Project ID Display
                if (_controller.projectId != null) ...[
                  const SizedBox(height: 20),
                  Text('Project ID: ${_controller.projectId}'),
                ],
              ],
            ),
          );
        },
      ),
    );
  }
}

// ============================================================================
// 6. MAIN APP
// ============================================================================

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  
  // Check if token exists
  final api = ComicApiService();
  final token = await api.getToken();
  
  runApp(MyApp(hasToken: token != null));
}

class MyApp extends StatelessWidget {
  final bool hasToken;

  const MyApp({Key? key, required this.hasToken}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Comic Flow Demo',
      theme: ThemeData(primarySwatch: Colors.blue),
      home: hasToken ? const ComicGeneratorScreen() : const LoginScreen(),
    );
  }
}

// ============================================================================
// USAGE NOTES:
// ============================================================================
/*

1. SETUP:
   Add these dependencies to pubspec.yaml:
   ```yaml
   dependencies:
     dio: ^5.4.0
     flutter_secure_storage: ^9.0.0
   ```

2. GET SESSION TOKEN:
   - User must login through your authentication system
   - Backend creates session in MongoDB (xelta-dev database)
   - Frontend receives session token (e.g., sess_NWZhZmEx...)

3. SAVE TOKEN:
   ```dart
   final api = ComicApiService();
   await api.saveToken('sess_YOUR_TOKEN_HERE');
   ```

4. GENERATE COMIC:
   ```dart
   final controller = ComicWorkflowController();
   final pdfUrl = await controller.generateCompleteComic('My superhero story');
   ```

5. KEY POINTS:
   ✅ Token is automatically added to ALL requests via interceptor
   ✅ user_id is NEVER sent in request body (auto-extracted from token)
   ✅ All 401 errors clear the token automatically
   ✅ Progress tracking shows user what's happening
   ✅ Error handling provides clear messages

6. TESTING:
   - First, test with Postman to get a valid token
   - Use that token in the LoginScreen
   - Generate a comic and verify all steps work

*/
