"""API routes for Comic Flow."""
import logging

from bson import ObjectId
from flask import Blueprint, g, jsonify, request

from app.config import Config
from app.controllers.character_controller import CharacterController
from app.controllers.page_controller import PageController
from app.controllers.panel_controller import PanelController
from app.controllers.script_controller import ScriptController
from app.middleware.jwt_auth import require_jwt_auth
from app.middleware.credits import require_credits
from app.services.credit_service import credits
from app.services.mongo_service import MongoService
from app.middleware.limiter import limiter

logger = logging.getLogger("comic_flow.api_router")

api_bp = Blueprint("api", __name__)

script_ctrl = ScriptController()
char_ctrl = CharacterController()
panel_ctrl = PanelController()
page_ctrl = PageController()
mongo = MongoService()

@api_bp.route("/credits/balance", methods=["GET"])
@require_jwt_auth
def get_balance():
    balance = credits.get_user_credits(g.user_id, auth_token=g.user_token)
    return jsonify({
        "credits": balance,
        "user_id": g.user_id,
        "costs": {
            "story": Config.COST_STORY,
            "script": Config.COST_SCRIPT,
            "character_image": Config.COST_IMAGE,
            "panel_image": Config.COST_IMAGE
        }
    })

@api_bp.route("/credits/costs", methods=["GET"])
@require_jwt_auth
def get_costs():
    """Get all current service costs"""
    return jsonify({
        "story": Config.COST_STORY,
        "script": Config.COST_SCRIPT,
        "character_image": Config.COST_IMAGE,
        "panel_image": Config.COST_IMAGE,
        "image_generation": Config.COST_IMAGE 
    })

@api_bp.route("/credits/history", methods=["GET"])
@require_jwt_auth
def get_credit_history():
    # External credit system does not currently support history via this API
    # returning empty list to maintain contract
    return jsonify([])

@api_bp.route("/chat/<project_id>", methods=["GET"])
@require_jwt_auth
def get_chat(project_id):
    messages = mongo.get_chat(project_id)
    for m in messages:
        m["_id"] = str(m["_id"])
        m["project_id"] = str(m["project_id"])
    return jsonify(messages)

@api_bp.route("/project", methods=["POST"])
@require_jwt_auth
def create_project():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "JSON body required"}), 400
        
    user_id = g.user_id # Automatically extracted from Auth token
    concept = data.get("concept")
    if not concept:
        return jsonify({"error": "concept string required in JSON body"}), 400
    result = script_ctrl.create_project_with_story(user_id, concept)
    return jsonify(result), 201


@api_bp.route("/project/<project_id>", methods=["GET"])
@require_jwt_auth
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
@require_jwt_auth
@limiter.limit("5/minute")
@require_credits(Config.COST_STORY)
def generate_story(project_id):
    from app.controllers.story_controller import StoryController
    story_ctrl = StoryController()
    result = story_ctrl.generate_story_from_concept(project_id)
    
    # 2. Deduct ONLY on success
    if result.get("success") is not False:  # Most controllers return success=True
        try:
            credits.deduct_credits_and_log(
                user_id=g.user_id,
                amount=Config.COST_STORY,
                service="Story Generation",
                resource_type="story_generation",
                reference_id=project_id,
                auth_token=g.user_token
            )
        except Exception as err:
            logger.warning("Credit deduction failed after success: %s", err)
            
    return jsonify(result)

@api_bp.route("/story/update/<project_id>", methods=["POST"])
@require_jwt_auth
def update_story(project_id):
    from app.controllers.story_controller import StoryController
    story_ctrl = StoryController()
    data = request.get_json()
    story_text = data.get("story", "")
    result = story_ctrl.update_story(project_id, story_text)
    return jsonify(result)

@api_bp.route("/story/approve/<project_id>", methods=["POST"])
@require_jwt_auth
def approve_story(project_id):
    from app.controllers.story_controller import StoryController
    story_ctrl = StoryController()
    result = story_ctrl.approve_story(project_id)
    return jsonify(result)

@api_bp.route("/story/edit/<project_id>", methods=["POST"])
@require_jwt_auth
@limiter.limit("5/minute")
@require_credits(Config.COST_STORY)
def edit_story(project_id):
    from app.controllers.story_controller import StoryController
    story_ctrl = StoryController()
    data = request.get_json()
    prompt = data.get("prompt", "")
    current_story = data.get("current_story", "")
    result = story_ctrl.edit_story_by_prompt(project_id, prompt, current_story)
    
    # 2. Deduct on success
    if result.get("success") is not False:
        try:
            credits.deduct_credits_and_log(
                user_id=g.user_id,
                amount=Config.COST_STORY,
                service="Story Refinement",
                resource_type="story_refinement",
                reference_id=project_id,
                metadata={"prompt": prompt},
                auth_token=g.user_token
            )
        except Exception as err:
            logger.warning("Credit deduction failed after success: %s", err)
            
    return jsonify(result)

@api_bp.route("/script/generate/<project_id>", methods=["POST"])
@require_jwt_auth
@limiter.limit("5/minute")
@require_credits(Config.COST_SCRIPT)
def generate_script(project_id):
    result = script_ctrl.generate_script(project_id)
    
    # 2. Deduct on success
    if result.get("success") is not False:
        try:
            credits.deduct_credits_and_log(
                user_id=g.user_id,
                amount=Config.COST_SCRIPT,
                service="Script Generation",
                resource_type="script_generation",
                reference_id=project_id,
                auth_token=g.user_token
            )
        except Exception as err:
            logger.warning("Credit deduction failed after success: %s", err)
            
    return jsonify(result)

@api_bp.route("/script/approve/<project_id>", methods=["POST"])
@require_jwt_auth
def approve_script(project_id):
    result = script_ctrl.approve_script(project_id)
    return jsonify(result)

@api_bp.route("/script/update/<project_id>", methods=["POST"])
@require_jwt_auth
def update_script(project_id):
    data = request.get_json()
    script = data.get("script", [])
    result = script_ctrl.update_script(project_id, script)
    return jsonify(result)

@api_bp.route("/script/edit/<project_id>", methods=["POST"])
@require_jwt_auth
@limiter.limit("5/minute")
@require_credits(Config.COST_SCRIPT)
def edit_script(project_id):
    data = request.get_json()
    prompt = data.get("prompt", "")
    result = script_ctrl.edit_script_by_prompt(project_id, prompt)
    
    # 2. Deduct on success
    if result.get("success") is not False:
        try:
            credits.deduct_credits_and_log(
                user_id=g.user_id,
                amount=Config.COST_SCRIPT,
                service="Script Refinement",
                resource_type="script_refinement",
                reference_id=project_id,
                metadata={"prompt": prompt},
                auth_token=g.user_token
            )
        except Exception as err:
            logger.warning("Credit deduction failed after success: %s", err)
            
    return jsonify(result)

@api_bp.route("/script/increase-panels/<project_id>", methods=["POST"])
@require_jwt_auth
def increase_panels(project_id):
    from app.controllers.panel_count_controller import PanelCountController
    panel_count_ctrl = PanelCountController()
    data = request.get_json()
    requested_count = data.get("panel_count", 0)
    result = panel_count_ctrl.request_more_panels(project_id, requested_count)
    return jsonify(result)

@api_bp.route("/characters/generate/<project_id>", methods=["POST"])
@require_jwt_auth
@limiter.limit("5/minute")
def generate_characters(project_id):
    result = char_ctrl.generate_characters_from_script(project_id, user_id=g.user_id, auth_token=g.user_token)
    return jsonify(result)

@api_bp.route("/characters/extract/<project_id>", methods=["POST"])
@require_jwt_auth
def extract_characters(project_id):
    result = char_ctrl.extract_and_create_placeholders(project_id)
    return jsonify(result)

@api_bp.route("/characters/generate-single/<project_id>", methods=["POST"])
@require_jwt_auth
@limiter.limit("10/minute")
@require_credits(Config.COST_IMAGE)
def generate_single_character(project_id):
    data = request.get_json(silent=True) or {}
    char_id = data.get("character_id")
    # Controller now handles success-only deduction internally
    result = char_ctrl.regenerate_character(project_id, char_id, user_id=g.user_id, auth_token=g.user_token)
    return jsonify(result)

@api_bp.route("/characters/<project_id>/<character_id>", methods=["GET"])
@require_jwt_auth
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
@require_jwt_auth
@limiter.limit("10/minute")
@require_credits(Config.COST_IMAGE)
def regenerate_character(project_id, character_id):
    data = request.get_json(silent=True) or {}
    custom_prompt = data.get("prompt") or data.get("description")
    
    # If user provides description instead of full prompt, format it
    if custom_prompt and "comic book character" not in custom_prompt.lower():
        custom_prompt = f"{character_id} comic book character, {custom_prompt}"
    
    # Controller now handles success-only deduction internally
    result = char_ctrl.regenerate_character(project_id, character_id, custom_prompt, user_id=g.user_id, auth_token=g.user_token)
    return jsonify(result)

@api_bp.route("/characters/status/<project_id>/<character_id>", methods=["GET"])
@require_jwt_auth
def get_character_status(project_id, character_id):
    result = char_ctrl.get_character_status(project_id, character_id)
    return jsonify(result)

@api_bp.route("/characters/approve/<project_id>", methods=["POST"])
@require_jwt_auth
def approve_characters(project_id):
    result = char_ctrl.approve_characters(project_id)
    return jsonify(result)

@api_bp.route("/panels/generate/<project_id>", methods=["POST"])
@require_jwt_auth
@limiter.limit("5/minute")
def generate_panels(project_id):
    # 1. Get project to count panels
    project = mongo.get_project(project_id)
    if not project:
        return jsonify({"error": "Project not found"}), 404
    
    script = project.get("script", [])
    panel_count = len(script)
    total_required = panel_count * Config.COST_IMAGE

    # 2. Check credits
    if not credits.check_credits(g.user_id, total_required, auth_token=g.user_token):
        return jsonify({
            "error": "Insufficient credits", 
            "required": total_required,
            "available": credits.get_user_credits(g.user_id, auth_token=g.user_token),
            "needed_per_panel": Config.COST_IMAGE,
            "panel_count": panel_count
        }), 402

    # 3. Start async generation (Deduction will happen per-panel in background)
    result = panel_ctrl.generate_all_panels(project_id, user_id=g.user_id, auth_token=g.user_token)
    return jsonify(result)

@api_bp.route("/panels/edit/<project_id>/<panel_id>", methods=["POST"])
@require_jwt_auth
@limiter.limit("10/minute")
@require_credits(Config.COST_IMAGE)
def edit_panel(project_id, panel_id):
    data = request.get_json()
    prompt = data.get("prompt", "")
    # Controller now handles success-only deduction internally in background
    result = panel_ctrl.regenerate_panel(project_id, panel_id, prompt, user_id=g.user_id, auth_token=g.user_token)
    return jsonify(result)

@api_bp.route("/pdf/generate/<project_id>", methods=["POST"])
@require_jwt_auth
def generate_pdf(project_id):
    """Synchronous PDF generation (backward compatible, may timeout on large comics)"""
    result = page_ctrl.layout_and_stitch(project_id)
    return jsonify(result)

@api_bp.route("/pdf/generate-async/<project_id>", methods=["POST"])
@require_jwt_auth
def generate_pdf_async(project_id):
    """Async PDF generation - returns immediately, use /pdf/status to check progress"""
    result = page_ctrl.generate_pdf_async(project_id)
    return jsonify(result)

@api_bp.route("/pdf/status/<project_id>", methods=["GET"])
@require_jwt_auth
def get_pdf_status(project_id):
    """Check PDF generation status"""
    result = page_ctrl.get_pdf_status(project_id)
    return jsonify(result)

@api_bp.route("/pages/stitch/<project_id>", methods=["POST"])
@require_jwt_auth
def stitch_pages(project_id):
    result = page_ctrl.layout_and_stitch(project_id)
    return jsonify(result)
