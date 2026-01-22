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
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        project = self.mongo.get_project(project_id)
        script = project.get("script", [])
        
        # 1. Validation & Upfront Credit Check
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
            print(f"DEBUG: Panel Credit Check Passed. Cost: {total_cost}")
        
        # Create placeholder panels with "generating" status
        panels = []
        for panel_def in script:
            panel_id = panel_def["panel_id"]
            comprehensive_prompt = self._create_comprehensive_panel_prompt(
                panel_def, script, project.get("characters", [])
            )
            
            # Create placeholder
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
        
        # Return immediately (don't wait for generation)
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
        existing_panels = project.get("panels", [])
        
        # Identify which panel defs match the requested IDs
        print(f"DEBUG: Generating panels for IDs: {panel_ids}")
        target_defs = [p for p in script if str(p.get("panel_id")) in panel_ids]
        print(f"DEBUG: Found {len(target_defs)} matching panel definitions in script.")
        
        if not target_defs:
            return {"error": "No matching panels found", "project_id": project_id}

        # 1. Upfront Credit Check
        # Filter out already existing/complete panels if we don't want to re-charge?
        # Assuming regeneration always charges.
        total_cost = len(target_defs) * Config.COST_IMAGE
        if user_id and Config.ENABLE_CREDIT_SYSTEM:
            if not credits.check_credits(user_id, total_cost, auth_token=auth_token):
                return {
                    "error": f"Insufficient credits. Need {total_cost} credits.",
                    "required": total_cost
                }
        
        generated_panels = []
        
        # 2. Parallel Generation
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        # We need a helper for page generation that returns result
        def generate_single_page_panel(panel_def):
            p_id = panel_def["panel_id"]
            # Check existing? (Skipping for now as per logic, or maybe overwrite?)
            # Logic says: if existing, append.
            existing = next((p for p in existing_panels if p["panel_id"] == p_id), None)
            if existing: # If logic is to skip existing
                return existing

            comprehensive_prompt = self._create_comprehensive_panel_prompt(panel_def, script, project.get("characters", []))
            img_bytes = self.byteplus.generate_panel_image(p_id, comprehensive_prompt)
            image_url, thumb_url = self.s3.upload_image_bytes(img_bytes, category="output", filename=p_id)
            
            # Deduct Credits
            if user_id and Config.ENABLE_CREDIT_SYSTEM:
                try:
                    credits.deduct_credits_and_log(
                        user_id=user_id,
                        amount=Config.COST_IMAGE,
                        service="Panel Generation (Page)",
                        resource_type="image_generation",
                        reference_id=f"{project_id}_{p_id}",
                        metadata={"panel_id": p_id},
                        auth_token=auth_token
                    )
                except Exception as e:
                    print(f"Warning: Credit deduction failed for {p_id}: {e}")

            new_panel = ComicPanelImage(
                panel_id=p_id,
                image_url=image_url,
                thumb_url=thumb_url,
                prompt=comprehensive_prompt
            )
            return new_panel.__dict__

        # Execute in parallel
        with ThreadPoolExecutor(max_workers=5) as executor:
            future_to_panel = {executor.submit(generate_single_page_panel, p_def): p_def for p_def in target_defs}
            
            for future in as_completed(future_to_panel):
                try:
                    res = future.result()
                    generated_panels.append(res)
                    # Update existing_panels list to include new result
                    # Remove old if exists
                    existing_panels = [p for p in existing_panels if p["panel_id"] != res["panel_id"]]
                    existing_panels.append(res)
                except Exception as exc:
                    print(f"Page panel gen failed: {exc}")

        # Update project with new list of panels
        self.mongo.update_project(project_id, {"panels": existing_panels})
        
        return {
            "project_id": project_id, 
            "page_num": page_num,
            "panels": generated_panels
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
                # Create placeholder
                # Prompt needed for later? Yes, construct it now?
                comprehensive_prompt = self._create_comprehensive_panel_prompt(panel_def, script, project.get("characters", []))
                
                new_panel = ComicPanelImage(
                    panel_id=panel_id,
                    image_url="", 
                    thumb_url="",
                    prompt=comprehensive_prompt
                ).__dict__
                existing_panels.append(new_panel)
                res_panels.append(new_panel)

        self.mongo.update_project(project_id, {"panels": existing_panels})
        return {"project_id": project_id, "panels": res_panels}

    def regenerate_panel(self, project_id: str, panel_id: str, custom_prompt: str = "", user_id: str = None, auth_token: Optional[str] = None) -> Dict[str, Any]:
        """Start async panel generation and return immediately"""
        import threading
        
        # 1. Update status to 'generating' immediately
        project = self.mongo.get_project(project_id)
        existing_panels = project.get("panels", [])
        
        # Find and update status
        for i, p in enumerate(existing_panels):
            if str(p.get("panel_id")) == str(panel_id):
                existing_panels[i]["status"] = "generating"
                existing_panels[i]["error"] = None
                break
        else:
            # If not found (shouldn't happen for regenerate, but safeguard)
            return {"error": "Panel not found"}
            
        self.mongo.update_project(project_id, {"panels": existing_panels})
        
        # 2. Start background thread
        thread = threading.Thread(
            target=self._generate_panel_task,
            args=(project_id, panel_id, custom_prompt, user_id, auth_token)
        )
        thread.start()
        
        return {"status": "generating", "message": "Generation started"}

    def _generate_panel_task(self, project_id: str, panel_id: str, custom_prompt: str, user_id: str = None, auth_token: Optional[str] = None):
        """Background task for generation"""
        try:
            # Create FRESH service instances for thread safety
            mongo = MongoService()
            s3 = S3Service()
            byteplus = BytePlusService() # Assuming stateless or thread-safe client
            
            project = mongo.get_project(project_id)
            script = project.get("script", [])
            existing_panels = project.get("panels", [])
            
            panel_def = next((p for p in script if str(p.get("panel_id")) == str(panel_id)), None)
            if not panel_def:
                print(f"Error: Panel def {panel_id} not found in background task")
                return

            # Create prompt
            base_prompt = self._create_comprehensive_panel_prompt(panel_def, script, project.get("characters", []))
            final_prompt = base_prompt
            if custom_prompt:
                final_prompt = f"{base_prompt}. Modification: {custom_prompt}"
            
            # Generate Image (Slow operation)
            img_bytes = byteplus.generate_panel_image(panel_id, final_prompt)
            image_url, thumb_url = s3.upload_image_bytes(img_bytes, category="output", filename=panel_id)
            
            # Update DB - Read fresh copy to minimize race conditions
            # (In a real high-concurrency app, use MongoDB array filters "panels.$.image_url")
            project = mongo.get_project(project_id)
            existing_panels = project.get("panels", [])
            
            updated_panel = None
            for i, p in enumerate(existing_panels):
                if str(p.get("panel_id")) == str(panel_id):
                    existing_panels[i]["image_url"] = image_url
                    existing_panels[i]["thumb_url"] = thumb_url
                    existing_panels[i]["prompt"] = final_prompt
                    existing_panels[i]["status"] = "complete"
                    updated_panel = existing_panels[i]
                    break
            
            mongo.update_project(project_id, {"panels": existing_panels})
            
            # --- CREDIT DEDUCTION (SUCCESS ONLY) ---
            if user_id and Config.ENABLE_CREDIT_SYSTEM:
                try:
                    credits.deduct_credits_and_log(
                        user_id=user_id,
                        amount=Config.COST_IMAGE,
                        service="Panel Generation (Async)",
                        resource_type="image_generation",
                        reference_id=f"{project_id}_{panel_id}",
                        metadata={"panel_id": panel_id},
                        auth_token=auth_token
                    )
                    print(f"💰 Credits deducted for panel {panel_id}")
                except Exception as ce:
                    print(f"⚠️ Failed to deduct credits for {panel_id} post-success: {ce}")
            
            print(f"✅ Background generation complete for {panel_id}")

        except Exception as e:
            print(f"❌ Background generation failed for {panel_id}: {e}")
            # Update status to error
            try:
                mongo = MongoService()
                project = mongo.get_project(project_id)
                existing_panels = project.get("panels", [])
                for i, p in enumerate(existing_panels):
                    if str(p.get("panel_id")) == str(panel_id):
                        existing_panels[i]["status"] = "error"
                        existing_panels[i]["error"] = str(e)
                        break
                mongo.update_project(project_id, {"panels": existing_panels})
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
