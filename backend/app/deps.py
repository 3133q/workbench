from datetime import datetime

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import Class, Session as Sess, User, teacher_classes


def get_current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="未登录")
    s = db.query(Sess).filter(Sess.token == token).first()
    if not s or s.expires_at < datetime.now():
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    u = db.get(User, s.user_id)
    if not u or not u.is_active:
        raise HTTPException(status_code=401, detail="账号不可用")
    return u


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user


def profile_of(user: User, db: Session) -> dict:
    head = db.get(Class, user.head_class_id) if user.head_class_id else None
    rows = db.execute(teacher_classes.select().where(teacher_classes.c.user_id == user.id)).all()
    teach = []
    if rows:
        cls_map = {c.id: c for c in
                   db.query(Class).filter(Class.id.in_([r.class_id for r in rows])).all()}
        for r in rows:
            c = cls_map.get(r.class_id)
            if c:
                teach.append({"id": c.id, "name": c.name, "subject": getattr(r, "subject", "") or ""})
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "is_active": user.is_active,
        "head_class": {"id": head.id, "name": head.name} if head else None,
        "teach_classes": teach,
    }
