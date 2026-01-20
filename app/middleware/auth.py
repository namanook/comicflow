"""Database connection helpers for Comic Flow API."""
import logging

from pymongo import MongoClient
from pymongo.database import Database

from app.config import Config

logger = logging.getLogger("comic_flow.db")


def get_auth_db() -> Database:
    """
    Get the authentication/credits database connection.
    
    This function provides access to the 'xelta' database which contains:
    - users collection (for credit balances)
    - credit_transactions collection (for credit history)
    
    Note: User authentication is now handled via stateless JWT cookies.
    This function is only used for credit-related database operations.
    
    Returns:
        MongoDB database object
    """
    client: MongoClient = MongoClient(Config.MONGO_URI)
    return client[Config.AUTH_MONGO_DB]
