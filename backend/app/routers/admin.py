import os
import shutil
import time
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..clear_service import clear_all_platform
from ..config import DATA_DIR, DATABASE_URL
from ..database import engine, get_db
from ..deps import profile_of, require_admin
from ..models import Class, User
from ..schemas import AdminUserUpdate
from ..security import hash_password

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/users")
def list_users(db: Session = Depends(get_db)):
    return [profile_of(u, db) for u in db.query(User).order_by(User.id).all()]


@router.post("/clear-all")
def clear_all(body: dict | None = None, db: Session = Depends(get_db)):
    """管理员清空全平台。body: {"keep_users": bool} 为 True 时保留所有已注册账号；
    默认（False）删除其它账号仅保留管理员。"""
    keep = bool((body or {}).get("keep_users")) if isinstance(body, dict) else False
    cnt = clear_all_platform(db, keep_users=keep)
    return {"ok": True, "kept_users": keep, "deleted": cnt}


@router.post("/restore-db")
async def restore_db(file: UploadFile = File(...)):
    """管理员整库恢复：上传本平台导出的 workbench_backup.db 文件，替换当前数据库。
    替换前自动备份当前库到 data/auto_backup_时间戳.db，防止误操作。"""
    if not DATABASE_URL.startswith("sqlite"):
        raise HTTPException(400, "当前非 SQLite 数据库，不支持整库文件恢复")
    db_path = DATABASE_URL.replace("sqlite:///", "")
    content = await file.read()
    if len(content) < 1024:
        raise HTTPException(400, "文件无效：不是合法的数据库文件")

    # 1. 恢复前自动备份当前库
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    auto_backup = os.path.join(DATA_DIR, f"auto_backup_{ts}.db")
    try:
        shutil.copy2(db_path, auto_backup)
    except OSError:
        pass

    # 2. 写入待恢复文件
    incoming = os.path.join(DATA_DIR, "restore_incoming.db")
    with open(incoming, "wb") as f:
        f.write(content)

    # 3. 释放数据库连接后替换文件（后台执行，避免阻塞当前请求）
    def _swap():
        time.sleep(0.8)
        for attempt in range(5):
            try:
                engine.dispose()
                os.replace(incoming, db_path)
                engine.dispose()  # 强制新连接打开新库
                return True
            except OSError:
                time.sleep(1)
        return False

    import threading
    ok = threading.Thread(target=_swap, daemon=True).start() or True
    return {"ok": True, "auto_backup": os.path.basename(auto_backup),
            "msg": "整库恢复已提交，几秒后生效"}


@router.put("/users/{uid}")
def update_user(uid: int, body: AdminUserUpdate, db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "用户不存在")
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.role in ("admin", "teacher"):
        u.role = body.role
    if body.head_class_id:
        c = db.get(Class, body.head_class_id)
        if not c:
            raise HTTPException(404, "班级不存在")
        conflict = db.query(User).filter(User.head_class_id == c.id,
                                         User.id != u.id,
                                         User.is_active == True).first()
        if conflict:
            raise HTTPException(400, f"班级「{c.name}」已有班主任")
    u.head_class_id = body.head_class_id
    if body.password:
        u.password_hash = hash_password(body.password)
    db.commit()
    return profile_of(u, db)
