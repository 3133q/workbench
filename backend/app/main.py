import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import FileResponse, Response

from . import models
from .config import ADMIN_PASSWORD, ADMIN_USERNAME
from .database import Base, SessionLocal, engine
from .routers import (admin, announcements, auth, categories, exports, feedback, fund,
                      grades, homework, me, records, reminders, seats, students)
from .security import hash_password

# 奖励类别是“种类”（什么事值得表扬），处理措施（表扬/发奖状等）在 records defaults 里
DEFAULT_CATEGORIES = [
    ("出勤", "迟到", -1), ("出勤", "请假", 0), ("出勤", "早退", -1),
    ("行为", "上课讲话", -1), ("行为", "带手机", -2), ("行为", "作业未完成", -1),
    ("行为", "发型不合格", -1), ("行为", "抽烟", -3), ("行为", "谈恋爱", -2),
    ("奖励", "考试进步", 2), ("奖励", "成绩提升", 2), ("奖励", "表现优秀", 2),
    ("奖励", "好人好事", 3), ("奖励", "拾金不昧", 3), ("奖励", "乐于助人", 2),
    ("奖励", "劳动积极", 1), ("奖励", "纪律进步", 1), ("奖励", "竞赛获奖", 3),
    ("奖励", "全勤", 1),
]

# 旧版默认奖励类别（表扬/奖状类是“处理措施”，不再是类别，迁移时替换掉）
OLD_REWARD_CATEGORIES = ["课堂表扬", "全班表扬", "加操行分", "发奖状", "家长表扬", "免作业一次"]


def seed():
    db = SessionLocal()
    try:
        admin = db.query(models.User).filter(models.User.username == ADMIN_USERNAME).first()
        if not admin:
            db.add(models.User(username=ADMIN_USERNAME,
                               password_hash=hash_password(ADMIN_PASSWORD),
                               display_name="管理员", role="admin"))
        else:
            admin.password_hash = hash_password(ADMIN_PASSWORD)
        if db.query(models.Category).count() == 0:
            for i, (group, name, score) in enumerate(DEFAULT_CATEGORIES):
                db.add(models.Category(class_id=None, group=group, name=name,
                                       score=score, sort_order=i))
        db.commit()
    finally:
        db.close()


def _add_cols(db, table, cols):
    from sqlalchemy import text
    existing = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})"))}
    for col, ddl in cols.items():
        if col not in existing:
            db.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))


def run_migrations():
    """轻量迁移：给旧库补充新增列（SQLite ALTER ADD COLUMN）"""
    from sqlalchemy import text
    db = SessionLocal()
    try:
        _add_cols(db, "exam_scores", {"full_name": "VARCHAR(50) DEFAULT ''",
                                      "school_class": "VARCHAR(50) DEFAULT ''"})
        _add_cols(db, "students", {"height": "VARCHAR(20) DEFAULT ''",
                                   "vision": "VARCHAR(20) DEFAULT ''",
                                   "deleted_at": "DATETIME"})
        _add_cols(db, "records", {"score": "INTEGER DEFAULT 0",
                                  "deleted_at": "DATETIME"})
        _add_cols(db, "categories", {"score": "INTEGER DEFAULT 0"})
        _add_cols(db, "classes", {"academic_year": "VARCHAR(20) DEFAULT ''",
                                  "term": "VARCHAR(10) DEFAULT ''"})
        _add_cols(db, "teacher_classes", {"subject": "VARCHAR(50) DEFAULT ''"})
        _add_cols(db, "announcements", {"files": "TEXT DEFAULT '[]'"})
        # 给已有默认类别补操行分值（仅补未设置的）
        for group, name, score in DEFAULT_CATEGORIES:
            db.execute(text("UPDATE categories SET score = :s WHERE class_id IS NULL AND name = :n AND score = 0"),
                       {"s": score, "n": name})
        # 迁移：删除旧版默认奖励类别（表扬/奖状等已改为“处理措施”），换为新奖励种类
        db.execute(text("DELETE FROM categories WHERE class_id IS NULL AND name IN ('课堂表扬','全班表扬','加操行分','发奖状','家长表扬','免作业一次')"))
        # 迁移："发型"更名为"发型不合格"（旧库默认类别），并同步历史记录的类别名
        db.execute(text("UPDATE categories SET name = '发型不合格' WHERE class_id IS NULL AND name = '发型'"))
        db.execute(text("UPDATE records SET category_name = '发型不合格' WHERE category_name = '发型'"))
        # 补齐所有缺失的系统默认类别（出勤/行为/奖励），防止空库或旧库缺类
        existing_names = {r[0] for r in db.execute(text("SELECT name FROM categories WHERE class_id IS NULL")).all()}
        max_order = db.execute(text("SELECT COALESCE(MAX(sort_order), 0) FROM categories WHERE class_id IS NULL")).scalar() or 0
        for group, name, score in DEFAULT_CATEGORIES:
            if name not in existing_names:
                max_order += 1
                db.execute(text('INSERT INTO categories (class_id, "group", name, score, sort_order) VALUES (NULL, :g, :n, :s, :o)'),
                           {"g": group, "n": name, "s": score, "o": max_order})
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    run_migrations()
    seed()
    yield


app = FastAPI(title="班主任工作台", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def html_no_cache(request, call_next):
    """入口页(html)每次使用前向服务器校验，更新后老师重开页面即得新版，无需强刷。
    带哈希的 JS/CSS 不受影响，仍走浏览器缓存。"""
    response = await call_next(request)
    if response.headers.get("content-type", "").startswith("text/html"):
        response.headers["Cache-Control"] = "no-cache"
    return response

app.include_router(auth.router)
app.include_router(me.router)
app.include_router(me.classes_router)
app.include_router(admin.router)
app.include_router(students.router)
app.include_router(categories.router)
app.include_router(records.router)
app.include_router(grades.router)
app.include_router(exports.router)
app.include_router(seats.router)
app.include_router(reminders.router)
app.include_router(homework.router)
app.include_router(fund.router)
app.include_router(announcements.router)
app.include_router(feedback.router)

class SpaStaticFiles(StaticFiles):
    """SPA 历史路由回退：请求一个不存在的文件/路径时，回退到 index.html。"""

    async def get_response(self, path: str, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404:
                index = os.path.join(self.directory, "index.html")
                return FileResponse(index)
            raise


BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIST = os.path.join(os.path.dirname(BACKEND_DIR), "frontend", "dist")
if os.path.isdir(FRONTEND_DIST):
    app.mount("/", SpaStaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
