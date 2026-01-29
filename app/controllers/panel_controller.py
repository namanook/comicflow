from typing import Dict, Any, List, Optional
from app.services.mongo_service import MongoService
from app.services.byteplus_service import BytePlusService
from app.services.s3_service import S3Service
from app.models.project import ComicPanelImage
from app.services.credit_service import credits
from app.config import Config

class PanelController:
    def __init__(self):
        self.mongo = MongoService()
        self.byteplus = BytePlusService()
        self.s3 = S3Service()

    def generate_all_panels(self, project_id: str, user_id: str = None, auth_token: Optional[str] = None) -> Dict[str, Any]:
        """Generate ALL panels asynchronously using threading"""
        import threading
        
        project = self.mongo.get_project(project_id)
        script = project.get("script", [])
        
        if not script:
             return {"error": "Script is empty"}

        if user_id and Config.ENABLE_CREDIT_SYSTEM:
            total_cost = len(script) * Config.COST_IMAGE
            if not credits.check_credits(user_id, total_cost, auth_token=auth_token):
                return {
                    "error": f"Insufficient credits. Need {total_cost} credits for {len(script)} panels.",
                    "required": total_cost,
                    "status": "error"
                }
        
        # Create placeholder panels with "generating" status
        panels = []
        for panel_def in script:
            panel_id = panel_def["panel_id"]
            comprehensive_prompt = self._create_comprehensive_panel_prompt(
                panel_def, script, project.get("characters", [])
            )
            
            panel = {
                "panel_id": panel_id,
                "image_url": "",
                "thumb_url": "",
                "prompt": comprehensive_prompt,
                "status": "generating",
                "error": None
            }
            panels.append(panel)
        
        # Save placeholders to DB
        self.mongo.update_project(project_id, {
            "panels": panels, 
            "status": "panels_generating"
        })
        
        # Start background threads for each panel
        for panel_def in script:
            panel_id = panel_def["panel_id"]
            thread = threading.Thread(
                target=self._generate_panel_task,
                args=(project_id, panel_id, "", user_id, auth_token)
            )
            thread.start()
        
        return {
            "project_id": project_id, 
            "panels": panels,
            "status": "generating",
            "message": f"Started generating {len(panels)} panels in background"
        }

    def generate_page_panels(self, project_id: str, panel_ids: List[str], page_num: int, user_id: str = None, auth_token: Optional[str] = None) -> Dict[str, Any]:
        """Generate panels for a specific page only"""
        project = self.mongo.get_project(project_id)
        script = project.get("script", [])
        
        target_defs = [p for p in script if str(p.get("panel_id")) in panel_ids]
        if not target_defs:
            return {"error": "No matching panels found", "project_id": project_id}

        # 1. Upfront Credit Check
        total_cost = len(target_defs) * Config.COST_IMAGE
        if user_id and Config.ENABLE_CREDIT_SYSTEM:
            if not credits.check_credits(user_id, total_cost, auth_token=auth_token):
                return {
                    "error": f"Insufficient credits. Need {total_cost} credits.",
                    "required": total_cost
                }
        
        # 2. Set Status to Generating Atomic
        for p_id in panel_ids:
            self.mongo.update_panel_status(project_id, p_id, {"status": "generating", "error": None})

        # 3. Parallel Generation via Background Tasks
        import threading
        for p_def in target_defs:
            p_id = p_def["panel_id"]
            thread = threading.Thread(
                target=self._generate_panel_task,
                args=(project_id, p_id, "", user_id, auth_token)
            )
            thread.start()

        return {
            "project_id": project_id, 
            "page_num": page_num,
            "status": "generating",
            "message": f"Started generating {len(target_defs)} panels for page {page_num}"
        }

    def create_panel_placeholders(self, project_id: str, panel_ids: List[str]) -> Dict[str, Any]:
        """Create placeholder panels without generating images"""
        project = self.mongo.get_project(project_id)
        script = project.get("script", [])
        existing_panels = project.get("panels", [])
        
        target_defs = [p for p in script if str(p.get("panel_id")) in panel_ids]
        
        res_panels = []
        for panel_def in target_defs:
            panel_id = panel_def["panel_id"]
            
            existing = next((p for p in existing_panels if p["panel_id"] == panel_id), None)
            if existing:
                res_panels.append(existing)
            else:
                comprehensive_prompt = self._create_comprehensive_panel_prompt(panel_def, script, project.get("characters", []))
                new_panel = {
                    "panel_id": panel_id,
                    "image_url": "", 
                    "thumb_url": "",
                    "prompt": comprehensive_prompt,
                    "status": "pending",
                    "error": None
                }
                existing_panels.append(new_panel)
                res_panels.append(new_panel)

        self.mongo.update_project(project_id, {"panels": existing_panels})
        return {"project_id": project_id, "panels": res_panels}

    def regenerate_panel(self, project_id: str, panel_id: str, custom_prompt: str = "", user_id: str = None, auth_token: Optional[str] = None) -> Dict[str, Any]:
        """Start async panel generation and return immediately"""
        import threading
        
        # 1. Update status to 'generating' immediately (Atomic)
        try:
            self.mongo.update_panel_status(project_id, panel_id, {
                "status": "generating",
                "error": None
            })
        except Exception:
            return {"error": "Panel not found in project"}
            
        # 2. Start background thread
        thread = threading.Thread(
            target=self._generate_panel_task,
            args=(project_id, panel_id, custom_prompt, user_id, auth_token)
        )
        thread.start()
        
        return {"status": "generating", "message": "Generation started"}

    def _generate_panel_task(self, project_id: str, panel_id: str, custom_prompt: str, user_id: str = None, auth_token: Optional[str] = None):
        """Background task for generation"""
        mongo = MongoService()
        try:
            s3 = S3Service()
            byteplus = BytePlusService()
            
            project = mongo.get_project(project_id)
            script = project.get("script", [])
            
            panel_def = next((p for p in script if str(p.get("panel_id")) == str(panel_id)), None)
            if not panel_def: return

            # Create prompt
            base_prompt = self._create_comprehensive_panel_prompt(panel_def, script, project.get("characters", []))
            final_prompt = base_prompt
            if custom_prompt:
                final_prompt = f"{base_prompt}. Modification: {custom_prompt}"
            
            # Generate Image (Slow operation)
            img_bytes = byteplus.generate_panel_image(panel_id, final_prompt)
            image_url, thumb_url = s3.upload_image_bytes(img_bytes, category="output", filename=panel_id)
            
            # Update DB Atomically
            mongo.update_panel_status(project_id, panel_id, {
                "image_url": image_url,
                "thumb_url": thumb_url,
                "prompt": final_prompt,
                "status": "complete",
                "error": None
            })
            
            # --- CREDIT DEDUCTION (SUCCESS ONLY) ---
            if user_id and Config.ENABLE_CREDIT_SYSTEM:
                try:
                    credits.deduct_credits_and_log(
                        user_id=user_id,
                        amount=Config.COST_IMAGE,
                        service="Panel Generation",
                        resource_type="image_generation",
                        reference_id=f"{project_id}_{panel_id}",
                        metadata={"panel_id": panel_id},
                        auth_token=auth_token
                    )
                except Exception as ce:
                    print(f"⚠️ Credit deduction failed for {panel_id}: {ce}")
            
            print(f"✅ Background generation complete for {panel_id}")

        except Exception as e:
            print(f"❌ Background generation failed for {panel_id}: {e}")
            try:
                mongo.update_panel_status(project_id, panel_id, {
                    "status": "error",
                    "error": str(e)
                })
            except:
                pass

    def get_panel_status(self, project_id: str, panel_id: str) -> Dict[str, Any]:
        """Check status of a specific panel"""
        project = self.mongo.get_project(project_id)
        if not project:
            return {"error": "Project not found"}
            
        existing_panels = project.get("panels", [])
        panel = next((p for p in existing_panels if str(p.get("panel_id")) == str(panel_id)), None)
        
        if not panel:
            return {"error": "Panel not found"}
            
        return {
            "panel_id": panel_id,
            "status": panel.get("status", "unknown"),
            "image_url": panel.get("image_url"),
            "error": panel.get("error"),
            "panel": panel  # legacy compatibility
        }

    def _create_comprehensive_panel_prompt(self, panel_def: dict, full_script: list, characters_data: list) -> str:
        """
        Create a rich prompt including:
        - Scene description
        - Dialogue context (who is speaking)
        - Character visual details (if available)
        - Comic style
        """
        desc = panel_def.get("description", "")
        dialogue = panel_def.get("dialogue", "")
        chars_present = panel_def.get("characters", [])
        
        # 1. Base Scene
        prompt_parts = [f"Textless comic book panel: {desc}"]
        
        # 2. Characters
        # Extract character details if we have them
        char_desc_list = []
        for name in chars_present:
            n_low = name.lower().strip()
            if not n_low: continue
            
            # 1. Exact Match Priority
            c_data = next((c for c in characters_data if c.get("name", "").lower() == n_low), None)
            
            # 2. Token/Partial Match (if no exact found)
            if not c_data:
                for c in characters_data:
                    c_name = c.get("name", "").lower().strip()
                    if not c_name: continue
                    
                    # Check for token overlap (e.g. "Peter" in "Peter Parker")
                    # Or simple containment if clear
                    n_tokens = set(n_low.replace("-", " ").split())
                    c_tokens = set(c_name.replace("-", " ").split())
                    
                    if n_tokens & c_tokens:
                        c_data = c
                        break
            
            if c_data and "prompt" in c_data:
                 desc = c_data["prompt"]
                 char_desc_list.append(f"{name} ({desc})")
            else:
                 char_desc_list.append(name)
                 
        if char_desc_list:
            prompt_parts.append(f"Characters present: {', '.join(char_desc_list)}")
            
        # 3. Action - Use Description ONLY, ignore dialogue text to prevent bubbles
        # The description usually contains the action (e.g. "Superman punches...")
            
        # 4. Style + Character Enforcement
        char_enforcement = ""
        if char_desc_list:
            char_enforcement = f" IMPORTANT: Show ONLY these characters: {', '.join([c.split('(')[0].strip() for c in char_desc_list])}. Do NOT add random characters."
        
        prompt_parts.append(f"Style: American comic book, dynamic angle, vibrant colors, detailed line art, 4k, textless, no speech bubbles, no words, no letters, clean art.{char_enforcement}")
        
        return ". ".join(prompt_parts)
