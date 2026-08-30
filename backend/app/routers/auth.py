import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import TOKEN_EXPIRE_DAYS
from ..database import get_db
from ..deps import get_current_user, profile_of
from ..models import Session as Sess
from ..models import User
from ..schemas import LoginIn, RegisterIn
from ..security import hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def make_session(db: Session, user: User) -> str:
    token = secrets.token_hex(32)
    db.add(Sess(user_id=user.id, token=token,
                expires_at=datetime.now() + timedelta(days=TOKEN_EXPIRE_DAYS)))
    db.commit()
    return token


@router.post("/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    username = body.username.strip()
    if len(username) < 2 or len(body.password) < 6:
        raise HTTPException(400, "用户名至少2位，密码至少6位")
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(400, "用户名已被注册")
    u = User(username=username,
             password_hash=hash_password(body.password),
             display_name=body.display_name.strip() or username,
             role="teacher")
    db.add(u)
    db.commit()
    db.refresh(u)
    return {"token": make_session(db, u), "user": profile_of(u, db)}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.username == body.username.strip()).first()
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(400, "用户名或密码错误")
    if not u.is_active:
        raise HTTPException(403, "账号已被停用，请联系管理员")
    return {"token": make_session(db, u), "user": profile_of(u, db)}


@router.post("/logout")
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Sess).filter(Sess.user_id == user.id).delete()
    db.commit()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return profile_of(user, db)
