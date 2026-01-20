from flask import Blueprint, request, jsonify, g
from app.controllers.panel_controller import PanelController
from app.middleware.jwt_auth import require_jwt_auth

panel_bp = Blueprint("panel_page", __name__)
panel_ctrl = PanelController()

@panel_bp.route("/panels/generate-page/<project_id>", methods=["POST"])
@require_jwt_auth
def generate_page_panels(project_id):

    """Generate panels for a specific page"""
    data = request.get_json()
    panel_ids = data.get("panel_ids", "").split(",")
    page_num = data.get("page_num", 1)
    
    result = panel_ctrl.generate_page_panels(project_id, panel_ids, page_num)
    return jsonify(result)

@panel_bp.route("/panels/create-placeholders/<project_id>", methods=["POST"])
@require_jwt_auth
def create_panel_placeholders(project_id):
    data = request.get_json()
    panel_ids = data.get("panel_ids", "").split(",")
    result = panel_ctrl.create_panel_placeholders(project_id, panel_ids)
    return jsonify(result)

@panel_bp.route("/panels/regenerate/<project_id>/<panel_id>", methods=["POST"])
@require_jwt_auth
def regenerate_panel(project_id, panel_id):
    """Regenerate a single panel with optional custom prompt"""
    data = request.get_json()
    custom_prompt = data.get("prompt", "")
    
    result = panel_ctrl.regenerate_panel(project_id, panel_id, custom_prompt)
    return jsonify(result)

@panel_bp.route("/panels/status/<project_id>/<panel_id>", methods=["GET"])
@require_jwt_auth
def get_panel_status(project_id, panel_id):
    """Check status of async panel generation"""
    result = panel_ctrl.get_panel_status(project_id, panel_id)
    return jsonify(result)
