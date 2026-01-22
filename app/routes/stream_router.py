"""Streaming routes for real-time generation via Server-Sent Events."""
import json
import logging

from flask import Blueprint, Response, g, stream_with_context

from app.config import Config
from app.middleware.jwt_auth import require_jwt_auth
from app.middleware.credits import require_credits
from app.services.credit_service import credits
from app.services.mongo_service import MongoService
from app.middleware.limiter import limiter

logger = logging.getLogger("comic_flow.stream_router")

stream_bp = Blueprint("stream", __name__)

@stream_bp.route("/script/generate/<project_id>", methods=["GET"])
@require_jwt_auth
@limiter.limit("5/minute")
@require_credits(Config.COST_SCRIPT)
def stream_script_generation(project_id):

    """Server-Sent Events endpoint for real-time script generation"""
    def generate():
        try:
            mongo = MongoService()
            project = mongo.get_project(project_id)
            if not project:
                yield f"data: {json.dumps({'type': 'error', 'message': 'Project not found'})}\n\n"
                return
            
            from app.controllers.script_controller import ScriptController
            script_ctrl = ScriptController()
            
            # Stream script generation
            event = None
            for event in script_ctrl.generate_script_stream(project["story"]):
                yield f"data: {json.dumps(event)}\n\n"
            
            # Save to DB when complete
            if event and event.get("type") == "complete":
                data = event["data"]
                mongo.update_project(project_id, {
                    "script": data["panels"],
                    "min_panels": data["min_panels"],
                    "script_approved": False,
                    "status": "script_pending_approval"
                })
                mongo.append_chat(project_id, {
                    "role": "assistant",
                    "content": "Script generated via stream",
                    "step": "script"
                })
                
                # --- CREDIT DEDUCTION (SUCCESS ONLY) ---
                try:
                    credits.deduct_credits_and_log(
                        user_id=g.user_id,
                        amount=Config.COST_SCRIPT,
                        service="Script Generation (Stream)",
                        resource_type="script_generation",
                        reference_id=project_id
                    )
                except Exception as ce:
                    logger.warning("Credit deduction failed for script stream: %s", ce)
                
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@stream_bp.route("/characters/generate/<project_id>", methods=["GET"])
@require_jwt_auth
@limiter.limit("5/minute")
def stream_character_generation(project_id):
    """Server-Sent Events for character generation progress"""
    def generate():
        try:
            mongo = MongoService()
            project = mongo.get_project(project_id)
            script = project.get("script", [])
            
            unique_names = set()
            for p in script:
                for c in p.get("characters", []):
                    unique_names.add(c)
            
            from app.services.byteplus_service import BytePlusService
            from app.services.s3_service import S3Service
            bp_service = BytePlusService()
            s3_service = S3Service()
            
            characters = []
            total = len(unique_names)
            
            # --- CREDIT CHECK (BATCH) ---
            required_credits = total * Config.COST_IMAGE
            balance = credits.get_user_credits(g.user_id)
            if Config.ENABLE_CREDIT_SYSTEM and balance < required_credits:
                yield f"data: {json.dumps({'type': 'error', 'message': f'Insufficient credits. Required: {required_credits}, Available: {balance}'})}\n\n"
                return

            for idx, name in enumerate(unique_names):
                yield f"data: {json.dumps({'type': 'progress', 'current': idx + 1, 'total': total, 'name': name})}\n\n"
                
                prompt = f"{name} comic book character, full body, clear colors"
                img_bytes = bp_service.generate_character_image(name, prompt)
                image_url, thumb_url = s3_service.upload_image_bytes(img_bytes, category="output", filename=name)
                
                char_data = {
                    "character_id": name,
                    "name": name,
                    "prompt": prompt,
                    "palette": {},
                    "image_url": image_url,
                    "thumb_url": thumb_url
                }
                characters.append(char_data)

                # --- CREDIT DEDUCTION (SUCCESS ONLY) ---
                try:
                    credits.deduct_credits_and_log(
                        user_id=g.user_id,
                        amount=Config.COST_IMAGE,
                        service="Character Generation (Stream)",
                        resource_type="image_generation",
                        reference_id=f"{project_id}_{name}",
                        metadata={"character_name": name}
                    )
                except Exception as ce:
                    logger.warning("Credit deduction failed for character %s: %s", name, ce)
                
                yield f"data: {json.dumps({'type': 'character', 'data': char_data})}\n\n"
            
            # Save to DB
            mongo.update_project(project_id, {"characters": characters})
            mongo.append_chat(project_id, {
                "role": "assistant",
                "content": "Characters generated",
                "step": "characters",
                "attachments": [{"type": "character", "items": characters}]
            })
            
            yield f"data: {json.dumps({'type': 'complete', 'data': characters})}\n\n"
            
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )

@stream_bp.route("/panels/generate/<project_id>", methods=["GET"])
@require_jwt_auth
@limiter.limit("5/minute")
def stream_panel_generation(project_id):
    """Server-Sent Events for panel generation progress"""
    def generate():
        try:
            mongo = MongoService()
            project = mongo.get_project(project_id)
            script = project.get("script", [])
            characters = {c["character_id"]: c for c in project.get("characters", [])}
            
            from app.services.byteplus_service import BytePlusService
            from app.services.s3_service import S3Service
            bp_service = BytePlusService()
            s3_service = S3Service()
            
            panels = []
            total = len(script)
            
            # --- CREDIT CHECK (BATCH) ---
            required_credits = total * Config.COST_IMAGE
            balance = credits.get_user_credits(g.user_id)
            if Config.ENABLE_CREDIT_SYSTEM and balance < required_credits:
                yield f"data: {json.dumps({'type': 'error', 'message': f'Insufficient credits. Required: {required_credits}, Available: {balance}'})}\n\n"
                return

            for idx, panel_script in enumerate(script):
                yield f"data: {json.dumps({'type': 'progress', 'current': idx + 1, 'total': total, 'panel_id': panel_script['panel_id']})}\n\n"
                
                img_bytes = bp_service.generate_panel_image(panel_script["description"], characters)
                image_url, thumb_url = s3_service.upload_image_bytes(img_bytes, category="output", filename=panel_script['panel_id'])
                
                panel_data = {
                    "panel_id": panel_script["panel_id"],
                    "image_url": image_url,
                    "thumb_url": thumb_url,
                    "characters": panel_script.get("characters", [])
                }
                panels.append(panel_data)

                # --- CREDIT DEDUCTION (SUCCESS ONLY) ---
                try:
                    credits.deduct_credits_and_log(
                        user_id=g.user_id,
                        amount=Config.COST_IMAGE,
                        service="Panel Generation (Stream)",
                        resource_type="image_generation",
                        reference_id=f"{project_id}_{panel_script['panel_id']}",
                        metadata={"panel_id": panel_script['panel_id']}
                    )
                except Exception as ce:
                    logger.warning("Credit deduction failed for panel %s: %s", panel_script['panel_id'], ce)
                
                yield f"data: {json.dumps({'type': 'panel', 'data': panel_data})}\n\n"
            
            # Save to DB
            mongo.update_project(project_id, {"panels": panels, "status": "panels_ready"})
            mongo.append_chat(project_id, {
                "role": "assistant",
                "content": "All panels generated",
                "step": "panels",
                "attachments": [{"type": "panel", "items": panels}]
            })
            
            yield f"data: {json.dumps({'type': 'complete', 'data': panels})}\n\n"
            
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@stream_bp.route("/story/generate/<project_id>", methods=["GET"])
@require_jwt_auth
@limiter.limit("5/minute")
@require_credits(Config.COST_STORY)
def stream_story_generation(project_id):
    """Server-Sent Events for story generation"""
    def generate():
        try:
            mongo = MongoService()
            project = mongo.get_project(project_id)
            concept = project.get("concept", "")
            
            from app.controllers.story_controller import StoryController
            story_ctrl = StoryController()
            
            # Stream story generation
            event = None
            for event in story_ctrl.generate_story_stream(concept, project_id=project_id):
                yield f"data: {json.dumps(event)}\n\n"
            
            # Save to DB when complete
            if event and event.get("type") == "complete":
                mongo.update_project(project_id, {
                    "story": event["data"],
                    "story_approved": False,
                    "status": "story_pending_approval"
                })
                mongo.append_chat(project_id, {
                    "role": "assistant",
                    "content": "Story generated via stream",
                    "step": "story"
                })
                
                # --- CREDIT DEDUCTION (SUCCESS ONLY) ---
                try:
                    credits.deduct_credits_and_log(
                        user_id=g.user_id,
                        amount=Config.COST_STORY,
                        service="Story Generation (Stream)",
                        resource_type="story_generation",
                        reference_id=project_id
                    )
                except Exception as ce:
                    logger.warning("Credit deduction failed for story stream: %s", ce)
                
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )
