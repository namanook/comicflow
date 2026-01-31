"""BytePlus AI service for comic generation."""
import json
import logging
import time
from io import BytesIO
from typing import Any, Dict, Generator, List, Optional

import requests
from PIL import Image, ImageDraw

from app.config import Config

try:
    from byteplussdkarkruntime import Ark
except ImportError:
    Ark = None

logger = logging.getLogger("comic_flow.byteplus")

# Constants for prompts - avoiding string duplication
SCRIPT_SYSTEM_PROMPT = (
    "You are a comic book script writer. Analyze the story and break it into panels.\n\n"
    "CRITICAL RULES - FOLLOW EXACTLY:\n"
    "1. **STRICT PANEL COUNT**: \n"
    "   - For standard stories: Generate EXACTLY 8 panels.\n"
    "   - Only deviate if the story is extremely short (<50 words, then 4 panels) or extremely long (>500 words, then 12+ panels).\n"
    "2. Each panel should advance the story meaningfully with a clear narrative arc.\n"
    "3. **VISUAL GROUNDING**: Descriptions must be concrete and consistent. Avoid floating objects or hallucinatory details. "
    "   Specify the setting, character pose, and lighting for each panel.\n"
    "4. **CHARACTER CONSISTENCY**: ONLY use characters explicitly mentioned in the story.\n"
    "5. **STRIKE TENSION**: Include setup, rising action, climax, and resolution.\n"
    "6. **MANDATORY DIALOGUE**: Every panel MUST have a 'dialogue' field (Narrator or Character).\n\n"
    "Output format:\n"
    "{\n"
    '  "min_panels": 8,\n'
    '  "panels": [\n'
    '    {"panel_id": "panel_01", "description": "...", "dialogue": "Narrator: ...", "characters": ["name1"]},\n'
    "    ...\n"
    "  ]\n"
    "}\n\n"
    "Output ONLY valid JSON, no markdown."
)

IMAGE_SIZE = "2048x2048"
COMIC_STYLE_SUFFIX = "Style: American comic book, clean art, no text"


class BytePlusService:
    """Service for interacting with BytePlus AI APIs."""

    def __init__(self) -> None:
        """Initialize the BytePlus service."""
        self.api_key = Config.BYTEPLUS_API_KEY
        self.model_script = Config.BYTEPLUS_MODEL_SCRIPT
        self.model_image = Config.BYTEPLUS_MODEL_IMAGE
        self.client = self._initialize_client()

    def _initialize_client(self) -> Optional[Any]:
        """Initialize the Ark client."""
        if not self.api_key:
            logger.warning("BytePlus: No API key - running in mock mode")
            return None

        if not Ark:
            logger.warning("byteplussdkarkruntime not installed, using mocks")
            return None

        try:
            return Ark(
                api_key=self.api_key,
                base_url="https://ark.ap-southeast.bytepluses.com/api/v3"
            )
        except Exception as err:
            logger.error("Failed to initialize BytePlus Ark client: %s", err)
            return None

    def generate_script(self, story: str) -> Dict[str, Any]:
        """
        Generate a comic script from a story.

        Args:
            story: Full story with narrative arc.

        Returns:
            Dictionary with panels and min_panels.
        """
        if not self.client:
            mock = self._mock_script(story)
            return {"panels": mock, "min_panels": len(mock)}

        try:
            completion = self.client.chat.completions.create(
                model=self.model_script,
                messages=[
                    {"role": "system", "content": SCRIPT_SYSTEM_PROMPT},
                    {"role": "user", "content": f"Story:\n\n{story}"}
                ]
            )
            content = completion.choices[0].message.content
            return self._parse_script_response(content)

        except Exception as err:
            logger.error("Error generating script: %s", err)
            mock = self._mock_script(story)
            return {"panels": mock, "min_panels": len(mock)}

    def _parse_script_response(self, content: str) -> Dict[str, Any]:
        """Parse script generation response."""
        # Cleanup markdown
        if content.startswith("```"):
            content = content.replace("```json", "").replace("```", "")

        result = json.loads(content.strip())

        # Extract panels and min_panels
        panels_data = result.get("panels", result)
        min_panels = result.get("min_panels", len(panels_data))

        # Ensure panel_id exists
        for i, panel in enumerate(panels_data):
            if "panel_id" not in panel:
                panel["panel_id"] = f"panel_{i+1:02d}"

        return {"panels": panels_data, "min_panels": min_panels}

    def generate_title(self, story: str) -> str:
        """Generate a catchy comic book title from the story."""
        if not self.client:
            return "Epic Adventure"

        try:
            completion = self.client.chat.completions.create(
                model=self.model_script,
                messages=[
                    {"role": "system", "content": "Generate a short, catchy title (max 5 words)."},
                    {"role": "user", "content": story[:500]}
                ]
            )
            return completion.choices[0].message.content.strip().strip('"')
        except Exception:
            return "Epic Adventure"

    def generate_script_stream(self, story: str) -> Generator[Dict[str, Any], None, None]:
        """
        Stream script generation chunks.

        Args:
            story: The story to convert to script.

        Yields:
            Dictionary with type and data.
        """
        if not self.client:
            yield {"type": "chunk", "data": "Simulating AI writer..."}
            time.sleep(1)
            mock_panels = self._mock_script(story)
            yield {"type": "complete", "data": mock_panels}
            return

        try:
            stream = self.client.chat.completions.create(
                model=self.model_script,
                messages=[
                    {"role": "system", "content": SCRIPT_SYSTEM_PROMPT},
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

            yield from self._finalize_script_stream(accumulated)

        except Exception as err:
            yield {"type": "error", "data": str(err)}

    def _finalize_script_stream(
        self, accumulated: str
    ) -> Generator[Dict[str, Any], None, None]:
        """Finalize streamed script and parse JSON."""
        if accumulated.startswith("```"):
            accumulated = accumulated.replace("```json", "").replace("```", "")

        try:
            result = json.loads(accumulated.strip())
            panels_data, min_panels = self._extract_panels_data(result)

            for i, panel in enumerate(panels_data):
                if "panel_id" not in panel:
                    panel["panel_id"] = f"panel_{i+1:02d}"

            yield {
                "type": "complete",
                "data": {"panels": panels_data, "min_panels": min_panels}
            }
        except json.JSONDecodeError:
            yield {"type": "error", "message": "Failed to parse JSON"}

    @staticmethod
    def _extract_panels_data(result: Any) -> tuple:
        """Extract panels data from result."""
        if isinstance(result, dict) and "panels" in result:
            return result["panels"], result.get("min_panels", len(result["panels"]))
        return result, len(result)

    def _mock_script(self, story: str) -> List[Dict[str, Any]]:
        """Generate mock script for testing."""
        return [
            {
                "panel_id": f"panel_{i:02d}",
                "description": f"Panel {i} visual for: {story[:50]}",
                "dialogue": f"Dialogue line {i}",
                "characters": ["hero"] if i % 2 else ["hero", "villain"]
            }
            for i in range(1, 5)
        ]

    def generate_character_image(self, character_name: str, prompt: str) -> bytes:
        """
        Generate a character image.

        Args:
            character_name: Name of the character.
            prompt: Text prompt for image generation.

        Returns:
            PNG image bytes.
        """
        if not self.client:
            return self._mock_image(prompt)

        try:
            full_prompt = f"Character sheet for {character_name}: {prompt}, white background, high quality"
            return self._generate_image(full_prompt)
        except Exception as err:
            logger.error("Error generating character image: %s", err)
            return self._mock_image(prompt)

    def generate_panel_image(self, panel_id: str, prompt: str) -> bytes:
        """
        Generate a panel image with retry logic for sensitive content.

        Args:
            panel_id: Panel identifier.
            prompt: Image generation prompt.

        Returns:
            PNG image bytes.
        """
        if not self.client:
            return self._mock_image(prompt)

        for attempt, modified_prompt in enumerate(self._get_retry_prompts(prompt)):
            try:
                logger.info("Generating panel %s (Attempt %d)", panel_id, attempt + 1)
                return self._generate_image(modified_prompt)
            except Exception as err:
                if not self._is_sensitive_content_error(err):
                    logger.error("Error generating panel image: %s", err)
                    break
                logger.warning("Sensitive content detected (Attempt %d)", attempt + 1)

        return self._mock_image(prompt)

    def _get_retry_prompts(self, original_prompt: str) -> Generator[str, None, None]:
        """Generate retry prompts with increasing simplification."""
        yield original_prompt

        # Strategy 1: Remove Action section
        parts = original_prompt.split("Action:")
        modified = parts[0]
        if "Style:" in original_prompt:
            modified += " " + original_prompt.split("Style:")[-1]
        else:
            modified += f" {COMIC_STYLE_SUFFIX}"
        yield modified

        # Strategy 2: First sentence only
        safe_desc = original_prompt.split('.')[0]
        if len(safe_desc) < 5:
            safe_desc = "Comic book panel art"
        yield f"{safe_desc}. Style: comic book, colorful, clean art, no text."

        # Strategy 3: Generic safe fallback
        yield "Comic book panel art, high quality, vivid colors, detailed background."

    @staticmethod
    def _is_sensitive_content_error(error: Exception) -> bool:
        """Check if error is due to sensitive content."""
        error_str = str(error).lower()
        return "sensitive" in error_str

    def generate_cover_image(self, prompt: str) -> bytes:
        """Generate a comic book cover image."""
        if not self.client:
            return self._mock_image(prompt)

        try:
            logger.info("Generating Cover Image: %s...", prompt[:50])
            return self._generate_image(prompt)
        except Exception as err:
            logger.error("Error generating cover: %s", err)
            return self._mock_image(prompt)

    def _generate_image(self, prompt: str) -> bytes:
        """Generate image using BytePlus API."""
        images_response = self.client.images.generate(
            model=self.model_image,
            prompt=prompt,
            size=IMAGE_SIZE,
            response_format="url",
            watermark=False
        )
        image_url = images_response.data[0].url
        resp = requests.get(image_url, timeout=30)
        return resp.content

    @staticmethod
    def _mock_image(prompt: str) -> bytes:
        """Generate a mock placeholder image."""
        img = Image.new("RGB", (1024, 1024), (200, 200, 200))
        draw = ImageDraw.Draw(img)
        draw.text((50, 50), f"MOCK: {prompt[:50]}...", fill=(0, 0, 0))
        buf = BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return buf.getvalue()
