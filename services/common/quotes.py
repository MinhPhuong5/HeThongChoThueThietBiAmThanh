"""Signed, short-lived cart terms shared by Rental and Equipment, never client authority."""
import base64
import hashlib
import hmac
import json
from datetime import timezone


def instant(value):
    return value.astimezone(timezone.utc).isoformat()


def cart_terms(start, end, items):
    return dict(start_at=instant(start), end_at=instant(end),
                items=sorted([dict(type_id=i['type_id'], quantity=i['quantity']) for i in items], key=lambda i: i['type_id']))


def sign_quote(payload, secret):
    body = base64.urlsafe_b64encode(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).rstrip(b'=')
    signature = hmac.new(secret.encode(), b'cart-quote-v1:' + body, hashlib.sha256).hexdigest()
    return body.decode() + '.' + signature


def read_quote(token, secret):
    if not token or len(token) > 100000:
        raise ValueError('Cần làm mới báo giá giỏ thuê.')
    try:
        body, signature = token.rsplit('.', 1)
        expected = hmac.new(secret.encode(), b'cart-quote-v1:' + body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError()
        payload = json.loads(base64.urlsafe_b64decode(body + '=' * (-len(body) % 4)))
        if not isinstance(payload, dict):
            raise ValueError()
        return payload
    except Exception:
        raise ValueError('Báo giá không hợp lệ. Vui lòng làm mới giỏ thuê.') from None
