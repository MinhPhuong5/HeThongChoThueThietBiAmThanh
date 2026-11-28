from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from common.runtime import Base, now


class Payment(Base):
    __tablename__ = 'payments'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    reference: Mapped[str] = mapped_column(String(100), unique=True)
    kind: Mapped[str] = mapped_column(String(20))
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(20), default='PENDING', index=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    url: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (CheckConstraint('amount > 0'),)


class Transaction(Base):
    __tablename__ = 'gateway_transactions'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    payment_id: Mapped[str] = mapped_column(ForeignKey('payments.id'), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    pay_date: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)


class Event(Base):
    __tablename__ = 'gateway_events'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payment_id: Mapped[str] = mapped_column(ForeignKey('payments.id'), index=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    delivered: Mapped[bool] = mapped_column(default=False, index=True)


class Refund(Base):
    __tablename__ = 'refunds'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    payment_id: Mapped[str] = mapped_column(ForeignKey('payments.id'), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey('gateway_transactions.id'))
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(30), default='PENDING', index=True)
    gateway_request_id: Mapped[str] = mapped_column(String(40), unique=True)
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (CheckConstraint('amount > 0'),)
