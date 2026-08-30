import json
import os
import uuid

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import DATA_DIR
from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import Announcement, AnnouncementRead, User

router = APIRouter(prefix="/api/announcements", tags=["announcements"])

ANN_DIR = os.path.join(DATA_DIR, "announcements")


class MarkReadIn(BaseModel):
    ids: list[int] = []


def _save_files(files) -> list:
    if not files:
        return []
    os.makedirs(ANN_DIR, exist_ok=True)
    saved = []
    for f in files:
        if not f or not f.filename:
            continue
        ext = os.path.splitext(f.filename)[1].lower()
        fname = f"{uuid.uuid4().hex}{ext}"
        path = os.path.join(ANN_DIR, fname)
        with open(path, "wb") as w:
            w.write(f.file.read())
        saved.append({"name": os.path.basename(f.filename), "path": fname,
                      "size": os.path.getsize(path)})
    return saved


def _item(a: Announcement, read: bool) -> dict:
    try:
        files = json.loads(a.files)
    except Exception:
        files = []
    return {"id": a.id, "title": a.title, "content": a.content, "files": files,
            "created_at": a.created_at.strftime("%Y-%m-%d %H:%M") if a.created_at else "",
            "is_read": read}


def _read_ids(db: Session, user: User) -> set:
    rows = db.query(AnnouncementRead.announcement_id).filter(
        AnnouncementRead.user_id == user.id).all()
    return {r[0] for r in rows}


@router.get("")
def list_announcements(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    anns = db.query(Announcement).order_by(Announcement.created_at.desc(),
                                           Announcement.id.desc()).all()
    read = _read_ids(db, user)
    items = [_item(a, a.id in read) for a in anns]
    return {"items": items, "unread_count": sum(1 for i in items if not i["is_read"])}


@router.get("/unread")
def unread_announcements(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """未读公告（供侧边栏红点 + 打开平台时弹窗）"""
    anns = db.query(Announcement).order_by(Announcement.created_at.desc(),
                                           Announcement.id.desc()).all()
    read = _read_ids(db, user)
    items = [_item(a, False) for a in anns if a.id not in read]
    return {"count": len(items), "items": items}


@router.get("/file/{fname}")
def download_file(fname: str, authorization: str = Header(default=""),
                  token: str = "", db: Session = Depends(get_db)):
    if not (authorization or token):
        raise HTTPException(401, "未登录")
    get_current_user(authorization=authorization or f"Bearer {token}", db=db)
    if "/" in fname or "\\" in fname or ".." in fname:
        raise HTTPException(400, "非法路径")
    path = os.path.join(ANN_DIR, fname)
    if not os.path.exists(path):
        raise HTTPException(404, "文件不存在")
    return FileResponse(path, filename=fname)


@router.post("/mark-read")
def mark_read(body: MarkReadIn, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    if not body.ids:
        return {"ok": True}
    existing = db.query(AnnouncementRead.announcement_id).filter(
        AnnouncementRead.user_id == user.id,
        AnnouncementRead.announcement_id.in_(body.ids)).all()
    existing = {r[0] for r in existing}
    for aid in body.ids:
        if aid not in existing and db.get(Announcement, aid):
            db.add(AnnouncementRead(announcement_id=aid, user_id=user.id))
    db.commit()
    return {"ok": True}


@router.post("")
def create_announcement(title: str = Form(...), content: str = Form(""),
                        files: list[UploadFile] = File(default=[]),
                        user: User = Depends(require_admin), db: Session = Depends(get_db)):
    if not title.strip():
        raise HTTPException(400, "请填写公告标题")
    saved = _save_files(files)
    a = Announcement(title=title.strip(), content=content.strip(),
                     files=json.dumps(saved), created_by=user.id)
    db.add(a)
    db.commit()
    db.refresh(a)
    return {"id": a.id}


@router.put("/{aid}")
def update_announcement(aid: int, title: str = Form(...), content: str = Form(""),
                        files: list[UploadFile] = File(default=[]),
                        user: User = Depends(require_admin), db: Session = Depends(get_db)):
    a = db.get(Announcement, aid)
    if not a:
        raise HTTPException(404, "公告不存在")
    if not title.strip():
        raise HTTPException(400, "请填写公告标题")
    a.title = title.strip()
    a.content = content.strip()
    saved = _save_files(files)
    if saved:  # 编辑时上传的新附件追加到已有附件后
        try:
            old = json.loads(a.files)
        except Exception:
            old = []
        a.files = json.dumps(old + saved)
    db.commit()
    return {"ok": True}


@router.delete("/{aid}")
def delete_announcement(aid: int, user: User = Depends(require_admin),
                        db: Session = Depends(get_db)):
    a = db.get(Announcement, aid)
    if not a:
        raise HTTPException(404, "公告不存在")
    try:
        for f in json.loads(a.files):
            p = os.path.join(ANN_DIR, f.get("path", ""))
            if f.get("path") and os.path.isfile(p):
                os.remove(p)
    except Exception:
        pass
    db.query(AnnouncementRead).filter(AnnouncementRead.announcement_id == aid).delete()
    db.delete(a)
    db.commit()
    return {"ok": True}
