import uuid
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from common.runtime import Base, now


def uid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    password_hash: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default='ACTIVE', server_default='ACTIVE')
    role: Mapped[str] = mapped_column(String(16), default='CUSTOMER')
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (CheckConstraint("role IN ('CUSTOMER','ADMIN')"),CheckConstraint("status IN ('ACTIVE','INACTIVE')",name='user_status_valid'),Index('ix_users_name_id','name','id'))


class Order(Base):
    __tablename__ = 'rental_orders'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    status: Mapped[str] = mapped_column(String(30), default='RESERVING', index=True)
    start_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    total: Mapped[int] = mapped_column(BigInteger, default=0)
    daily_total: Mapped[int] = mapped_column(BigInteger, default=0)
    workflow_version: Mapped[str] = mapped_column(String(20),default='OFFLINE_V1',server_default='OFFLINE_V1')
    handover_at: Mapped[object | None] = mapped_column(DateTime(timezone=True),nullable=True)
    returned_at: Mapped[object | None] = mapped_column(DateTime(timezone=True),nullable=True)
    overdue_amount: Mapped[int] = mapped_column(BigInteger,default=0,server_default='0')
    compensation_amount: Mapped[int] = mapped_column(BigInteger,default=0,server_default='0')
    delivery_address: Mapped[str | None] = mapped_column(String(500),nullable=True)
    shipping_fee: Mapped[int] = mapped_column(BigInteger,default=0,server_default='0')
    group_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    payment_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    payment_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    refund_revision: Mapped[int] = mapped_column(BigInteger,default=0,server_default='0')
    refund_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (CheckConstraint('end_at > start_at'), CheckConstraint('shipping_fee >= 0',name='rental_shipping_nonnegative'), CheckConstraint('total >= 0 AND daily_total >= 0'),Index('ix_rental_orders_created_id','created_at','id'),Index('ix_rental_orders_user_status','user_id','status','created_at'))


class Item(Base):
    __tablename__ = 'rental_items'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    order_id: Mapped[str] = mapped_column(ForeignKey('rental_orders.id'), index=True)
    type_id: Mapped[str] = mapped_column(String(36))
    name: Mapped[str] = mapped_column(String(150))
    quantity: Mapped[int] = mapped_column(Integer)
    daily_rate: Mapped[int] = mapped_column(BigInteger)
    category_id: Mapped[str | None] = mapped_column(String(36),nullable=True)
    category_name: Mapped[str | None] = mapped_column(String(150),nullable=True)
    rental_amount: Mapped[int] = mapped_column(BigInteger,default=0,server_default='0')
    allocations: Mapped[list] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint('order_id', 'type_id'), CheckConstraint('quantity > 0 AND daily_rate > 0'))


class Extension(Base):
    __tablename__ = 'rental_extensions'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    order_id: Mapped[str] = mapped_column(ForeignKey('rental_orders.id'), index=True)
    old_end: Mapped[object] = mapped_column(DateTime(timezone=True))
    new_end: Mapped[object] = mapped_column(DateTime(timezone=True))
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(30), default='PENDING_PAYMENT')
    payment_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    payment_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    group_id: Mapped[str | None] = mapped_column(String(100), nullable=True)


class Obligation(Base):
    __tablename__ = 'financial_obligations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    order_id: Mapped[str] = mapped_column(ForeignKey('rental_orders.id'), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(20), default='UNPAID')
    batch_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    __table_args__ = (CheckConstraint('amount > 0'),Index('ix_obligations_user_status','user_id','status'))


class Receipt(Base):
    __tablename__ = 'receipts'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    payment_id: Mapped[str] = mapped_column(String(100), unique=True)
    snapshot: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)


    __table_args__ = (Index('ix_receipts_user_created','user_id','created_at'),)


class Record(Base):
    __tablename__ = 'workflow_records'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    order_id: Mapped[str] = mapped_column(ForeignKey('rental_orders.id'), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    actor: Mapped[str] = mapped_column(ForeignKey('users.id'))
    detail: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)


class Evidence(Base):
    __tablename__ = 'compensation_evidence'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    order_id: Mapped[str] = mapped_column(ForeignKey('rental_orders.id'), index=True)
    unit_id: Mapped[str] = mapped_column(String(36))
    actor: Mapped[str] = mapped_column(ForeignKey('users.id'))
    filename: Mapped[str] = mapped_column(String(100))
    mime: Mapped[str] = mapped_column(String(30))
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    __table_args__ = (UniqueConstraint('order_id', 'unit_id', 'content_hash', name='unique_evidence_content'),)


class Saga(Base):
    workflow_version: Mapped[str] = mapped_column(String(20),default='OFFLINE_V1',server_default='OFFLINE_V1')
    __tablename__ = 'saga_operations'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    order_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(30))
    state: Mapped[str] = mapped_column(String(30), default='PENDING', index=True)
    step: Mapped[str] = mapped_column(String(30), default='START')
    fingerprint: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSONB)
    result: Mapped[dict] = mapped_column(JSONB, default=dict)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt: Mapped[object] = mapped_column(DateTime(timezone=True), default=now, index=True)
    error: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)


    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True),default=now,onupdate=now,server_default=text('now()'))
    last_attempt_at: Mapped[object | None] = mapped_column(DateTime(timezone=True),nullable=True)
    step_history: Mapped[list] = mapped_column(JSONB,default=list,server_default=text("'[]'::jsonb"))
    __table_args__ = (Index('ix_saga_kind_state_created','kind','state','created_at'),)


class Outbox(Base):
    __tablename__ = 'outbox_events'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    state: Mapped[str] = mapped_column(String(20), default='PENDING', index=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)
