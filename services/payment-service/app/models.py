from sqlalchemy import Boolean, Date, Index, text, BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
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
    attempts: Mapped[int] = mapped_column(Integer,default=0,server_default='0')
    next_attempt: Mapped[object] = mapped_column(DateTime(timezone=True),default=now,server_default=text('now()'))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True),default=now,server_default=text('now()'))


class Refund(Base):
    __tablename__ = 'refunds'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    payment_id: Mapped[str] = mapped_column(ForeignKey('payments.id'), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey('gateway_transactions.id'))
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(30), default='AWAITING_BANK_INFO', index=True)
    gateway_request_id: Mapped[str] = mapped_column(String(40), unique=True)
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)
    method: Mapped[str] = mapped_column(String(30),default='MANUAL_BANK_TRANSFER',server_default='GATEWAY_VNPAY')
    code: Mapped[str | None] = mapped_column(String(30))
    customer_name: Mapped[str] = mapped_column(String(150),default='',server_default='')
    customer_email: Mapped[str] = mapped_column(String(254),default='',server_default='')
    customer_id: Mapped[str | None] = mapped_column(String(36),index=True)
    rental_id: Mapped[str | None] = mapped_column(String(100),index=True)
    business_key: Mapped[str | None] = mapped_column(String(150))
    reason: Mapped[str] = mapped_column(String(40),default='SAGA_COMPENSATION',server_default='LEGACY_REVIEW')
    bank_info: Mapped[dict] = mapped_column(JSONB,default=dict,server_default=text("'{}'::jsonb"))
    bank_snapshot: Mapped[dict] = mapped_column(JSONB,default=dict,server_default=text("'{}'::jsonb"))
    claimed_by: Mapped[str | None] = mapped_column(String(36))
    confirmed_by: Mapped[str | None] = mapped_column(String(36))
    bank_info_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    processing_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    transferred_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    sender_bank_bin: Mapped[str | None] = mapped_column(String(6))
    bank_transaction_ref: Mapped[str | None] = mapped_column(String(100))
    transfer_day: Mapped[object | None] = mapped_column(Date)
    note: Mapped[str] = mapped_column(Text,default='',server_default='')
    legacy_snapshot: Mapped[dict] = mapped_column(JSONB,default=dict,server_default=text("'{}'::jsonb"))
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True),default=now,onupdate=now,server_default=text('now()'))
    __table_args__ = (CheckConstraint('amount > 0'),UniqueConstraint('code',name='uq_refunds_code'),UniqueConstraint('business_key',name='uq_refunds_business_key'),CheckConstraint("method IN ('GATEWAY_VNPAY','MANUAL_BANK_TRANSFER')",name='refund_method_valid'),UniqueConstraint('sender_bank_bin','bank_transaction_ref','transfer_day',name='uq_manual_bank_transfer'),Index('ix_refunds_customer_created_id','customer_id','created_at','id'))


class RefundOperation(Base):
    __tablename__='refund_operations'
    id: Mapped[str] = mapped_column(String(100),primary_key=True)
    refund_id: Mapped[str] = mapped_column(ForeignKey('refunds.id'),index=True)
    actor: Mapped[str] = mapped_column(String(36))
    kind: Mapped[str] = mapped_column(String(30))
    fingerprint: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True),default=now)


class RefundHistory(Base):
    __tablename__='refund_history'
    id: Mapped[str] = mapped_column(String(36),primary_key=True)
    refund_id: Mapped[str] = mapped_column(ForeignKey('refunds.id'),index=True)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(40))
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30))
    detail: Mapped[dict] = mapped_column(JSONB,default=dict)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True),default=now)


class RefundEvidence(Base):
    __tablename__='refund_evidence'
    id: Mapped[str] = mapped_column(String(36),primary_key=True)
    refund_id: Mapped[str] = mapped_column(ForeignKey('refunds.id'),index=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    file_hash: Mapped[str] = mapped_column(String(64))
    filename: Mapped[str] = mapped_column(String(100),unique=True)
    actor: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True),default=now)
    __table_args__=(UniqueConstraint('refund_id','content_hash',name='uq_refund_evidence_content'),)
