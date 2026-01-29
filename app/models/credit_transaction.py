import uuid
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    Enum,
    JSON,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import Base


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"

    # ===============================
    # PRIMARY KEY
    # ===============================
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )

    # ===============================
    # CORE FIELDS (Mapped to camelCase SQL columns)
    # ===============================
    user_id = Column(
        "userId",
        String(36),
        nullable=False,
        comment="User identifier",
    )

    subscription_id = Column(
        "subscriptionId",
        UUID(as_uuid=True),
        nullable=True,
        comment="Subscription reference (nullable)",
    )

    reason = Column(
        String(30),
        nullable=False,
        comment="subscription_activation | usage | refund | manual",
    )

    credits = Column(
        Integer,
        nullable=False,
        comment="+ve = credit, -ve = debit",
    )

    direction = Column(
        Enum("credit", "debit", name="credit_direction"),
        nullable=False,
        default="credit",
    )

    reference_id = Column(
        "referenceId",
        String(255),
        nullable=False,
        unique=True,
        comment="paymentId | webhookId | jobId",
    )

    source = Column(
        String(30),
        nullable=False,
        default="Comic Flow",
    )

    balance_after = Column(
        "balanceAfter",
        Integer,
        nullable=True,
    )

    tx_metadata = Column(
        "metadata", 
        JSON,
        nullable=True,
    )

    created_at = Column(
        "createdAt",
        DateTime,
        nullable=False,
        default=datetime.utcnow,
    )

    # ===============================
    # INDEXES
    # ===============================
    __table_args__ = (
        Index("idx_credit_tx_user_id", "userId"),
        Index("idx_credit_tx_subscription_id", "subscriptionId"),
    )