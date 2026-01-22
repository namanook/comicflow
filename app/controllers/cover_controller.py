from typing import Dict, Any
from app.services.mongo_service import MongoService
from app.services.byteplus_service import BytePlusService
from app.services.s3_service import S3Service
from app.services.credit_service import credits
from app.config import Config
import threading

class CoverController:
    def __init__(self):
        self.mongo = MongoService()
        self.byteplus = BytePlusService()
        self.s3 = S3Service()

    def generate_cover(self, project_id: str, custom_prompt: str = "", user_id: str = None) -> Dict[str, Any]:
        """Start async cover generation"""
        project = self.mongo.get_project(project_id)
        if not project:
            return {"error": "Project not found"}

        # Initialize cover object if missing
        cover = project.get("cover", {"status": "pending", "image_url": "", "prompt": ""})
        cover["status"] = "generating"
        cover["error"] = None
        
        self.mongo.update_project(project_id, {"cover": cover})

        # Start thread
        thread = threading.Thread(
            target=self._generate_cover_task,
            args=(project_id, custom_prompt, user_id)
        )
        thread.start()

        return {"status": "generating", "message": "Cover generation started"}

    def _generate_cover_task(self, project_id: str, custom_prompt: str, user_id: str = None):
        try:
            # New instances for thread safety
            mongo = MongoService()
            byteplus = BytePlusService()
            s3 = S3Service()
            
            project = mongo.get_project(project_id)
            concept = project.get("concept", "A generic comic")
            characters = project.get("characters", [])
            
            # Construct Prompt
            # If user provided custom prompt, use it as main modifier
            base_prompt = f"Comic book cover art for a story about: {concept}. "
            if characters:
                char_names = ", ".join([c.get("name", "Unknown") for c in characters])
                base_prompt += f"Featuring characters: {char_names}. "
            
            final_prompt = f"{base_prompt} Style: detailed, vibrant colors, dramatic lighting, high quality, 4k, textless cover art."
            if custom_prompt:
                final_prompt = f"{custom_prompt}. Style: comic book cover, high quality."

            # Generate
            img_bytes = byteplus.generate_cover_image(final_prompt)
            
            # --- Text Overlay ---
            try:
                from PIL import Image, ImageDraw, ImageFont
                from io import BytesIO
                import textwrap
                
                # Check for valid image data
                if img_bytes and len(img_bytes) > 0:
                    img = Image.open(BytesIO(img_bytes))
                    draw = ImageDraw.Draw(img)
                    
                    # Determine Title
                    title = None
                    if custom_prompt and "title:" in custom_prompt.lower():
                         try:
                            import re
                            match = re.search(r'title:\s*([^,.]+)', custom_prompt, re.IGNORECASE)
                            if match:
                                title = match.group(1).upper()
                         except: pass

                    if not title:
                        story_text = project.get("story", "")
                        if story_text:
                             # Generate creative title
                             title = byteplus.generate_title(story_text)
                        
                    if not title: 
                        title = concept.upper().strip()
                    if not title: 
                        title = "COMIC STORY"

                    w, h = img.size
                    
                    # Load Font
                    font_size = int(h / 10) 
                    try:
                        font = ImageFont.truetype("arial.ttf", font_size)
                    except:
                        try:
                            font = ImageFont.truetype("DejaVuSans.ttf", font_size)
                        except:
                            font = ImageFont.load_default()

                    # Wrap Text
                    # Estimate chars per line based on width. 
                    # Arial 100px roughly 50-60px width per char. 
                    # Image 1024 or 2048. 
                    # safer: 15 chars per line
                    lines = textwrap.wrap(title, width=15)
                    
                    # Calculate total height
                    line_height = font_size * 1.2
                    total_text_h = len(lines) * line_height
                    
                    # Start Y position (Top centered, or Middle if preferred?)
                    # User said "written over it". Top is standard.
                    current_y = h * 0.1
                    
                    outline_color = "black"
                    text_color = "white"
                    stroke_width = 3

                    for line in lines:
                        if hasattr(draw, "textbbox"):
                            bbox = draw.textbbox((0, 0), line, font=font)
                            text_w = bbox[2] - bbox[0]
                        else:
                            text_w = draw.textlength(line, font=font)
                        
                        x = (w - text_w) / 2
                        
                        if hasattr(draw, "text"):
                            draw.text((x, current_y), line, font=font, fill=text_color, stroke_width=stroke_width, stroke_fill=outline_color)
                        else:
                            draw.text((x, current_y), line, font=font, fill=text_color)
                            
                        current_y += line_height
                    
                    # Save back
                    out_buf = BytesIO()
                    img.save(out_buf, format="PNG")
                    img_bytes = out_buf.getvalue()

            except Exception as e:
                print(f"Warning: Could not overlay text on cover: {e}")

            image_url, thumb_url = s3.upload_image_bytes(img_bytes, category="output", filename=f"cover_{project_id}")

            # Update DB
            cover = {
                "status": "complete",
                "image_url": image_url,
                "thumb_url": thumb_url,
                "prompt": final_prompt,
                "approved": False
            }
            mongo.update_project(project_id, {"cover": cover})

            # --- CREDIT DEDUCTION (SUCCESS ONLY) ---
            if user_id and Config.ENABLE_CREDIT_SYSTEM:
                try:
                    credits.deduct_credits_and_log(
                        user_id=user_id,
                        amount=Config.COST_IMAGE,
                        service="Comic Cover Generation",
                        resource_type="image_generation",
                        reference_id=project_id,
                        metadata={"prompt": final_prompt}
                    )
                    print(f"💰 Credits deducted for cover of project {project_id}")
                except Exception as ce:
                    print(f"⚠️ Failed to deduct credits for cover: {ce}")

            print(f"✅ Cover generated for project {project_id}")

        except Exception as e:
            print(f"❌ Cover generation failed: {e}")
            try:
                mongo = MongoService()
                mongo.update_project(project_id, {"cover": {"status": "error", "error": str(e)}})
            except:
                pass

    def get_cover_status(self, project_id: str):
        project = self.mongo.get_project(project_id)
        return project.get("cover", {"status": "pending"})

    def approve_cover(self, project_id: str):
        project = self.mongo.get_project(project_id)
        cover = project.get("cover", {})
        cover["approved"] = True
        self.mongo.update_project(project_id, {"cover": cover})
        return {"status": "approved"}
