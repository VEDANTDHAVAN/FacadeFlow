from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import create_access_token, verify_password
from app.models.platform import User
from app.schemas.auth import LoginRequest, Token, UserOut

router = APIRouter(prefix='/auth', tags=['auth'])


@router.post('/login', response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username, User.is_deleted == False))  # noqa: E712
    if not user or not verify_password(form.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=401, detail='Incorrect email or password')
    token = create_access_token(user.email, [r.code for r in user.roles])
    return Token(access_token=token)


@router.post('/login-json', response_model=Token)
def login_json(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email, User.is_deleted == False))  # noqa: E712
    if not user or not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=401, detail='Incorrect email or password')
    token = create_access_token(user.email, [r.code for r in user.roles])
    return Token(access_token=token)


@router.get('/me', response_model=UserOut)
def me(current=Depends(__import__('app.core.deps', fromlist=['get_current_user']).get_current_user)):
    return UserOut(user_id=str(current.user_id), email=current.email, name=current.name,
                   roles=[r.code for r in current.roles], is_active=current.is_active)
