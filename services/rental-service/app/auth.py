from datetime import timedelta
from pathlib import Path
import jwt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from common.runtime import db, identity, now, settings
from app.models import User

router = APIRouter(prefix='/auth', tags=['Authentication'])
hasher = PasswordHash.recommended()
dummy_hash = hasher.hash('constant-time-no-user-found')


class Login(BaseModel):
    model_config = ConfigDict(extra='forbid')
    email: str = Field(min_length=5, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str = Field(min_length=10, max_length=128)


class Register(Login):
    name: str = Field(min_length=2, max_length=150)


def view(user):
    return dict(id=user.id, email=user.email, name=user.name, role=user.role)


@router.post('/register', status_code=201)
def register(data: Register, session=Depends(db)):
    user = User(email=data.email.strip().lower(), name=data.name.strip(), password_hash=hasher.hash(data.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, 'Email đã được sử dụng')
    return view(user)


@router.post('/login')
def login(data: Login, session=Depends(db)):
    user = session.scalar(select(User).where(User.email == data.email.strip().lower()))
    valid = hasher.verify(data.password, user.password_hash if user else dummy_hash)
    if not valid or not user:
        raise HTTPException(401, 'Email hoặc mật khẩu không đúng')
    token = jwt.encode(dict(sub=user.id, role=user.role, iat=now(), exp=now() + timedelta(hours=2),
                            iss=settings.jwt_issuer, aud=settings.jwt_audience),
                       Path(settings.jwt_private_key_path).read_text(), algorithm='RS256')
    return dict(access_token=token, token_type='bearer', user=view(user))


@router.get('/me')
def me(user=Depends(identity), session=Depends(db)):
    account = session.get(User, user['sub'])
    if not account:
        raise HTTPException(401, 'Tài khoản không tồn tại')
    return view(account)
