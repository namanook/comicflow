from typing import Dict, Any
from app.services.mongo_service import MongoService
from app.services.byteplus_service import BytePlusService

class PanelCountController:
    """Handles requests to increase panel count"""
    def __init__(self):
        self.mongo = MongoService()
        self.byteplus = BytePlusService()

    def request_more_panels(self, project_id: str, requested_count: int) -> Dict[str, Any]:
        """Generate additional panels beyond the minimum"""
        project = self.mongo.get_project(project_id)
        
        min_panels = project.get("min_panels", 8)
        current_panels = project.get("script", [])
        current_count = len(current_panels)
        
        # Validate: can only increase
        if requested_count <= current_count:
            return {"error": f"Can only increase panel count. Current: {current_count}"}
        
        if requested_count < min_panels:
            return {"error": f"Cannot go below AI minimum of {min_panels} panels"}
        
        # Generate additional panels
        story = project.get("story", "")
        additional_needed = requested_count - current_count
        
        # Call AI to expand script
        system_prompt = (
            f"You have a comic script with {current_count} panels. "
            f"The user wants {requested_count} total panels. "
            f"Generate {additional_needed} more panels that expand the story with more detail and pacing.\n\n"
            "Maintain the narrative flow. Each new panel should add depth, not just filler.\n\n"
            "Output JSON array of new panels only:\n"
            '[{"panel_id": "panel_XX", "description": "...", "dialogue": "...", "characters": ["..."]}, ...]'
        )
        
        try:
            if self.byteplus.client:
                completion = self.byteplus.client.chat.completions.create(
                    model=self.byteplus.model_script,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Current script: {current_panels}\n\nStory: {story}"}
                    ]
                )
                content = completion.choices[0].message.content
                if content.startswith("```"):
                    content = content.replace("```json", "").replace("```", "")
                
                import json
                new_panels = json.loads(content.strip())
                
                # Merge with existing
                all_panels = current_panels + new_panels
                
                self.mongo.update_project(project_id, {"script": all_panels})
                
                return {"project_id": project_id, "panels": all_panels, "added": len(new_panels)}
            else:
                return {"error": "BytePlus SDK not available"}
                
        except Exception as e:
            return {"error": f"Failed to generate more panels: {str(e)}"}
