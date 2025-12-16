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

if not Config.validate():
    raise SystemExit("Missing config – Antigravity asked you above to fix .env")

app.register_blueprint(api_bp, url_prefix="/api/v1")
app.register_blueprint(stream_bp, url_prefix="/api/v1/stream")
app.register_blueprint(panel_bp, url_prefix="/api/v1")
app.register_blueprint(cover_bp, url_prefix="/api/v1")

@app.route("/")
def root():
    return app.send_static_file('index.html')

@app.route('/favicon.ico')
def favicon():
    return app.send_static_file('favicon.ico')

@app.route('/health')
def health():
    return {"status": "healthy", "service": "comic-generator"}, 200


if __name__ == "__main__":
    print("Antigravity Comic Generator - Phase 1 (no knowledge base yet, stream-ready)")
    print("- Story -> Script (editable via prompts, future: LLM streaming/in_stream)")
    print("- Script -> Characters (editable, locked for all panels)")
    print("- Characters -> Panels (editable via prompts, future: Seedream streaming/in_stream)")
    print("- Panels -> Pages (4-5 per page) -> PDF")
    print("- All stored in S3; URLs + chat in MongoDB")
    print("- Antigravity will ASK YOU if any required config is missing.")
    app.run(host="0.0.0.0", port=5000, debug=Config.DEBUG)
