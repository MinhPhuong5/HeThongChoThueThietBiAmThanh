import uuid
from sqlalchemy import String, BigInteger, Integer, DateTime, ForeignKey, UniqueConstraint, CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from common.runtime import Base, now

class SourceEvent(Base):
    __tablename__='revenue_events'
    id: Mapped[str]=mapped_column(String(100),primary_key=True)
    order_id: Mapped[str]=mapped_column(String(36))
    stage: Mapped[str]=mapped_column(String(16))
    delivery_address: Mapped[str | None]=mapped_column(String(500),nullable=True)
    shipping_fee: Mapped[int]=mapped_column(BigInteger,default=0,server_default='0')
    fingerprint: Mapped[str]=mapped_column(String(64))
    recorded_at: Mapped[object]=mapped_column(DateTime(timezone=True),default=now)
    __table_args__=(UniqueConstraint('order_id','stage'),CheckConstraint("stage IN ('HANDOVER','RETURN')"),CheckConstraint('shipping_fee >= 0',name='revenue_shipping_nonnegative'))

class Entry(Base):
    __tablename__='revenue_entries'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    source_id: Mapped[str]=mapped_column(ForeignKey('revenue_events.id'),index=True)
    order_id: Mapped[str]=mapped_column(String(36),index=True)
    customer_id: Mapped[str]=mapped_column(String(36))
    kind: Mapped[str]=mapped_column(String(20))
    amount: Mapped[int]=mapped_column(BigInteger)
    occurred_at: Mapped[object]=mapped_column(DateTime(timezone=True),index=True)
    recorded_at: Mapped[object]=mapped_column(DateTime(timezone=True),default=now)
    delivery_address: Mapped[str | None]=mapped_column(String(500),nullable=True)
    product_id: Mapped[str]=mapped_column(String(36))
    product_name: Mapped[str]=mapped_column(String(150))
    category_id: Mapped[str]=mapped_column(String(36))
    category_name: Mapped[str]=mapped_column(String(150))
    daily_rate: Mapped[int]=mapped_column(BigInteger)
    quantity: Mapped[int]=mapped_column(Integer)
    __table_args__=(UniqueConstraint('source_id','kind','product_id'),CheckConstraint('amount > 0 AND daily_rate > 0 AND quantity >= 0'),CheckConstraint("kind IN ('RENTAL','OVERDUE','COMPENSATION','SHIPPING')"),Index('ix_revenue_product_date','product_id','occurred_at'),Index('ix_revenue_category_date','category_id','occurred_at'))
