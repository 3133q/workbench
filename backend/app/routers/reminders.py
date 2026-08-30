from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Reminder, User

router = APIRouter(prefix="/api/reminders", tags=["reminders"])

TYPES = ["缴费", "材料", "体检", "其他"]


def _require_class(user: User, db: Session) -> int:
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    return user.head_class_id


class ReminderIn(BaseModel):
    title: str
    rtype: str = "其他"
    due_date: str = ""
    note: str = ""


@router.get("")
def list_reminders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    rows = db.query(Reminder).filter(Reminder.class_id == class_id).order_by(
        Reminder.done, Reminder.due_date, Reminder.id.desc()).all()
    return [{
        "id": r.id, "title": r.title, "rtype": r.rtype, "due_date": r.due_date,
        "note": r.note, "done": r.done,
    } for r in rows]


@router.get("/upcoming")
def upcoming_reminders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """首页用：未完成事务（含已过期与即将到期）"""
    class_id = _require_class(user, db)
    rows = db.query(Reminder).filter(Reminder.class_id == class_id,
                                     Reminder.done == False).order_by(
        Reminder.due_date, Reminder.id).all()
    return [{
        "id": r.id, "title": r.title, "rtype": r.rtype, "due_date": r.due_date,
        "note": r.note, "done": r.done,
    } for r in rows]


@router.post("")
def add_reminder(body: ReminderIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    title = body.title.strip()
    if not title:
        raise HTTPException(400, "事项标题不能为空")
    rtype = body.rtype if body.rtype in TYPES else "其他"
    r = Reminder(class_id=class_id, title=title, rtype=rtype,
                 due_date=body.due_date.strip(), note=body.note.strip(),
                 created_by=user.id)
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"id": r.id}


class ReminderUpdateIn(BaseModel):
    done: bool | None = None
    title: str | None = None
    rtype: str | None = None
    due_date: str | None = None
    note: str | None = None


@router.put("/{rid}")
def update_reminder(rid: int, body: ReminderUpdateIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    r = db.get(Reminder, rid)
    if not r or r.class_id != class_id:
        raise HTTPException(404, "事务不存在")
    if body.done is not None:
        r.done = body.done
    if body.title is not None:
        r.title = body.title.strip()
    if body.rtype is not None:
        r.rtype = body.rtype if body.rtype in TYPES else r.rtype
    if body.due_date is not None:
        r.due_date = body.due_date.strip()
    if body.note is not None:
        r.note = body.note.strip()
    db.commit()
    return {"ok": True}


@router.delete("/{rid}")
def delete_reminder(rid: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    r = db.get(Reminder, rid)
    if not r or r.class_id != class_id:
        raise HTTPException(404, "事务不存在")
    db.delete(r)
    db.commit()
    return {"ok": True}
