from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Category, User

router = APIRouter(prefix="/api/categories", tags=["categories"])


class CategoryIn(BaseModel):
    group: str = "行为"
    name: str
    score: int = 0


@router.get("")
def list_categories(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    default = db.query(Category).filter(Category.class_id.is_(None)).order_by(Category.sort_order).all()
    custom = []
    if user.head_class_id:
        custom = db.query(Category).filter(Category.class_id == user.head_class_id).all()
    out = []
    for c in default:
        out.append({"id": c.id, "group": c.group, "name": c.name, "score": c.score, "custom": False})
    for c in custom:
        out.append({"id": c.id, "group": c.group, "name": c.name, "score": c.score, "custom": True})
    return out


@router.post("")
def add_category(body: CategoryIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "类别名不能为空")
    dup = db.query(Category).filter(Category.name == name,
                                    (Category.class_id.is_(None)) | (Category.class_id == user.head_class_id)).first()
    if dup:
        raise HTTPException(400, "该类别已存在")
    c = Category(class_id=user.head_class_id, group=body.group.strip() or "行为",
                 name=name, score=body.score)
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "group": c.group, "name": c.name, "score": c.score, "custom": True}


@router.put("/{cid}")
def update_category(cid: int, body: CategoryIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    c = db.get(Category, cid)
    if not c or (c.class_id not in (None, user.head_class_id)):
        raise HTTPException(404, "类别不存在")
    if body.name.strip():
        c.name = body.name.strip()
    if body.group.strip():
        c.group = body.group.strip()
    c.score = body.score
    db.commit()
    return {"ok": True}


@router.delete("/{cid}")
def delete_category(cid: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    c = db.get(Category, cid)
    if not c or c.class_id != user.head_class_id:
        raise HTTPException(404, "类别不存在")
    db.delete(c)
    db.commit()
    return {"ok": True}