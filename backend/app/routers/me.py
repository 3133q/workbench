import secrets
import string

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..clear_service import clear_class_data
from ..database import get_db
from ..deps import get_current_user, profile_of
from ..models import Class, User, teacher_classes
from ..schemas import MeClassesIn
from ..security import hash_password

router = APIRouter(prefix="/api/me", tags=["me"])
classes_router = APIRouter(prefix="/api/classes", tags=["classes"])


def find_or_create_class(db: Session, name: str) -> Class:
    c = db.query(Class).filter(Class.name == name).first()
    if not c:
        c = Class(name=name)
        db.add(c)
        db.commit()
        db.refresh(c)
    return c


@router.get("/student-share-account")
def get_student_share_account(user: User = Depends(get_current_user),
                              db: Session = Depends(get_db)):
    """查看本班学生共享账号（学生专用：用于教室内看作业等）。
    返回 username + 密码是否已生成（密码只在重置时展示一次）。"""
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    cls = db.get(Class, user.head_class_id)
    uname = f"stu{cls.id}"
    acc = db.query(User).filter(User.username == uname).first()
    if not acc:
        return {"username": uname, "exists": False, "has_password": False}
    return {"username": uname, "exists": True, "has_password": True,
            "display_name": acc.display_name or uname}


@router.post("/student-share-account/reset")
def reset_student_share_account(user: User = Depends(get_current_user),
                                db: Session = Depends(get_db)):
    """创建/重置本班学生共享账号，返回一次性密码（展示后请妥善告知学生）。"""
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    cls = db.get(Class, user.head_class_id)
    uname = f"stu{cls.id}"
    acc = db.query(User).filter(User.username == uname).first()
    password = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(8))
    if not acc:
        acc = User(username=uname, password_hash=hash_password(password),
                   display_name=f"{cls.name}学生", role="student", head_class_id=cls.id)
        db.add(acc)
    else:
        acc.password_hash = hash_password(password)
        acc.display_name = f"{cls.name}学生"
        acc.head_class_id = cls.id
        acc.is_active = True
    db.commit()
    return {"username": uname, "password": password, "display_name": acc.display_name}


@router.post("/clear-class")
def clear_my_class(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """清空自己班主任班级的所有业务数据（名单/记录/成绩/座位/作业/班费/提醒）。
    班级记录和账号保留，以便重新导入名单。"""
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    cnt = clear_class_data(db, user.head_class_id)
    return {"ok": True, "deleted": cnt}


@router.put("/classes")
def save_classes(body: MeClassesIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    head_name = body.head_class_name.strip()
    if head_name:
        c = find_or_create_class(db, head_name)
        conflict = db.query(User).filter(User.head_class_id == c.id,
                                         User.id != user.id,
                                         User.is_active == True).first()
        if conflict:
            raise HTTPException(400, f"班级「{c.name}」已有班主任，不能重复设置")
        user.head_class_id = c.id
        if body.academic_year:
            c.academic_year = body.academic_year.strip()
        if body.term:
            c.term = body.term.strip()

    teach_entries = []
    for item in body.teach_classes:
        name = str(item.get("name", "")).strip()
        subject = str(item.get("subject", "")).strip()
        if not name:
            continue
        c = find_or_create_class(db, name)
        if c.id == user.head_class_id:
            continue
        teach_entries.append((c.id, subject))
    db.execute(teacher_classes.delete().where(teacher_classes.c.user_id == user.id))
    for cid, subject in teach_entries:
        db.execute(teacher_classes.insert().values(user_id=user.id, class_id=cid, subject=subject))
    db.commit()
    return profile_of(user, db)


@classes_router.get("")
def list_classes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name} for c in db.query(Class).order_by(Class.id).all()]
