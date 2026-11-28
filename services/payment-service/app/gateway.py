"""VNPAY 2.1.0 canonicalization. All money is integral VND, multiplied by 100 at boundary."""
import hashlib
import hmac
import uuid
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
import httpx
from common.runtime import now, settings

VN = ZoneInfo('Asia/Ho_Chi_Minh')


def digest(value):
    return hmac.new(settings.vnpay_hash_secret.encode(), value.encode(), hashlib.sha512).hexdigest()


def canonical(params):
    return urlencode(sorted((k, str(v)) for k, v in params.items() if k.startswith('vnp_') and k not in ('vnp_SecureHash', 'vnp_SecureHashType') and v != ''))


def sign(params):
    return digest(canonical(params))


def verify(params):
    return bool(settings.vnpay_hash_secret) and hmac.compare_digest(sign(params), params.get('vnp_SecureHash', '').lower())


def payment_url(payment_id, amount, expires_at):
    if not settings.vnpay_tmn_code or not settings.vnpay_hash_secret:
        raise ValueError('VNPAY credentials chưa được cấu hình')
    params = dict(vnp_Version='2.1.0', vnp_Command='pay', vnp_TmnCode=settings.vnpay_tmn_code,
                  vnp_Amount=str(amount * 100), vnp_CurrCode='VND', vnp_TxnRef=payment_id,
                  vnp_OrderInfo=f'Thanh toan {payment_id}', vnp_OrderType='other', vnp_Locale='vn',
                  vnp_ReturnUrl=settings.vnpay_return_url, vnp_IpAddr='127.0.0.1',
                  vnp_CreateDate=now().astimezone(VN).strftime('%Y%m%d%H%M%S'),
                  vnp_ExpireDate=expires_at.astimezone(VN).strftime('%Y%m%d%H%M%S'))
    return settings.vnpay_url + '?' + canonical(params) + '&vnp_SecureHash=' + sign(params)


RESPONSE_FIELDS = 'ResponseId Command ResponseCode Message TmnCode TxnRef Amount BankCode PayDate TransactionNo TransactionType TransactionStatus OrderInfo'.split()


def gateway_api(payment, transaction=None, refund=None):
    timestamp = now().astimezone(VN).strftime('%Y%m%d%H%M%S')
    params = dict(vnp_RequestId=refund.gateway_request_id if refund else uuid.uuid4().hex,
                  vnp_Version='2.1.0', vnp_Command='refund' if refund else 'querydr',
                  vnp_TmnCode=settings.vnpay_tmn_code, vnp_TxnRef=payment.id,
                  vnp_TransactionDate=payment.created_at.astimezone(VN).strftime('%Y%m%d%H%M%S'),
                  vnp_CreateDate=timestamp, vnp_IpAddr='127.0.0.1',
                  vnp_OrderInfo=f'Refund {refund.id}' if refund else f'Query {payment.id}')
    fields = 'RequestId Version Command TmnCode TxnRef TransactionDate CreateDate IpAddr OrderInfo'.split()
    if refund:
        params.update(vnp_TransactionType='02' if refund.amount == payment.amount else '03',
                      vnp_Amount=str(refund.amount * 100), vnp_TransactionNo=transaction.id, vnp_CreateBy='rental-system')
        fields = 'RequestId Version Command TmnCode TransactionType TxnRef Amount TransactionNo TransactionDate CreateBy CreateDate IpAddr OrderInfo'.split()
    params['vnp_SecureHash'] = digest('|'.join(params.get('vnp_' + f, '') for f in fields))
    with httpx.Client(timeout=10) as client:
        response = client.post(settings.vnpay_api_url, json=params)
        response.raise_for_status()
        data = response.json()
    fields = RESPONSE_FIELDS + ([] if refund else ['PromotionCode', 'PromotionAmount'])
    expected = digest('|'.join(str(data.get('vnp_' + f, '')) for f in fields))
    if not hmac.compare_digest(expected, data.get('vnp_SecureHash', '').lower()):
        raise ValueError('Invalid gateway response signature')
    if data.get('vnp_TmnCode') != settings.vnpay_tmn_code or data.get('vnp_TxnRef') != payment.id or data.get('vnp_Amount') != str((refund.amount if refund else payment.amount) * 100):
        raise ValueError('Gateway response reference/amount mismatch')
    return data
