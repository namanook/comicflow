from flask import Flask
from flask_cors import CORS
from dotenv import load_dotenv
import os

# Load env before imports that depend on it
load_dotenv()

from app.routes.api_router import api_bp
from app.routes.stream_router import stream_bp
from app.routes.panel_router import panel_bp
from app.routes.cover_router import cover_bp
from app.config import Config

app = Flask(__name__)
CORS(app)

# Add security headers to fix CSP issues
@app.after_request
def add_security_headers(response):
    # Allow frontend JavaScript to work
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:;"
    # Enable CORS for all origins
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    return response


if not Config.validate():
    raise SystemExit("Missing config – Antigravity asked you above to fix .env")

app.register_blueprint(api_bp, url_prefix="/api/v1")
app.register_blueprint(stream_bp, url_prefix="/api/v1/stream")
app.register_blueprint(panel_bp, url_prefix="/api/v1")
app.register_blueprint(cover_bp, url_prefix="/api/v1")

from app.middleware.auth import require_auth

# API-only deployment - no frontend
@app.route("/")
@require_auth
def root():
    """API info endpoint for developers"""
    return {
        "service": "Comic Flow API",
        "version": "1.0.0",
        "status": "running",
        "documentation": "/api/v1/docs",
        "health_check": "/health",
        "endpoints": {
            "projects": "/api/v1/project",
            "story": "/api/v1/stream/story/generate/{project_id}",
            "script": "/api/v1/stream/script/generate/{project_id}",
            "characters": "/api/v1/characters/*",
            "panels": "/api/v1/panels/*",
            "pdf": "/api/v1/pdf/*"
        }
    }, 200

@app.route('/health')
@require_auth
def health():
    """Health check endpoint for load balancers"""
    return {"status": "healthy", "service": "comic-generator-api"}, 200

@app.route('/api/v1/docs')
@require_auth
def api_docs():

    """API documentation endpoint"""
    return {
        "Comic Flow API Documentation": {
            "base_url": "/api/v1",
            "authentication": "None (add JWT in production)",
            "endpoints": {
                "POST /project": {
                    "description": "Create new comic project",
                    "body": {"user_id": "string", "concept": "string"}
                },
                "GET /project/{id}": {
                    "description": "Get project by ID"
                },
                "GET /stream/story/generate/{id}": {
                    "description": "Generate story (Server-Sent Events)"
                },
                "POST /story/approve/{id}": {
                    "description": "Approve story and proceed to script"
                },
                "GET /stream/script/generate/{id}": {
                    "description": "Generate script (Server-Sent Events)"
                },
                "POST /script/approve/{id}": {
                    "description": "Approve script and proceed to characters"
                },
                "POST /characters/extract/{id}": {
                    "description": "Extract character names from script"
                },
                "POST /characters/generate-single/{id}": {
                    "description": "Generate single character (async)",
                    "body": {"character_id": "string"}
                },
                "GET /characters/status/{project_id}/{character_id}": {
                    "description": "Poll character generation status"
                },
                "POST /panels/regenerate": {
                    "description": "Generate panel (async)",
                    "body": {"project_id": "string", "panel_id": "string"}
                },
                "GET /panels/{panel_id}/status": {
                    "description": "Poll panel generation status"
                },
                "POST /pdf/generate-async/{id}": {
                    "description": "Generate PDF (async, recommended)"
                },
                "GET /pdf/status/{id}": {
                    "description": "Poll PDF generation status"
                }
            }
        }
    }, 200



if __name__ == "__main__":
    print("Antigravity Comic Generator - Phase 1 (no knowledge base yet, stream-ready)")
    print("- Story -> Script (editable via prompts, future: LLM streaming/in_stream)")
    print("- Script -> Characters (editable, locked for all panels)")
    print("- Characters -> Panels (editable via prompts, future: Seedream streaming/in_stream)")
    print("- Panels -> Pages (4-5 per page) -> PDF")
    print("- All stored in S3; URLs + chat in MongoDB")
    print("- Antigravity will ASK YOU if any required config is missing.")
    app.run(host="0.0.0.0", port=5000, debug=Config.DEBUG)
