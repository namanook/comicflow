import json
from typing import List, Dict
from app.config import Config
import os
try:
    from byteplussdkarkruntime import Ark
except ImportError:
    Ark = None

class BytePlusService:
    def __init__(self):
        self.api_key = Config.BYTEPLUS_API_KEY
        self.model_script = Config.BYTEPLUS_MODEL_SCRIPT
        self.model_image = Config.BYTEPLUS_MODEL_IMAGE
        
        if not self.api_key:
            # No API key provided - use mock mode
            self.client = None
            print("BytePlus: No API key - running in mock mode")
        elif Ark:
            try:
                self.client = Ark(
                    api_key=self.api_key,
                    base_url="https://ark.ap-southeast.bytepluses.com/api/v3"
                )
            except Exception as e:
                print(f"Warning: Failed to initialize BytePlus Ark client: {e}")
                self.client = None
        else:
            self.client = None
            print("Warning: byteplussdkarkruntime not installed, service will use mocks.")

    def generate_script(self, story: str) -> List[Dict]:
        """
        INPUT: Full story with narrative arc
        OUTPUT: list of panels with AI-determined minimum count
        """
        if not self.client:
            return self._mock_script(story)


        # Enhanced prompt to analyze story and determine optimal panel count
        system_prompt = (
            "You are a comic book script writer. Analyze the story and break it into panels.\n\n"
            "CRITICAL RULES - FOLLOW EXACTLY:\n"
            "1. **STRICT PANEL COUNTS**: \n   - Short Story (<150 words): output 3-6 panels MAX.\n   - Medium Story: 8-12 panels.\n   - Long Story: 15+ panels.\n   DO NOT EXCEED THESE LIMITS.\n"
            "2. Each panel should advance the story meaningfully\n"
            "3. Include setup, rising action, climax, and resolution\n"
            "4. **CHARACTER CONSISTENCY**: ONLY use characters explicitly mentioned in the story. DO NOT introduce new characters.\n"
            "5. **STAY ON PLOT**: Follow the exact storyline provided. Do NOT deviate or add random events.\n"
            "6. **NO RANDOM APPEARANCES**: Characters can only appear in scenes where the story places them.\n"
            "7. Keep the tone consistent with the story. Avoid adding elements not in the original story.\n"
            "8. Each panel needs: panel_id, description, characters, dialogue.\n"
            "9. **MANDATORY DIALOGUE**: Every panel MUST have a 'dialogue' field. If no character speaks, provide a Caption or Narration. Do not leave it empty.\n\n"
            "Output format:\n"
            "{\n"
            '  "min_panels": <number>,\n'
            '  "panels": [\n'
            '    {"panel_id": "panel_01", "description": "...", "dialogue": "Narrator: ...", "characters": ["name1"]},\n'
            "    ...\n"
            "  ]\n"
            "}\n\n"
            "Output ONLY valid JSON, no markdown."
        )
        
        try:
            completion = self.client.chat.completions.create(
                model=self.model_script,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Story:\n\n{story}"}
                ]
            )
            content = completion.choices[0].message.content
            
            # Cleanup markdown
            if content.startswith("```"):
                content = content.replace("```json", "").replace("```", "")
            
            # Parse JSON
            result = json.loads(content.strip())
            
            # Extract panels and min_panels
            panels_data = result.get("panels", result)  # Fallback if no wrapper
            min_panels = result.get("min_panels", len(panels_data))
            
            # Ensure panel_id exists
            for i, p in enumerate(panels_data):
                if "panel_id" not in p:
                    p["panel_id"] = f"panel_{i+1:02d}"
                    
            return {"panels": panels_data, "min_panels": min_panels}
            
        except Exception as e:
            print(f"Error generating script: {e}")
            mock = self._mock_script(story)
            return {"panels": mock, "min_panels": len(mock)}

    def generate_title(self, story: str) -> str:
        """Generate a catchy comic book title from the story"""
        if not self.client:
            return "UNTITLED CHRONICLES"
            
        system_prompt = (
            "You are a comic book editor. Read the story and Create a CATCHY, SHORT Title (max 5 words). "
            "Output ONLY the title text. No quotes."
        )
        try:
            completion = self.client.chat.completions.create(
                model=self.model_script,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": story[:1000]} # Limit input length just in case
                ]
            )
            title = completion.choices[0].message.content.strip().replace('"', '').upper()
            return title
        except Exception as e:
            print(f"Error generating title: {e}")
            return "THE ADVENTURE"

    def generate_script_stream(self, story: str):
        """
        Generator function for streaming script generation
        Yields chunks as they arrive from the LLM
        """
        if not self.client:
            # Mock streaming
            yield {"type": "chunk", "data": "Simulating AI writer..."}
            import time
            time.sleep(1)
            mock_panels = self._mock_script(story)
            yield {"type": "complete", "data": mock_panels}
            return

        system_prompt = (
            "You are a comic book script writer. Analyze the story and break it into panels.\n\n"
            "CRITICAL RULES - FOLLOW EXACTLY:\n"
            "1. **STRICT PANEL COUNTS**: \n   - Short Story (<150 words): output 3-6 panels MAX.\n   - Medium Story: 8-12 panels.\n   - Long Story: 15+ panels.\n   DO NOT EXCEED THESE LIMITS.\n"
            "2. Each panel should advance the story meaningfully\n"
            "3. Include setup, rising action, climax, and resolution\n"
            "4. **CHARACTER CONSISTENCY**: ONLY use characters explicitly mentioned in the story. DO NOT introduce new characters.\n"
            "5. **STAY ON PLOT**: Follow the exact storyline provided. Do NOT deviate or add random events.\n"
            "6. **NO RANDOM APPEARANCES**: Characters can only appear in scenes where the story places them.\n"
            "7. Keep the tone consistent with the story. Avoid adding elements not in the original story.\n"
            "8. Each panel needs: panel_id, description, characters, dialogue.\n"
            "9. **MANDATORY DIALOGUE**: Every panel MUST have a 'dialogue' field. If no character speaks, provide a Caption or Narration. Do not leave it empty.\n\n"
            "Output format:\n"
            "{\n"
            '  "min_panels": <number>,\n'
            '  "panels": [\n'
            '    {"panel_id": "panel_01", "description": "...", "dialogue": "Narrator: ...", "characters": ["name1"]},\n'
            "    ...\n"
            "  ]\n"
            "}\n\n"
            "Output ONLY valid JSON, no markdown."
        )
        
        try:
            stream = self.client.chat.completions.create(
                model=self.model_script,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": story}
                ],
                stream=True
            )
            
            accumulated = ""
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    accumulated += content
                    yield {"type": "chunk", "data": content}
            
            # Parse final JSON
            if accumulated.startswith("```"):
                accumulated = accumulated.replace("```json", "").replace("```", "")
            
            try:
                result = json.loads(accumulated.strip())
                
                # Handle new format with min_panels wrapper
                if isinstance(result, dict) and "panels" in result:
                    panels_data = result["panels"]
                    min_panels = result.get("min_panels", len(panels_data))
                else:
                    # Fallback to old format (just a list)
                    panels_data = result
                    min_panels = len(panels_data)
                
                # Ensure panel_id exists
                for i, p in enumerate(panels_data):
                    if "panel_id" not in p:
                        p["panel_id"] = f"panel_{i+1:02d}"
                
                yield {"type": "complete", "data": {"panels": panels_data, "min_panels": min_panels}}
            except json.JSONDecodeError:
                yield {"type": "error", "message": "Failed to parse JSON"}
                
        except Exception as e:
            yield {"type": "error", "data": str(e)}

    def _mock_script(self, story: str) -> List[Dict]:
        panels = []
        for i in range(1, 5):
            panels.append({
                "panel_id": f"panel_{i:02d}",
                "description": f"Panel {i} visual for: {story}",
                "dialogue": f"Dialogue line {i}",
                "characters": ["hero"] if i % 2 else ["hero", "villain"]
            })
        return panels

    def generate_character_image(self, character_name: str, prompt: str) -> bytes:
        """
        INPUT: character_name + text prompt
        OUTPUT: raw PNG bytes
        """
        if not self.client:
            return self._mock_image(prompt)
            
        try:
            # Real call to Seedream/CV model
            full_prompt = f"Character sheet for {character_name}: {prompt}, white background, high quality"
            images_response = self.client.images.generate(
                model=self.model_image,
                prompt=full_prompt,
                size="2048x2048", # Restored to 2048x2048 (Model requires 3.6MP+)
                response_format="url", # SDK usually returns URL
                watermark=False
            )
            image_url = images_response.data[0].url
            
            # Download the image to bytes
            import requests
            resp = requests.get(image_url)
            return resp.content
            
        except Exception as e:
            print(f"Error generating character image: {e}")
            return self._mock_image(prompt)

    def generate_panel_image(self, panel_id: str, prompt: str) -> bytes:
        """
        INPUT: comprehensive prompt string
        OUTPUT: raw PNG bytes
        """
        if not self.client:
            return self._mock_image(prompt)

        # Retry loop for sensitive content
        current_prompt = prompt
        attempts = 0
        max_attempts = 4
        
        while attempts < max_attempts:
            try:
                print(f"Generating panel {panel_id} (Attempt {attempts+1})...")
                images_response = self.client.images.generate(
                    model=self.model_image,
                    prompt=current_prompt,
                    size="2048x2048",
                    response_format="url",
                    watermark=False
                )
                image_url = images_response.data[0].url
                
                # Fetch bytes
                import requests
                resp = requests.get(image_url)
                return resp.content
                
            except Exception as e:
                error_str = str(e)
                if "Sensitive" in error_str or "sensitive" in error_str:
                    print(f"Sensitive content detected (Attempt {attempts+1}): {e}")
                    attempts += 1
                    
                    # Simplify logic based on attempt number
                    if attempts == 1:
                        # Strategy 1: Remove "Action" middle part
                        parts = prompt.split("Action:")
                        current_prompt = parts[0]
                        if "Style:" in prompt:
                            current_prompt += " " + prompt.split("Style:")[-1]
                        else:
                            current_prompt += " Style: American comic book, clean art, no text"
                        print(f"Retrying with Strategy 1 (No Action): {current_prompt[:100]}...")
                        
                    elif attempts == 2:
                        # Strategy 2: First Sentence Only (Subject Subject)
                        safe_desc = prompt.split('.')[0]
                        if len(safe_desc) < 5: safe_desc = "Comic book panel art"
                        current_prompt = f"{safe_desc}. Style: comic book, colorful, clean art, no text, no speech bubbles."
                        print(f"Retrying with Strategy 2 (First Sentence): {current_prompt[:100]}...")

                    elif attempts == 3:
                        # Strategy 3: Generic safe fallback (Nuclear option)
                        current_prompt = "Comic book panel art, high quality, vivid colors, detailed background. Scene."
                        print(f"Retrying with Strategy 3 (Generic Safe): {current_prompt}")
                        
                    else:
                        print("All retry strategies failed.")
                        break # Exit loop fallback to mock 
                else:
                    # Non-sensitive error (e.g. rate limit, network), don't endless retry
                    print(f"Error generating panel image: {e}")
                    break

        return self._mock_image(prompt)

    def generate_cover_image(self, prompt: str) -> bytes:
        """
        Generate a comic book cover image
        """
        if not self.client:
            return self._mock_image(prompt)

        try:
            print(f"Generating Cover Image: {prompt[:50]}...")
            images_response = self.client.images.generate(
                model=self.model_image,
                prompt=prompt,
                size="2048x2048",
                response_format="url",
                watermark=False
            )
            image_url = images_response.data[0].url
            
            import requests
            resp = requests.get(image_url)
            return resp.content
            
        except Exception as e:
            print(f"Error generating cover: {e}")
            return self._mock_image(prompt)

    def _mock_image(self, prompt: str) -> bytes:
        from PIL import Image, ImageDraw
        from io import BytesIO
        img = Image.new("RGB", (1024, 1024), (200, 200, 200))
        d = ImageDraw.Draw(img)
        d.text((50, 50), f"MOCK: {prompt[:50]}...", fill=(0, 0, 0))
        buf = BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return buf.getvalue()
