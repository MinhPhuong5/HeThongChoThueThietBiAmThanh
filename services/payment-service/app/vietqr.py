"""Local NAPAS account-transfer TLV/CRC generation. No bank or QR API calls.

Bank metadata: app/data/banks.json (VietQR public bank catalogue).
Structure reference: https://github.com/subiz/vietqr/blob/master/vietqr.go
No account-holder verification is performed by this module.
"""
import binascii
import io
import json
from pathlib import Path
from PIL import Image
from reportlab.graphics.barcode import qrencoder as qrencode

BANK_SOURCE=json.loads((Path(__file__).parent/'data/banks.json').read_text(encoding='utf-8'))
BANKS={row['bin']:row for row in BANK_SOURCE['banks']}


def field(tag,value):
    raw=str(value).encode('ascii')
    if len(raw)>99:raise ValueError('QR field exceeds permitted length')
    return tag+f'{len(raw):02d}'+str(value)


def payload(snapshot,amount,code):
    bank=snapshot.get('bank_bin');account=snapshot.get('account_number','')
    if bank not in BANKS or not BANKS[bank]['transfer_supported']:raise ValueError('Ngân hàng chưa hỗ trợ QR trong danh sách hiện tại.')
    if not account.isascii() or not account.isalnum() or not 3<=len(account)<=19:raise ValueError('Định dạng tài khoản này cần chuyển khoản bằng thông tin hiển thị, chưa tạo QR.')
    if not isinstance(amount,int) or amount<=0 or len(str(amount))>13:raise ValueError('Số tiền không thể mã hóa theo cấu trúc QR này.')
    note='ECHORENT '+code
    if not note.isascii() or len(note)>25:raise ValueError('Mã yêu cầu không phù hợp với nội dung QR.')
    beneficiary=field('00',bank)+field('01',account)
    merchant=field('00','A000000727')+field('01',beneficiary)+field('02','QRIBFTTA')
    text=field('00','01')+field('01','12')+field('38',merchant)+field('53','704')+field('54',amount)+field('58','VN')+field('62',field('08',note))+'6304'
    return text+f'{binascii.crc_hqx(text.encode("ascii"),0xFFFF):04X}'


def png(text):
    code=qrencode.QRCode(None,qrencode.QRErrorCorrectLevel.M)
    code.addData(text);code.make()
    size=code.getModuleCount();scale=6;border=4
    image=Image.new('RGB',((size+2*border)*scale,)*2,'white')
    for row in range(size):
        for column in range(size):
            if code.isDark(row,column):
                image.paste('black',((column+border)*scale,(row+border)*scale,(column+border+1)*scale,(row+border+1)*scale))
    out=io.BytesIO();image.save(out,format='PNG');return out.getvalue()
