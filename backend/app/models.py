from datetime import datetime

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Table, Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base

teacher_classes = Table(
    "teacher_classes", Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True),
    Column("class_id", Integer, ForeignKey("classes.id"), primary_key=True),
    Column("subject", String(50), default=""),  # 该老师在此班所教科目
)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password_hash = Column(String(200), nullable=False)
    display_name = Column(String(50), default="")
    role = Column(String(20), default="teacher")  # admin / teacher
    head_class_id = Column(Integer, ForeignKey("classes.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)


class Class(Base):
    __tablename__ = "classes"
    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)
    academic_year = Column(String(20), default="")  # 如 2025-2026
    term = Column(String(10), default="")            # 第1学期 / 第2学期
    created_at = Column(DateTime, default=datetime.now)


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("class_id", "seat_no", name="uq_class_seat"),)
    id = Column(Integer, primary_key=True)
    class_id = Column(Integer, ForeignKey("classes.id"), index=True)
    seat_no = Column(String(20), nullable=False)
    name = Column(String(50), nullable=False)
    gender = Column(String(10), default="")          # 男 / 女
    boarding_status = Column(String(10), default="")  # 内宿 / 外宿
    is_ji_du = Column(Boolean, default=False)        # 是否寄读
    phone1 = Column(String(30), default="")          # 家长电话1
    phone2 = Column(String(30), default="")          # 家长电话2
    phone3 = Column(String(30), default="")          # 学生本人电话
    address = Column(String(200), default="")
    status = Column(String(10), default="在读")      # 在读 / 转出 / 毕业
    height = Column(String(20), default="")          # 身高(cm)
    vision = Column(String(20), default="")          # 视力
    note = Column(String(200), default="")
    deleted_at = Column(DateTime, nullable=True)      # 软删除(回收站)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    class_id = Column(Integer, ForeignKey("classes.id"), nullable=True)  # NULL=系统默认
    group = Column(String(20), default="行为")  # 出勤 / 行为
    name = Column(String(50), nullable=False)
    score = Column(Integer, default=0)  # 操行分默认分值(惩罚负、奖励正)
    sort_order = Column(Integer, default=0)


class Record(Base):
    __tablename__ = "records"
    id = Column(Integer, primary_key=True)
    class_id = Column(Integer, ForeignKey("classes.id"), index=True)
    student_id = Column(Integer, ForeignKey("students.id"), index=True)
    record_date = Column(String(10), index=True)  # YYYY-MM-DD
    kind = Column(String(10))                     # reward / punish
    category_name = Column(String(50), default="")
    detail = Column(Text, default="")
    action = Column(Text, default="")             # 处理措施
    status = Column(String(10), default="待处理")  # 待处理 / 已处理
    score = Column(Integer, default=0)             # 操行分(正负)
    deleted_at = Column(DateTime, nullable=True)   # 软删除(回收站)
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.now)


class Exam(Base):
    __tablename__ = "exams"
    id = Column(Integer, primary_key=True)
    class_id = Column(Integer, ForeignKey("classes.id"), index=True)
    name = Column(String(100), nullable=False)
    exam_date = Column(String(10), default="")
    subjects = Column(Text, default="[]")  # JSON 科目列表
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.now)


class ExamScore(Base):
    """一场考试里每个考生一行。本班学生关联 student_id；其他班（全校池）仅存 full_name + school_class
       用于算全年级级排，不建立 Student 记录。"""
    __tablename__ = "exam_scores"
    __table_args__ = (UniqueConstraint("exam_id", "student_id", name="uq_exam_student"),)
    id = Column(Integer, primary_key=True)
    exam_id = Column(Integer, ForeignKey("exams.id"), index=True)
    student_id = Column(Integer, ForeignKey("students.id"), index=True, nullable=True)
    full_name = Column(String(50), default="")       # 非本班学生的姓名（本班学生也冗余存，便于展示）
    school_class = Column(String(50), default="")    # 该生所在班级名
    scores = Column(Text, default="{}")  # JSON {科目: 分数}
    total = Column(Float, default=0)
    class_rank = Column(Integer, nullable=True)
    grade_rank = Column(Integer, nullable=True)
    class_rank_no_jidu = Column(Integer, nullable=True)
    grade_rank_no_jidu = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.now)


class SeatLayout(Base):
    """座位表：每个班级一份，grid 为 JSON 二维数组 [[student_id 或 null]]"""
    __tablename__ = "seat_layouts"
    id = Column(Integer, primary_key=True)
    class_id = Column(Integer, ForeignKey("classes.id"), unique=True, index=True)
    rows = Column(Integer, default=6)
    cols = Column(Integer, default=8)
    grid = Column(Text, default="[]")  # JSON
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class Reminder(Base):
    """事务提醒：缴费截止 / 材料收集 / 体检 等"""
    __tablename__ = "reminders"
    id = Column(Integer, primary_key=True)
    class_id = Column(Integer, ForeignKey("classes.id"), index=True)
    title = Column(String(200), nullable=False)
    rtype = Column(String(20), default="其他")  # 缴费 / 材料 / 体检 / 其他
    due_date = Column(String(10), default="")    # YYYY-MM-DD
    note = Column(String(500), default="")
    done = Column(Boolean, default=False)
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.now)


class Homework(Base):
    """作业：教师在家发布，学生用一个共享账号即可查看。附件存路径+元信息于 files JSON。"""
    __tablename__ = "homeworks"
    id = Column(Integer, primary_key=True)
    class_id = Column(Integer, ForeignKey("classes.id"), index=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, default="")   # 文字作业说明
    subject = Column(String(50), default="")  # 科目
    assign_date = Column(String(10), default="")  # 布置日期
    due_date = Column(String(10), default="")     # 截止日期
    files = Column(Text, default="[]")   # JSON [{name, path, size}]
    deleted = Column(Boolean, default=False)
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.now)


class ClassFund(Base):
    """班费流水：收入/支出明细，可附发票图片"""
    __tablename__ = "class_funds"
    id = Column(Integer, primary_key=True)
    class_id = Column(Integer, ForeignKey("classes.id"), index=True)
    ftype = Column(String(10), nullable=False)   # income 收入 / expense 支出
    amount = Column(Float, default=0)            # 金额（元）
    title = Column(String(200), default="")     # 用途说明
    handler = Column(String(50), default="")    # 经手人
    fund_date = Column(String(10), default="")  # 日期 YYYY-MM-DD
    invoice = Column(String(100), default="")   # 发票/凭证图片文件名
    deleted = Column(Boolean, default=False)
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.now)


class Session(Base):
    __tablename__ = "sessions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    token = Column(String(64), unique=True, index=True)
    expires_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.now)


class Announcement(Base):
    """平台公告：管理员发布，全体用户可见，可带附件"""
    __tablename__ = "announcements"
    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, default="")
    files = Column(Text, default="[]")  # JSON [{name, path, size}]
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.now)


class AnnouncementRead(Base):
    """公告已读标记：每个用户对每条公告最多一条"""
    __tablename__ = "announcement_reads"
    __table_args__ = (UniqueConstraint("announcement_id", "user_id", name="uq_ann_user"),)
    id = Column(Integer, primary_key=True)
    announcement_id = Column(Integer, ForeignKey("announcements.id"), index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    read_at = Column(DateTime, default=datetime.now)


class Feedback(Base):
    """用户反馈：提交后存库，可邮件通知管理员，管理员可回复"""
    __tablename__ = "feedbacks"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    ftype = Column(String(20), default="建议")   # 建议 / 问题 / 其他
    content = Column(Text, nullable=False)
    contact = Column(String(100), default="")
    status = Column(String(10), default="new")   # new / handled
    reply = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.now)
