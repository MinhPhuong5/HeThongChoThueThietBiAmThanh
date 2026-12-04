import uuid
from sqlalchemy import Index, BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column
from common.runtime import Base, now


def uid():
    return str(uuid.uuid4())


class EquipmentCategory(Base):
    __tablename__ = 'equipment_categories'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text, default='', server_default='')
    status: Mapped[str] = mapped_column(String(20), default='ACTIVE', server_default='ACTIVE')
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now, server_default=text('now()'))
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now, onupdate=now, server_default=text('now()'))
    __table_args__ = (CheckConstraint("status IN ('ACTIVE','INACTIVE')", name='category_status_valid'),)


class EquipmentType(Base):
    __tablename__ = 'equipment_types'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    description: Mapped[str] = mapped_column(Text, default='')
    category_id: Mapped[str] = mapped_column(ForeignKey('equipment_categories.id', ondelete='RESTRICT'), index=True)
    brand: Mapped[str] = mapped_column(String(150), default='', server_default='')
    specifications: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    image_url: Mapped[str] = mapped_column(Text, default='')
    daily_rate: Mapped[int] = mapped_column(BigInteger)
    damaged_rate: Mapped[int] = mapped_column(BigInteger)
    lost_rate: Mapped[int] = mapped_column(BigInteger)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (CheckConstraint('daily_rate > 0 AND damaged_rate >= 0 AND lost_rate >= 0'),Index('ix_types_active_name_id','active','name','id'))


class Unit(Base):
    __tablename__ = 'equipment_units'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    type_id: Mapped[str] = mapped_column(ForeignKey('equipment_types.id'), index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    condition: Mapped[str] = mapped_column(String(20), default='NORMAL')
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    custody_order: Mapped[str | None] = mapped_column(String(36), nullable=True)
    __table_args__ = (CheckConstraint("condition IN ('NORMAL','DAMAGED','LOST','MAINTENANCE')"),Index('ix_units_type_condition_code','type_id','condition','code'))


class Group(Base):
    __tablename__ = 'allocation_groups'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(20), default='CONFIRMED')
    expires_at: Mapped[object | None] = mapped_column(DateTime(timezone=True),nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSONB)


class Reservation(Base):
    __tablename__ = 'reservations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    group_id: Mapped[str] = mapped_column(ForeignKey('allocation_groups.id'), index=True)
    unit_id: Mapped[str] = mapped_column(ForeignKey('equipment_units.id'), index=True)
    start_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (
        Index('ix_reservations_active_start_id','active','start_at','id'),
        CheckConstraint('end_at > start_at'),
        ExcludeConstraint(('unit_id', '='), (text("tstzrange(start_at, end_at, '[)')"), '&&'),
                          where=text('active'), using='gist', name='no_unit_overlap'),
    )


class History(Base):
    __tablename__ = 'equipment_condition_history'
    __table_args__=(Index('ix_history_unit_created_id','unit_id','created_at','id'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    unit_id: Mapped[str] = mapped_column(ForeignKey('equipment_units.id'), index=True)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(40))
    detail: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)


class Operation(Base):
    __tablename__ = 'equipment_operations'
    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)


class ProductImage(Base):
    __tablename__ = 'product_images'
    __table_args__ = (UniqueConstraint('type_id','content_hash',name='uq_product_image_content'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    type_id: Mapped[str] = mapped_column(ForeignKey('equipment_types.id'), index=True)
    operation_id: Mapped[str] = mapped_column(String(100), unique=True)
    image_url: Mapped[str] = mapped_column(Text, unique=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=now)
