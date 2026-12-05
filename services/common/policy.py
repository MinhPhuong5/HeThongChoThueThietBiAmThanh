from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from zoneinfo import ZoneInfo

VN = ZoneInfo('Asia/Ho_Chi_Minh')


def validate_slot(value: datetime):
    if value.tzinfo is None:
        raise ValueError('Thời gian phải có múi giờ')
    local = value.astimezone(VN)
    if local.second or local.microsecond or local.minute not in (0, 30):
        raise ValueError('Vui lòng chọn giờ nhận và trả có phút là 00 hoặc 30 (ví dụ: 09:00 hoặc 09:30).')
    if not (8 <= local.hour <= 21):
        raise ValueError('Giờ nhận/trả từ 08:00 đến 21:30')


def validate_booking(start, end, current):
    validate_slot(start)
    validate_slot(end)
    if start < current + timedelta(minutes=60):
        raise ValueError('Cần đặt trước tối thiểu 60 phút')
    if end <= start:
        raise ValueError('Hạn trả phải sau giờ nhận')
    if end < start + timedelta(days=1):
        raise ValueError('Thời gian thuê tối thiểu là 24 giờ kể từ giờ nhận thiết bị')


def days(start, end):
    seconds = duration_seconds(end - start)
    if seconds <= 0:
        raise ValueError('Khoảng thuê phải lớn hơn 0')
    return int((seconds / Decimal(86400)).to_integral_value(rounding=ROUND_CEILING))


def late_fee(daily_rate, due, returned):
    seconds = max(Decimal(0), duration_seconds(returned - due) - Decimal(7200))
    hours = (seconds / Decimal(3600)).to_integral_value(rounding=ROUND_CEILING)
    return int((Decimal(daily_rate) / Decimal(24) * hours).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def duration_seconds(delta):
    return Decimal(delta.days * 86400 + delta.seconds) + Decimal(delta.microseconds) / Decimal(1_000_000)

# One delivery charge per new order, independent of days, quantity or address.
SHIPPING_FEE = 30_000
