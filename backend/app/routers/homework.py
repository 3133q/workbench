import json
import os
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import DATA_DIR
from ..database import get_db
from ..deps import get_current_user
from ..models import Class, Homework, User

router = APIRouter(prefix="/api/homework", tags=["homework"])

HW_DIR = os.path.join(DATA_DIR, "homework")
IMG_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}


def _require_class(user: User, db: Session):
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    return user.head_class_id


def _hw_dict(h: Homework) -> dict:
    try:
        files = json.loads(h.files)
    except Exception:
        files = []
    return {
        "id": h.id, "title": h.title, "content": h.content, "subject": h.subject,
        "assign_date": h.assign_date, "due_date": h.due_date,
        "files": files, "created_at": h.created_at.strftime("%Y-%m-%d %H:%M"),
    }


def _save_files(files: list[UploadFile]) -> list[dict]:
    os.makedirs(HW_DIR, exist_ok=True)
    saved = []
    for f in files or []:
        if not f or not f.filename:
            continue
        ext = os.path.splitext(f.filename)[1].lower()
        fname = f"{uuid.uuid4().hex}{ext}"
        path = os.path.join(HW_DIR, fname)
        with open(path, "wb") as w:
            w.write(f.file.read())
        saved.append({
            "name": os.path.basename(f.filename), "path": fname,
            "size": os.path.getsize(path), "is_img": ext in IMG_EXT,
        })
    return saved


@router.get("")
def list_homework(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls_id = _require_class(user, db)
    rows = db.query(Homework).filter(Homework.class_id == cls_id,
                                     Homework.deleted == False).order_by(
        Homework.assign_date.desc(), Homework.id.desc()).all()
    return [_hw_dict(h) for h in rows]


@router.post("")
def create_homework(title: str = Form(...), content: str = Form(""), subject: str = Form(""),
                    assign_date: str = Form(""), due_date: str = Form(""),
                    files: list[UploadFile] = File(default=[]),
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls_id = _require_class(user, db)
    if not title.strip():
        raise HTTPException(400, "请填写作业标题")
    saved = _save_files(files)
    h = Homework(class_id=cls_id, title=title.strip(), content=content.strip(),
                 subject=subject.strip(), assign_date=assign_date or datetime.now().strftime("%Y-%m-%d"),
                 due_date=due_date or "", files=json.dumps(saved), created_by=user.id)
    db.add(h)
    db.commit()
    db.refresh(h)
    return _hw_dict(h)


@router.delete("/{hid}")
def delete_homework(hid: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    cls_id = _require_class(user, db)
    h = db.get(Homework, hid)
    if not h or h.class_id != cls_id:
        raise HTTPException(404, "作业不存在")
    h.deleted = True
    db.commit()
    return {"ok": True}


@router.get("/file/{fname}")
def file_access(fname: str, token: str = "",
                authorization: str = Header(default=""),
                db: Session = Depends(get_db)):
    """作业附件。图片用 <img> 直接加载时浏览器不会带 Authorization 头，
    因此额外支持 ?token= 查询参数鉴权。"""
    if not (authorization or token):
        raise HTTPException(401, "未登录")
    user = get_current_user(authorization=authorization or f"Bearer {token}", db=db)
    if "/" in fname or "\\" in fname or ".." in fname:
        raise HTTPException(400, "非法路径")
    path = os.path.join(HW_DIR, fname)
    if not os.path.exists(path):
        raise HTTPException(404, "文件不存在")
    return FileResponse(path)


class StudentLookup(BaseModel):
    token: str = ""
    class_id: int = 0


@router.get("/student/view")
def student_view(class_id: int = 0, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """供学生/共享账号查看某班全部未删除作业。教师登录后也能查看本班。"""
    if class_id == 0 and user:
        cls_id = user.head_class_id
    else:
        cls_id = class_id
    if not cls_id:
        raise HTTPException(400, "缺少班级")
    cls = db.get(Class, cls_id)
    if not cls:
        raise HTTPException(404, "班级不存在")
    rows = db.query(Homework).filter(Homework.class_id == cls_id,
                                     Homework.deleted == False).order_by(
        Homework.assign_date.desc(), Homework.id.desc()).all()
    return {"class": {"id": cls.id, "name": cls.name},
            "items": [_hw_dict(h) for h in rows]}