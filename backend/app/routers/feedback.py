import logging
import smtplib
from email.header import Header
from email.mime.text import MIMEText

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import SMTP_HOST, SMTP_PASS, SMTP_PORT, SMTP_RECIPIENT, SMTP_USER
from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import Feedback, User

router = APIRouter(prefix="/api/feedback", tags=["feedback"])

log = logging.getLogger("workbench.feedback")


class FeedbackIn(BaseModel):
    ftype: str = "建议"
    content: str
    contact: str = ""


class FeedbackReplyIn(BaseModel):
    reply: str = ""
    status: str = ""  # new / handled，空=不改


def _send_feedback_email(fb: Feedback, user: User):
    """把新反馈发邮件给管理员。未配置或发送失败都不影响反馈提交。"""
    if not SMTP_HOST or not SMTP_USER or not SMTP_PASS:
        return
    body = (f"收到一条新反馈：\n\n"
            f"类型：{fb.ftype}\n"
            f"用户：{user.display_name or user.username}（{user.username}）\n"
            f"联系方式：{fb.contact or '未填写'}\n\n"
            f"内容：\n{fb.content}\n")
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = Header(f"[班主任工作台] 新反馈：{fb.ftype}", "utf-8")
    msg["From"] = SMTP_USER
    msg["To"] = SMTP_RECIPIENT
    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=10) as s:
            s.login(SMTP_USER, SMTP_PASS)
            s.send_message(msg)
    except Exception as e:  # 邮件失败绝不影响反馈提交
        log.warning("feedback email failed: %s", e)


def _item(fb: Feedback, username: str = "", display_name: str = "") -> dict:
    return {"id": fb.id, "ftype": fb.ftype, "content": fb.content,
            "contact": fb.contact, "status": fb.status, "reply": fb.reply,
            "username": username, "display_name": display_name,
            "created_at": fb.created_at.strftime("%Y-%m-%d %H:%M") if fb.created_at else ""}


@router.post("")
def submit_feedback(body: FeedbackIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    content = body.content.strip()
    if not content:
        raise HTTPException(400, "请填写反馈内容")
    fb = Feedback(user_id=user.id, ftype=body.ftype.strip() or "建议",
                  content=content, contact=body.contact.strip())
    db.add(fb)
    db.commit()
    db.refresh(fb)
    _send_feedback_email(fb, user)
    return {"id": fb.id, "email_notified": bool(SMTP_HOST and SMTP_USER and SMTP_PASS)}


@router.get("/mine")
def my_feedback(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Feedback).filter(Feedback.user_id == user.id)\
             .order_by(Feedback.created_at.desc(), Feedback.id.desc()).all()
    return [_item(fb) for fb in rows]


@router.get("/list")
def all_feedback(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.query(Feedback).order_by(Feedback.created_at.desc(), Feedback.id.desc()).all()
    users = {u.id: u for u in db.query(User).filter(
        User.id.in_([fb.user_id for fb in rows])).all()} if rows else {}
    out = []
    for fb in rows:
        u = users.get(fb.user_id)
        out.append(_item(fb, username=u.username if u else "?",
                         display_name=u.display_name if u else ""))
    return out


@router.put("/{fid}")
def reply_feedback(fid: int, body: FeedbackReplyIn, user: User = Depends(require_admin),
                   db: Session = Depends(get_db)):
    fb = db.get(Feedback, fid)
    if not fb:
        raise HTTPException(404, "反馈不存在")
    if body.reply:
        fb.reply = body.reply.strip()
    if body.status in ("new", "handled"):
        fb.status = body.status
    db.commit()
    return {"ok": True}
