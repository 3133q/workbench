import os
import uuid

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..config import DATA_DIR
from ..database import get_db
from ..deps import get_current_user
from ..models import ClassFund, User

router = APIRouter(prefix="/api/fund", tags=["fund"])

FUND_DIR = os.path.join(DATA_DIR, "fund")
IMG_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}


def _require_class(user: User, db: Session):
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    return user.head_class_id


def _fund_dict(f: ClassFund) -> dict:
    return {
        "id": f.id, "ftype": f.ftype, "amount": f.amount, "title": f.title,
        "handler": f.handler, "fund_date": f.fund_date, "invoice": f.invoice,
        "created_at": f.created_at.strftime("%Y-%m-%d %H:%M"),
    }


@router.get("")
def list_fund(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls_id = _require_class(user, db)
    rows = db.query(ClassFund).filter(ClassFund.class_id == cls_id,
                                      ClassFund.deleted == False).order_by(
        ClassFund.fund_date.desc(), ClassFund.id.desc()).all()
    income = sum(r.amount for r in rows if r.ftype == "income")
    expense = sum(r.amount for r in rows if r.ftype == "expense")
    return {
        "items": [_fund_dict(r) for r in rows],
        "summary": {
            "income": round(income, 2),
            "expense": round(expense, 2),
            "balance": round(income - expense, 2),
            "count": len(rows),
        },
    }


@router.post("")
def create_fund(ftype: str = Form(...), amount: float = Form(...),
                title: str = Form(""), handler: str = Form(""),
                fund_date: str = Form(""), invoice: UploadFile = File(default=None),
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls_id = _require_class(user, db)
    if ftype not in ("income", "expense"):
        raise HTTPException(400, "类型必须为收入或支出")
    if amount <= 0:
        raise HTTPException(400, "金额必须大于 0")
    invoice_name = ""
    if invoice and invoice.filename:
        ext = os.path.splitext(invoice.filename)[1].lower()
        if ext not in IMG_EXT:
            raise HTTPException(400, "发票/凭证仅支持图片格式（jpg/png 等）")
        os.makedirs(FUND_DIR, exist_ok=True)
        invoice_name = f"{uuid.uuid4().hex}{ext}"
        with open(os.path.join(FUND_DIR, invoice_name), "wb") as w:
            w.write(invoice.file.read())
    f = ClassFund(class_id=cls_id, ftype=ftype, amount=amount, title=title.strip(),
                  handler=handler.strip(), fund_date=fund_date or "", invoice=invoice_name,
                  created_by=user.id)
    db.add(f)
    db.commit()
    db.refresh(f)
    return _fund_dict(f)


@router.delete("/{fid}")
def delete_fund(fid: int, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    cls_id = _require_class(user, db)
    f = db.get(ClassFund, fid)
    if not f or f.class_id != cls_id:
        raise HTTPException(404, "流水不存在")
    f.deleted = True
    db.commit()
    return {"ok": True}


@router.get("/invoice/{fname}")
def invoice_access(fname: str, token: str = "",
                   authorization: str = Header(default=""),
                   db: Session = Depends(get_db)):
    """发票图片。图片用 <img> 加载时不带 Authorization 头，支持 ?token= 鉴权。"""
    if not (authorization or token):
        raise HTTPException(401, "未登录")
    get_current_user(authorization=authorization or f"Bearer {token}", db=db)
    if "/" in fname or "\\" in fname or ".." in fname:
        raise HTTPException(400, "非法路径")
    path = os.path.join(FUND_DIR, fname)
    if not os.path.exists(path):
        raise HTTPException(404, "文件不存在")
    return FileResponse(path)
