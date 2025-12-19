from flask import Blueprint, request, jsonify, g
from app.controllers.cover_controller import CoverController
from app.middleware.auth import require_auth

cover_bp = Blueprint("cover", __name__)
cover_ctrl = CoverController()

@cover_bp.route("/cover/generate/<project_id>", methods=["POST"])
@require_auth
def generate_cover(project_id):

    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    result = cover_ctrl.generate_cover(project_id, prompt)
    return jsonify(result)

@cover_bp.route("/cover/status/<project_id>", methods=["GET"])
@require_auth
def get_cover_status(project_id):
    result = cover_ctrl.get_cover_status(project_id)
    return jsonify(result)

@cover_bp.route("/cover/approve/<project_id>", methods=["POST"])
@require_auth
def approve_cover(project_id):
    result = cover_ctrl.approve_cover(project_id)
    return jsonify(result)
