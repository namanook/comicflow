from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import logging
from app.config import Config

logger = logging.getLogger("comic_flow.db")

# Use DATABASE_URL from Config
DATABASE_URL = Config.DATABASE_URL

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is not set in environment variables.")

engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine)

def init_db():
    """Verify database connection on startup."""
    try:
        # Try to connect and execute a simple query
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        print("\n✅ db connected\n")
        logger.info("Successfully connected to the database.")
        return True
    except Exception as e:
        logger.error(f"Failed to connect to the database: {str(e)}")
        print(f"\n❌ Failed to connect to the database: {str(e)}\n")
        return False