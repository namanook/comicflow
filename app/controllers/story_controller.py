from typing import Dict, Any
from app.services.mongo_service import MongoService
from app.services.byteplus_service import BytePlusService

class StoryController:
    """Handles story generation from user concept"""
    def __init__(self):
        self.mongo = MongoService()
        self.byteplus = BytePlusService()

    def generate_story_from_concept(self, project_id: str) -> Dict[str, Any]:
        """Generate full story from 1-2 line concept"""
        project = self.mongo.get_project(project_id)
        concept = project.get("concept", "")
        
        # Expand concept into full story
        system_prompt = (
            "You are a master storyteller for comic books. The user gives you a brief concept. "
            "Your task: Expand it into a complete, compelling story with:\n"
            "- A clear BEGINNING (setup, introduce protagonist and world)\n"
            "- A rich MIDDLE (conflict, challenges, character discovery, and high stakes)\n"
            "- A satisfying ENDING (resolution, transformation, and impact)\n\n"
            "Make it descriptive and engaging (target 200-250 words). Focus on key visual moments and emotional depth. "
            "This story will become an 8-panel comic book, so ensure there are enough distinct scenes. "
            "Output only the story text, no JSON or formatting."
        )
        
        try:
            if not self.byteplus.client:
                story = f"Story based on: {concept}\n\n[Generated story will appear here - BytePlus SDK not available]"
            else:
                completion = self.byteplus.client.chat.completions.create(
                    model=self.byteplus.model_script,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": concept}
                    ]
                )
                story = completion.choices[0].message.content.strip()
        except Exception as e:
            print(f"Error generating story: {e}")
            story = f"Story based on: {concept}\n\n[Error: {str(e)}]"
        
        self.mongo.update_project(project_id, {
            "story": story,
            "story_approved": False,
            "status": "story_pending_approval"
        })
        
        self.mongo.append_chat(project_id, {
            "role": "assistant",
            "content": "Story generated from concept",
            "step": "story"
        })
        
        return {"project_id": project_id, "story": story}

    def update_story(self, project_id: str, new_story: str) -> Dict[str, Any]:
        """Update story with user edits"""
        self.mongo.update_project(project_id, {"story": new_story})
        return {"project_id": project_id, "story": new_story}

    def approve_story(self, project_id: str) -> Dict[str, Any]:
        """Lock story and allow script generation"""
        self.mongo.update_project(project_id, {
            "story_approved": True,
            "status": "story_approved"
        })
        return {"project_id": project_id, "approved": True}

    def edit_story_by_prompt(self, project_id: str, prompt: str, current_story: str) -> Dict[str, Any]:
        """Edit story using AI prompt"""
        if not self.byteplus.client:
            return {"story": current_story + " [AI edit not available]"}
        
        system_prompt = (
            "You are a professional story editor. The user will give you a story and an editing instruction. "
            "Apply the edit and return ONLY the revised story. No explanations, no JSON, just the story text."
        )
        
        try:
            completion = self.byteplus.client.chat.completions.create(
                model=self.byteplus.model_script,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Current story:\n{current_story}\n\nEdit instruction: {prompt}"}
                ]
            )
            edited_story = completion.choices[0].message.content.strip()
            
            # Update in database
            self.mongo.update_project(project_id, {"story": edited_story})
            
            return {"project_id": project_id, "story": edited_story}
        except Exception as e:
            print(f"Error editing story: {e}")
            return {"story": current_story, "error": str(e)}

    def generate_story_stream(self, concept: str, project_id: str = None):
        """Stream story generation and optionally save to DB"""
        if not self.byteplus.client:
            # Mock
            mock_story = f"Story based on: {concept}\n\n[Generated story will appear here - BytePlus SDK not available]"
            yield {"type": "complete", "data": mock_story}
            if project_id:
                self.mongo.update_project(project_id, {
                    "story": mock_story,
                    "story_approved": False,
                    "status": "story_pending_approval"
                })
            return

        system_prompt = (
            "You are a creative storyteller. The user gives you a 1-2 line concept. "
            "Expand it into a compelling, descriptive story (target 200-250 words). "
            "Ensure the narrative is meaningful, with depth and character discovery. "
            "Make it vivid and visually rich for comic adaptation. Output only the story text."
        )
        
        try:
            stream = self.byteplus.client.chat.completions.create(
                model=self.byteplus.model_script,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": concept}
                ],
                stream=True
            )
            
            accumulated = ""
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    accumulated += content
                    yield {"type": "chunk", "data": content}
            
            # Save to DB if project_id provided
            if project_id:
                self.mongo.update_project(project_id, {
                    "story": accumulated,
                    "story_approved": False,
                    "status": "story_pending_approval"
                })
                self.mongo.append_chat(project_id, {
                    "role": "assistant",
                    "content": "Story generated via stream",
                    "step": "story"
                })
            
            yield {"type": "complete", "data": accumulated}
            
        except Exception as e:
            print(f"Stream Story Error: {e}")
            yield {"type": "error", "data": str(e)}
