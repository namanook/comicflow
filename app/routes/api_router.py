from app.middleware.auth import require_auth
from flask import Blueprint, request, jsonify, g
from app.controllers.script_controller import ScriptController
from app.controllers.character_controller import CharacterController
from app.controllers.panel_controller import PanelController
from app.controllers.page_controller import PageController
from app.services.mongo_service import MongoService

api_bp = Blueprint("api", __name__)

script_ctrl = ScriptController()
char_ctrl = CharacterController()
panel_ctrl = PanelController()
page_ctrl = PageController()
mongo = MongoService()

@api_bp.route("/chat/<project_id>", methods=["GET"])
@require_auth
def get_chat(project_id):
    messages = mongo.get_chat(project_id)
    for m in messages:
        m["_id"] = str(m["_id"])
        m["project_id"] = str(m["project_id"])
    return jsonify(messages)

@api_bp.route("/project", methods=["POST"])
@require_auth
def create_project():
    data = request.get_json()
    user_id = g.user_id # Automatically extracted from Auth token
    concept = data.get("concept")
    if not concept:
        return jsonify({"error": "concept required"}), 400
    result = script_ctrl.create_project_with_story(user_id, concept)
    return jsonify(result), 201


@api_bp.route("/project/<project_id>", methods=["GET"])
@require_auth
def get_project(project_id):
    """Get project by ID - allows frontend to resume after refresh"""
    project = mongo.get_project(project_id)
    if not project:
        return jsonify({"error": "Project not found"}), 404
    # Convert ObjectId to string for JSON serialization
    project["_id"] = str(project["_id"])
    if "user_id" in project:
        project["user_id"] = str(project["user_id"])
    return jsonify(project), 200


# Story endpoints
@api_bp.route("/story/generate/<project_id>", methods=["POST"])
@require_auth
def generate_story(project_id):
    from app.controllers.story_controller import StoryController
    story_ctrl = StoryController()
    result = story_ctrl.generate_story_from_concept(project_id)
    return jsonify(result)

@api_bp.route("/story/update/<project_id>", methods=["POST"])
@require_auth
def update_story(project_id):
    from app.controllers.story_controller import StoryController
    story_ctrl = StoryController()
    data = request.get_json()
    story_text = data.get("story", "")
    result = story_ctrl.update_story(project_id, story_text)
    return jsonify(result)

@api_bp.route("/story/approve/<project_id>", methods=["POST"])
@require_auth
def approve_story(project_id):
    from app.controllers.story_controller import StoryController
    story_ctrl = StoryController()
    result = story_ctrl.approve_story(project_id)
    return jsonify(result)

@api_bp.route("/story/edit/<project_id>", methods=["POST"])
@require_auth
def edit_story(project_id):
    from app.controllers.story_controller import StoryController
    story_ctrl = StoryController()
    data = request.get_json()
    prompt = data.get("prompt", "")
    current_story = data.get("current_story", "")
    result = story_ctrl.edit_story_by_prompt(project_id, prompt, current_story)
    return jsonify(result)

@api_bp.route("/script/generate/<project_id>", methods=["POST"])
@require_auth
def generate_script(project_id):
    result = script_ctrl.generate_script(project_id)
    return jsonify(result)

@api_bp.route("/script/approve/<project_id>", methods=["POST"])
@require_auth
def approve_script(project_id):
    result = script_ctrl.approve_script(project_id)
    return jsonify(result)

@api_bp.route("/script/update/<project_id>", methods=["POST"])
@require_auth
def update_script(project_id):
    data = request.get_json()
    script = data.get("script", [])
    result = script_ctrl.update_script(project_id, script)
    return jsonify(result)

@api_bp.route("/script/edit/<project_id>", methods=["POST"])
@require_auth
def edit_script(project_id):
    data = request.get_json()
    prompt = data.get("prompt", "")
    result = script_ctrl.edit_script_by_prompt(project_id, prompt)
    return jsonify(result)

@api_bp.route("/script/increase-panels/<project_id>", methods=["POST"])
@require_auth
def increase_panels(project_id):
    from app.controllers.panel_count_controller import PanelCountController
    panel_count_ctrl = PanelCountController()
    data = request.get_json()
    requested_count = data.get("panel_count", 0)
    result = panel_count_ctrl.request_more_panels(project_id, requested_count)
    return jsonify(result)

@api_bp.route("/characters/generate/<project_id>", methods=["POST"])
@require_auth
def generate_characters(project_id):
    result = char_ctrl.generate_characters_from_script(project_id)
    return jsonify(result)

@api_bp.route("/characters/extract/<project_id>", methods=["POST"])
@require_auth
def extract_characters(project_id):
    result = char_ctrl.extract_and_create_placeholders(project_id)
    return jsonify(result)

@api_bp.route("/characters/generate-single/<project_id>", methods=["POST"])
@require_auth
def generate_single_character(project_id):
    data = request.get_json(silent=True) or {}
    char_id = data.get("character_id")
    # Reuse regenerate to generate initial image
    result = char_ctrl.regenerate_character(project_id, char_id)
    return jsonify(result)

@api_bp.route("/characters/<project_id>/<character_id>", methods=["GET"])
@require_auth
def get_character_details(project_id, character_id):
    """Get character with editable attributes"""
    project = mongo.get_project(project_id)
    if not project:
        return jsonify({"error": "Project not found"}), 404
    
    chars = project.get("characters", [])
    character = next((c for c in chars if c["character_id"] == character_id), None)
    
    if not character:
        return jsonify({"error": "Character not found"}), 404
    
    # Parse prompt into editable attributes
    prompt = character.get("prompt", "")
    # Example: "Lira comic book character, full body, clear colors"
    # Extract editable part (everything after "comic book character, ")
    
    editable_part = prompt
    if "comic book character," in prompt:
        editable_part = prompt.split("comic book character,", 1)[1].strip()
    
    attributes = {
        "name": character.get("name", character_id),
        "full_prompt": prompt,  # Original full prompt
        "description": editable_part,  # Editable part only
        "status": character.get("status", "unknown"),
        "image_url": character.get("image_url", ""),
        "thumb_url": character.get("thumb_url", "")
    }
    
    return jsonify({
        "character_id": character_id,
        "character": character,
        "attributes": attributes,
        "help": "Modify 'description' and POST to /characters/regenerate with updated text (e.g., 'female warrior, red hair, golden armor')"
    })

@api_bp.route("/characters/regenerate/<project_id>/<character_id>", methods=["POST"])
@require_auth
def regenerate_character(project_id, character_id):
    data = request.get_json(silent=True) or {}
    custom_prompt = data.get("prompt") or data.get("description")
    
    # If user provides description instead of full prompt, format it
    if custom_prompt and "comic book character" not in custom_prompt.lower():
        custom_prompt = f"{character_id} comic book character, {custom_prompt}"
    
    result = char_ctrl.regenerate_character(project_id, character_id, custom_prompt)
    return jsonify(result)

@api_bp.route("/characters/status/<project_id>/<character_id>", methods=["GET"])
@require_auth
def get_character_status(project_id, character_id):
    result = char_ctrl.get_character_status(project_id, character_id)
    return jsonify(result)

@api_bp.route("/characters/approve/<project_id>", methods=["POST"])
@require_auth
def approve_characters(project_id):
    result = char_ctrl.approve_characters(project_id)
    return jsonify(result)

@api_bp.route("/panels/generate/<project_id>", methods=["POST"])
@require_auth
def generate_panels(project_id):
    result = panel_ctrl.generate_all_panels(project_id)
    return jsonify(result)

@api_bp.route("/panels/edit/<project_id>/<panel_id>", methods=["POST"])
@require_auth
def edit_panel(project_id, panel_id):
    data = request.get_json()
    prompt = data.get("prompt", "")
    result = panel_ctrl.regenerate_panel_by_prompt(project_id, panel_id, prompt)
    return jsonify(result)

@api_bp.route("/pdf/generate/<project_id>", methods=["POST"])
@require_auth
def generate_pdf(project_id):
    """Synchronous PDF generation (backward compatible, may timeout on large comics)"""
    result = page_ctrl.layout_and_stitch(project_id)
    return jsonify(result)

@api_bp.route("/pdf/generate-async/<project_id>", methods=["POST"])
@require_auth
def generate_pdf_async(project_id):
    """Async PDF generation - returns immediately, use /pdf/status to check progress"""
    result = page_ctrl.generate_pdf_async(project_id)
    return jsonify(result)

@api_bp.route("/pdf/status/<project_id>", methods=["GET"])
@require_auth
def get_pdf_status(project_id):
    """Check PDF generation status"""
    result = page_ctrl.get_pdf_status(project_id)
    return jsonify(result)

@api_bp.route("/pages/stitch/<project_id>", methods=["POST"])
@require_auth
def stitch_pages(project_id):
    result = page_ctrl.layout_and_stitch(project_id)
    return jsonify(result)
