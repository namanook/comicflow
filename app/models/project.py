from dataclasses import dataclass, field
from typing import List, Dict, Optional

@dataclass
class ChatMessage:
    role: str          # "user" | "assistant" | "system"
    content: str
    step: Optional[str] = None  # "story", "script", "character", "panel", "page"
    attachments: List[Dict] = field(default_factory=list)  # S3 URLs etc.

@dataclass
class ComicScriptPanel:
    panel_id: str
    description: str
    dialogue: str
    characters: List[str]  # character_ids

@dataclass
class ComicCharacter:
    character_id: str
    name: str
    prompt: str           # text description
    palette: Dict[str,str]  # color hints
    image_url: Optional[str] = None
    thumb_url: Optional[str] = None

@dataclass
class ComicPanelImage:
    panel_id: str
    image_url: str
    prompt: str = ""
    thumb_url: Optional[str] = None
    characters: List[str] = field(default_factory=list)

@dataclass
class PageLayout:
    page_number: int
    panel_ids: List[str]
    image_url: Optional[str] = None
    thumb_url: Optional[str] = None
