from sqlalchemy import Column, Integer, String, DateTime, text
from datetime import datetime
from app.models.base import Base


class UserCreditBalance(Base):
    __tablename__ = "user_credit_balances"

    user_id = Column(
        "userId", # Explicit mapping
        String(36),
        primary_key=True,
        nullable=False,
    )

    balance = Column(
        Integer,
        nullable=False,
        default=0,
    )

    version = Column(
        Integer,
        nullable=False,
        default=0,
    )

    created_at = Column(
        "createdAt",
        DateTime,
        nullable=False,
        server_default=text("now()"),
    )

    updated_at = Column(
        "updatedAt",
        DateTime,
        nullable=False,
        server_default=text("now()"),
        onupdate=datetime.utcnow,
    )

    __mapper_args__ = {
        "version_id_col": version,
    }