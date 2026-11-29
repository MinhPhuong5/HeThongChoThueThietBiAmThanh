import hashlib
import hmac
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    database_url: str = Field(repr=False)
    service_name: str
    internal_token: str = Field(repr=False)
    jwt_public_key_path: str = '/keys/public.pem'
    jwt_private_key_path: str = '/keys/private.pem'
    jwt_issuer: str = 'audio-rental'
    jwt_audience: str = 'audio-rental-api'
    equipment_url: str = 'http://equipment:8002'
    payment_url: str = 'http://payment:8003'
    rental_url: str = 'http://rental:8001'
    vnpay_tmn_code: str = ''
    vnpay_hash_secret: str = Field(default='', repr=False)
    vnpay_url: str = 'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html'
    vnpay_return_url: str = 'http://localhost/payment-return'
    vnpay_api_url: str = 'https://sandbox.vnpayment.vn/merchant_webapi/api/transaction'
    gateway_network_enabled: bool = True
    evidence_path: str = '/data/evidence'
    auth_max_hash_jobs: int = Field(default=4,ge=1,le=16)


settings = Settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def now():
    return datetime.now(timezone.utc)


def db():
    with Session() as session:
        yield session


def internal(x_service_token: Annotated[str | None, Header()] = None):
    if not x_service_token or not hmac.compare_digest(x_service_token, settings.internal_token):
        raise HTTPException(401, 'Service authentication required')


bearer = HTTPBearer(auto_error=False)


def identity(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None:
        raise HTTPException(401, 'Vui lòng đăng nhập')
    try:
        return jwt.decode(credentials.credentials, Path(settings.jwt_public_key_path).read_text(),
                          algorithms=['RS256'], audience=settings.jwt_audience,
                          issuer=settings.jwt_issuer, options={'require': ['sub', 'exp', 'iat', 'role']})
    except (jwt.PyJWTError, OSError):
        raise HTTPException(401, 'Phiên đăng nhập không hợp lệ')


def admin(user=Depends(identity)):
    if user['role'] != 'ADMIN':
        raise HTTPException(403, 'Chỉ quản trị viên được thực hiện')
    return user


def fingerprint(data: dict) -> str:
    import json
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
