from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, func, exists, or_
from common.runtime import db, now, settings
from common.policy import validate_booking, days, SHIPPING_FEE
from common.quotes import cart_terms, sign_quote
from app.models import EquipmentType, EquipmentCategory, Unit, Reservation, Group

router = APIRouter(tags=['Cart quotes'])


class QuoteItem(BaseModel):
    type_id: str = Field(min_length=1, max_length=36)
    quantity: int = Field(gt=0, le=100)


class QuoteInput(BaseModel):
    start_at: datetime | None = None
    end_at: datetime | None = None
    items: list[QuoteItem] = Field(min_length=1, max_length=30)

    @model_validator(mode='after')
    def valid(self):
        if (self.start_at is None)!=(self.end_at is None) or (self.start_at is not None and (not self.start_at.tzinfo or not self.end_at.tzinfo or self.end_at <= self.start_at)):
            raise ValueError('Chọn lịch nhận và trả hợp lệ.')
        if len({i.type_id for i in self.items}) != len(self.items):
            raise ValueError('Sản phẩm bị lặp.')
        return self


@router.post('/cart/quote')
def quote(data: QuoteInput, session=Depends(db)):
    server_time = now()
    schedule_issue = None
    has_schedule = data.start_at is not None and data.end_at is not None
    if has_schedule:
        try:
            validate_booking(data.start_at, data.end_at, server_time)
        except ValueError as error:
            schedule_issue = str(error)
    ids = [i.type_id for i in data.items]
    products = {t.id: (t, c) for t, c in session.execute(select(EquipmentType, EquipmentCategory).join(EquipmentCategory).where(EquipmentType.id.in_(ids)))}
    stock = dict(session.execute(select(Unit.type_id, func.count()).where(Unit.type_id.in_(ids), Unit.active,
        Unit.condition == 'NORMAL', Unit.custody_order.is_(None)).group_by(Unit.type_id)).all())
    counts = {}
    if has_schedule and not schedule_issue:
        overlap = exists(select(Reservation.id).join(Group).where(Reservation.unit_id == Unit.id, Reservation.active,
            Reservation.start_at < data.end_at, Reservation.end_at > data.start_at,
            Reservation.active))
        counts = dict(session.execute(select(Unit.type_id, func.count()).where(Unit.type_id.in_(ids), Unit.active, Unit.condition == 'NORMAL', Unit.custody_order.is_(None), ~overlap).group_by(Unit.type_id)).all())
    rows, rates = [], {}
    for item in data.items:
        pair = products.get(item.type_id)
        if not pair:
            rows.append(dict(type_id=item.type_id, quantity=item.quantity, rentable=False, issue='Sản phẩm không còn tồn tại.'))
            continue
        t, category = pair
        maximum = min(stock.get(t.id,0), counts.get(t.id,0)) if has_schedule and not schedule_issue else stock.get(t.id,0)
        issue = 'Sản phẩm đã ngừng hoạt động.' if not t.active else 'Danh mục đã ngừng hoạt động.' if category.status != 'ACTIVE' else f'Chỉ còn {maximum} sản phẩm có thể thuê. Vui lòng giảm số lượng.' if maximum < item.quantity else None
        rows.append(dict(type_id=t.id, name=t.name, image_url=t.image_url, category_id=t.category_id, category_status=category.status,
                         active=t.active, daily_rate=t.daily_rate, stock_count=stock.get(t.id,0), max_quantity=maximum, quantity=item.quantity, rentable=issue is None, issue=issue))
        rates[t.id] = t.daily_rate
    valid = has_schedule and not schedule_issue and all(row['rentable'] for row in rows)
    rental_days = days(data.start_at, data.end_at) if has_schedule else 1
    daily_total = sum(row.get('daily_rate', 0) * row['quantity'] for row in rows)
    expires = server_time + timedelta(minutes=2)
    payload = {**cart_terms(data.start_at, data.end_at, [i.model_dump() for i in data.items]), 'rates': rates, 'shipping_fee': SHIPPING_FEE, 'expires_at': expires.timestamp()} if valid else None
    return dict(items=rows, valid=valid, rental_days=rental_days, daily_total=daily_total, rental_total=daily_total*rental_days, shipping_fee=SHIPPING_FEE, total=daily_total*rental_days+SHIPPING_FEE,
                server_time=server_time, expires_at=expires, schedule_issue=schedule_issue, availability_checked=has_schedule and not schedule_issue, quote_token=sign_quote(payload, settings.internal_token) if valid else None)
