"""MongoDB service for project and chat management."""
from datetime import datetime, timezone
from typing import Any, Dict, List

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import MongoClient

from app.config import Config

class MongoService:
    def __init__(self):
        self.client = MongoClient(
            Config.MONGO_URI,
            serverSelectionTimeoutMS=30000,  # 30 second timeout
            connectTimeoutMS=30000,
            socketTimeoutMS=30000
        )
        self.db = self.client[Config.MONGO_DB]
        self.projects = self.db["projects"]
        self.chat = self.db["chat_messages"]

    def create_project(self, user_id: str, concept: str) -> str:
        # Convert user_id to ObjectId if possible for proper linking
        try:
            uid = ObjectId(user_id)
        except InvalidId:
            uid = user_id

        doc = {
            "user_id": uid,
            "concept": concept,
            "story": "",
            "story_approved": False,
            "script": [],
            "script_approved": False,
            "characters": [],
            "characters_approved": False,
            "panels": [],
            "pages": [],
            "created_at": datetime.now(timezone.utc),
            "status": "concept_received"
        }
        result = self.projects.insert_one(doc)
        return str(result.inserted_id)

    def get_project(self, project_id: str) -> Dict[str, Any]:
        return self.projects.find_one({"_id": ObjectId(project_id.strip())})

    def update_project(self, project_id: str, update: Dict[str, Any]):
        self.projects.update_one({"_id": ObjectId(project_id.strip())}, {"$set": update})

    def update_character_status(self, project_id: str, character_id: str, update_fields: Dict[str, Any]):
        """Atomic update for a specific character in the array."""
        query = {
            "_id": ObjectId(project_id.strip()),
            "characters.character_id": character_id
        }
        # Build the $set operation for array elements
        set_op = {f"characters.$.{k}": v for k, v in update_fields.items()}
        self.projects.update_one(query, {"$set": set_op})

    def update_panel_status(self, project_id: str, panel_id: str, update_fields: Dict[str, Any]):
        """Atomic update for a specific panel in the array."""
        query = {
            "_id": ObjectId(project_id.strip()),
            "panels.panel_id": panel_id
        }
        # Build the $set operation for array elements
        set_op = {f"panels.$.{k}": v for k, v in update_fields.items()}
        self.projects.update_one(query, {"$set": set_op})

    def append_chat(self, project_id: str, message: Dict[str, Any]):
        message["project_id"] = ObjectId(project_id.strip())
        message["created_at"] = datetime.now(timezone.utc)
        self.chat.insert_one(message)

    def get_chat(self, project_id: str) -> List[Dict[str, Any]]:
        return list(self.chat.find({"project_id": ObjectId(project_id.strip())}).sort("created_at", 1))
