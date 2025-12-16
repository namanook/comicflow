from typing import Dict, Any, List
from app.services.mongo_service import MongoService
from app.services.byteplus_service import BytePlusService
from app.models.project import ComicScriptPanel

class ScriptController:
    def __init__(self):
        self.mongo = MongoService()
        self.byteplus = BytePlusService()

    def create_project_with_story(self, user_id: str, concept: str) -> Dict[str, Any]:
        project_id = self.mongo.create_project(user_id, concept)
        self.mongo.append_chat(project_id, {
            "role": "user",
            "content": concept,
            "step": "concept"
        })
        return {"project_id": project_id}

    def generate_script(self, project_id: str) -> Dict[str, Any]:
        project = self.mongo.get_project(project_id)
        
        # Check if story is approved
        if not project.get("story_approved", False):
            return {"error": "Story must be approved before generating script"}
        
        result = self.byteplus.generate_script(project["story"])
        
        # Handle new format with min_panels
        if isinstance(result, dict):
            panels_raw = result.get("panels", [])
            min_panels = result.get("min_panels", len(panels_raw))
        else:
            # Fallback for old format
            panels_raw = result
            min_panels = len(panels_raw)

        panels = []
        for p in panels_raw:
            panels.append(ComicScriptPanel(
                panel_id=p["panel_id"],
                description=p["description"],
                dialogue=p["dialogue"],
                characters=p.get("characters", [])
            ).__dict__)

        self.mongo.update_project(project_id, {
            "script": panels, 
            "min_panels": min_panels,
            "script_approved": False,
            "status": "script_pending_approval"
        })
        self.mongo.append_chat(project_id, {
            "role": "assistant",
            "content": f"Script generated with {len(panels)} panels (minimum recommended: {min_panels})",
            "step": "script",
            "attachments": [{"type": "script", "data": panels}]
        })
        return {"project_id": project_id, "panels": panels, "min_panels": min_panels}

    def generate_script_stream(self, story: str):
        """Stream script generation with real-time updates"""
        try:
            # Start generation
            yield {"type": "chunk", "data": "Analyzing story structure...\n"}
            
            # Use BytePlus streaming API directly
            accumulated_json = ""
            for event in self.byteplus.generate_script_stream(story):
                if event["type"] == "chunk":
                    # Forward chunks to frontend
                    accumulated_json += event["data"]
                    yield event
                elif event["type"] == "complete":
                    # Format the completed data
                    panels_raw = event["data"]
                    
                    # Handle different formats
                    if isinstance(panels_raw, dict):
                        panels_list = panels_raw.get("panels", [])
                        min_panels = panels_raw.get("min_panels", len(panels_list))
                    else:
                        panels_list = panels_raw
                        min_panels = len(panels_list)
                    
                    yield {"type": "chunk", "data": f"\n✅ Generated {len(panels_list)} panels.\n"}
                    
                    # Format panels
                    panels = []
                    for i, p in enumerate(panels_list):
                        panels.append(ComicScriptPanel(
                            panel_id=p.get("panel_id", f"panel_{i+1:02d}"),
                            description=p["description"],
                            dialogue=p.get("dialogue", ""),
                            characters=p.get("characters", [])
                        ).__dict__)
                        yield {"type": "chunk", "data": f"  → Panel {i+1}: {p.get('panel_id', f'panel_{i+1:02d}')}\n"}
                    
                    yield {"type": "complete", "data": {"panels": panels, "min_panels": min_panels}}
                    return
                    
        except Exception as e:
            yield {"type": "error", "message": str(e)}

    def approve_script(self, project_id: str) -> Dict[str, Any]:
        """Lock script and allow character generation"""
        self.mongo.update_project(project_id, {
            "script_approved": True,
            "status": "script_approved"
        })
        return {"project_id": project_id, "approved": True}

    def update_script(self, project_id: str, script: List[Dict]) -> Dict[str, Any]:
        """Save manual script edits"""
        self.mongo.update_project(project_id, {"script": script})
        return {"project_id": project_id, "script": script}

    def edit_script_by_prompt(self, project_id: str, edit_prompt: str) -> Dict[str, Any]:
        project = self.mongo.get_project(project_id)
        panels = project.get("script", [])

        # Later: send current script + edit_prompt to LLM in streaming mode
        self.mongo.append_chat(project_id, {
            "role": "user",
            "content": edit_prompt,
            "step": "script_edit"
        })
        return {"project_id": project_id, "panels": panels, "note": "Script edit prompt received"}
