"""
Comic Flow API - Main Application Entry Point.

This module initializes the Flask application with secure CORS configuration,
registers all blueprints, and provides basic API documentation endpoints.
"""
import logging
import sys
from typing import Any, Dict, Tuple

from flask import Flask, Response, request
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.middleware.proxy_fix import ProxyFix

# Load env before imports that depend on it
load_dotenv()

from app.routes.api_router import api_bp
from app.routes.stream_router import stream_bp
from app.routes.panel_router import panel_bp
from app.routes.cover_router import cover_bp
from app.config import Config
from app.middleware.limiter import init_limiter
from app.services.session import init_db

# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("comic_flow.main")


def create_app() -> Flask:
    """Application factory for creating the Flask app instance."""
    application = Flask(__name__)
    
    # Trust headers from proxy (e.g. Cloudflare, Nginx) for correct IP rate limiting
    application.wsgi_app = ProxyFix(application.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    # Initialize Rate Limiter
    init_limiter(application)

    # Validate Configuration
    if not Config.validate():
        sys.exit(1)

    # Initialize Database Connection
    if not init_db():
        logger.critical("Database connection failed. Exiting.")
        sys.exit(1)

    # Secure CORS configuration using allowed origins from config
    CORS(
        application,
        origins=Config.ALLOWED_ORIGINS,
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization", "X-Session-Token"],
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    )

    # Register blueprints
    application.register_blueprint(api_bp, url_prefix="/api/v1")
    application.register_blueprint(stream_bp, url_prefix="/api/v1/stream")
    application.register_blueprint(panel_bp, url_prefix="/api/v1")
    application.register_blueprint(cover_bp, url_prefix="/api/v1")

    # Add security headers
    @application.after_request
    def add_security_headers(response: Response) -> Response:
        """Add security headers to all responses."""
        csp_policy = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:;"
        )
        response.headers['Content-Security-Policy'] = csp_policy
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        return response

    # Import auth after app creation to avoid circular imports
    from app.middleware.jwt_auth import require_jwt_auth

    @application.route("/")
    @require_jwt_auth
    def root() -> Tuple[Dict[str, Any], int]:
        """API info endpoint for developers."""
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

    from app.middleware.internal_auth import require_internal_service
    
    @application.route('/health')
    def health() -> Tuple[Dict[str, str], int]:
        """Health check endpoint. Sensitive but allows bypass for internal monitoring."""
        # Check 1: Private Internal Key Bypass (for load balancers)
        prov_key = request.headers.get('X-Internal-Key') or request.headers.get('internal-service-key')
        if prov_key and prov_key.strip() == Config.INTERNAL_SERVICE_KEY.strip():
             return {"status": "healthy", "auth": "internal_key"}, 200
             
        # Check 2: Check for JWT without required decorator to avoid auto-401 for local healthcheck probes
        # but we can return status based on it
        token = request.headers.get('Authorization') or request.headers.get('X-Session-Token') or request.cookies.get('token')
        if token:
            return {"status": "healthy", "auth": "jwt_detected"}, 200
            
        # Return 200 for health probe compatibility but label as unauthorized for security visibility
        return {"status": "healthy", "auth": "none", "warning": "Unauthorized access"}, 200

    @application.route('/api/v1/docs')
    @require_jwt_auth
    def api_docs() -> Tuple[Dict[str, Any], int]:
        """API documentation endpoint."""
        return _get_api_documentation(), 200

    return application


def _get_api_documentation() -> Dict[str, Any]:
    """Return API documentation dictionary."""
    return {
        "Comic Flow API Documentation": {
            "base_url": "/api/v1",
            "authentication": "JWT Cookie (token cookie)",
            "endpoints": {
                "POST /project": {
                    "description": "Create new comic project",
                    "body": {"concept": "string"}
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
    }


# Validate config before creating app
if not Config.validate():
    logger.critical("Configuration validation failed. Exiting.")
    sys.exit(1)

app = create_app()


if __name__ == "__main__":
    logger.info("Antigravity Comic Generator - Phase 1 (stream-ready)")
    logger.info("Story -> Script -> Characters -> Panels -> PDF")
    logger.info("All stored in R2; URLs + chat in MongoDB")
    app.run(host="0.0.0.0", port=5000, debug=Config.DEBUG)
