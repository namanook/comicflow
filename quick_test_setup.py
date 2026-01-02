"""Quick script to add test data to a project for testing"""
from pymongo import MongoClient
from bson import ObjectId
from app.config import Config

project_id = "6954b4963c5240383872e864"

# Connect
client = MongoClient(
    Config.MONGO_URI,
    serverSelectionTimeoutMS=30000,
    connectTimeoutMS=30000,
    socketTimeoutMS=30000
)
db = client[Config.MONGO_DB]

# Add mock script and story
db.projects.update_one(
    {"_id": ObjectId(project_id)},
    {"$set": {
        "story": "A brave knight named Sir Gareth discovers a magical sword in an ancient forest. He must use it to defeat the evil dragon Scorath who threatens the kingdom. After an epic battle, Sir Gareth triumphs and becomes a legend.",
        "story_approved": True,
        "script": [
            {
                "panel_id": "panel_01",
                "description": "Sir Gareth finding the magical sword in the forest",
                "dialogue": "By the heavens! A legendary blade!",
                "characters": ["Knight"]
            },
            {
                "panel_id": "panel_02",
                "description": "The dragon Scorath breathing fire over the village",
                "dialogue": "Dragon: Feel my wrath, mortals!",
                "characters": ["Dragon"]
            },
            {
                "panel_id": "panel_03",
                "description": "Epic battle between Knight and Dragon",
                "dialogue": "Knight: For the kingdom!",
                "characters": ["Knight", "Dragon"]
            },
            {
                "panel_id": "panel_04",
                "description": "Knight victorious, dragon defeated",
                "dialogue": "Narrator: And thus, peace was restored.",
                "characters": ["Knight"]
            }
        ],
        "script_approved": True,
        "status": "script_approved"
    }}
)

print("✅ Mock script added to project!")
print(f"Project ID: {project_id}")
print("Now you can extract characters and test!")
