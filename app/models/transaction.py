"""Transaction ORM models for PayFlow API."""

from datetime import datetime
from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, Index, Enum
from sqlalchemy.orm import DeclarativeBase, relationship
import enum


class Base(DeclarativeBase):
    pass


class TransactionStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String(36), primary_key=True)
    merchant_id = Column(String(36), ForeignKey("merchants.id"), nullable=False)
    customer_email = Column(String(255), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), default="USD")
    status = Column(
        Enum(TransactionStatus),
        default=TransactionStatus.PENDING,
        nullable=False,
    )
    reference = Column(String(64), unique=True, nullable=False)
    description = Column(String(500))
    payment_method = Column(String(50))
    processor_id = Column(String(100))  # External payment processor reference
    fee_amount = Column(Numeric(12, 2), default=0)
    net_amount = Column(Numeric(12, 2))  # amount - fee_amount
    refunded_amount = Column(Numeric(12, 2), default=0)
    metadata_json = Column(String)  # JSON string for flexible metadata
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_transactions_merchant_status", "merchant_id", "status"),
        Index("ix_transactions_merchant_created", "merchant_id", "created_at"),
        Index("ix_transactions_reference", "reference", unique=True),
    )


class Refund(Base):
    __tablename__ = "refunds"

    id = Column(String(36), primary_key=True)
    transaction_id = Column(String(36), ForeignKey("transactions.id"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    reason = Column(String(50), default="customer_request")
    status = Column(String(20), default="pending")
    processor_refund_id = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    transaction = relationship("Transaction", backref="refunds")
