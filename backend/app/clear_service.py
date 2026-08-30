# -*- coding: utf-8 -*-
"""清除数据服务。

两种清除力度：
  - clear_class_data(db, class_id)：清空某一个班的所有业务数据（名单、记录、成绩、座位、
    作业、班费、提醒、自定义类别、共享账号），班级记录本身保留，方便导错后重来。
  - clear_all_platform(db)：管理员用，清空全平台所有数据（学生/记录/成绩/座位/作业/班费/
    提醒/类别/所有用户账号/班级），仅保留默认管理员账号（可传 keep_users 保留其它账号）。
返回值：dict 说明各项删除数量。
"""
import json
import os

from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import DATA_DIR
from .models import (Announcement, AnnouncementRead, Category, Class, ClassFund, Exam,
                     ExamScore, Feedback, Homework, Record, Reminder, SeatLayout,
                     Session as Sess, Student, User)

FUND_DIR = os.path.join(DATA_DIR, "fund")
HW_DIR = os.path.join(DATA_DIR, "homework")


def _purge_files(folder):
    """清空某个附件目录里的文件（保留目录本身）。"""
    if os.path.isdir(folder):
        for fn in os.listdir(folder):
            try:
                p = os.path.join(folder, fn)
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass


def _count_del(db, model, **filters):
    n = db.query(model).filter_by(**filters).count()
    db.query(model).filter_by(**filters).delete(synchronize_session=False)
    return n


def clear_class_data(db: Session, class_id: int) -> dict:
    """清空某个班的所有业务数据。班级记录保留。返回删除统计。"""
    cnt = {}
    # 考试与成绩
    exams = [e.id for e in db.query(Exam).filter(Exam.class_id == class_id).all()]
    if exams:
        cnt["exam_scores"] = db.query(ExamScore).filter(ExamScore.exam_id.in_(exams))\
            .delete(synchronize_session=False)
    cnt["exams"] = _count_del(db, Exam, class_id=class_id)
    # 记录（含软删）
    cnt["records"] = _count_del(db, Record, class_id=class_id)
    # 学生（含软删/回收站）—— 学生先删，因为成绩等已软删除
    cnt["students"] = _count_del(db, Student, class_id=class_id)
    # 座位表
    cnt["seats"] = _count_del(db, SeatLayout, class_id=class_id)
    # 提醒
    cnt["reminders"] = _count_del(db, Reminder, class_id=class_id)
    # 收集该班附件文件列表（在删除记录之前解析 JSON）
    hw_files_to_delete = []
    for h in db.query(Homework).filter(Homework.class_id == class_id).all():
        try:
            for f in json.loads(h.files):
                if f.get("path"):
                    hw_files_to_delete.append(f["path"])
        except Exception:
            pass
    fund_files_to_delete = []
    for f in db.query(ClassFund).filter(ClassFund.class_id == class_id).all():
        if f.invoice:
            fund_files_to_delete.append(f.invoice)

    # 作业
    cnt["homeworks"] = _count_del(db, Homework, class_id=class_id)
    # 班费
    cnt["funds"] = _count_del(db, ClassFund, class_id=class_id)
    # 该班自定义类别
    cnt["categories"] = _count_del(db, Category, class_id=class_id)
    # 绑定该班的学生共享账号（学生角色，head_class_id=class_id）
    share = db.query(User).filter(User.head_class_id == class_id, User.role == "student").all()
    cnt["share_accounts"] = len(share)
    for u in share:
        db.delete(u)
    # 仅删除该班的附件文件（避免波及其他班）
    for fname in hw_files_to_delete:
        try:
            p = os.path.join(HW_DIR, fname)
            if os.path.isfile(p):
                os.remove(p)
        except OSError:
            pass
    for fname in fund_files_to_delete:
        try:
            p = os.path.join(FUND_DIR, fname)
            if os.path.isfile(p):
                os.remove(p)
        except OSError:
            pass
    db.commit()
    return cnt


def clear_all_platform(db: Session, keep_users: bool = False) -> dict:
    """清空全平台：所有业务数据 + 所有班级 + 所有用户（可选保留非 admin 用户）。

    keep_users=True 时：保留所有已注册账号，仅清数据与班级（会把用户 head/teach 解绑）。
    keep_users=False 时：仅保留默认管理员，其余用户（老师/学生共享账号）全部删除。
    """
    cnt = {"exam_scores": db.query(ExamScore).delete(synchronize_session=False),
           "exams": db.query(Exam).delete(synchronize_session=False),
           "records": db.query(Record).delete(synchronize_session=False),
           "students": db.query(Student).delete(synchronize_session=False),
           "seats": db.query(SeatLayout).delete(synchronize_session=False),
           "reminders": db.query(Reminder).delete(synchronize_session=False),
           "homeworks": db.query(Homework).delete(synchronize_session=False),
           "funds": db.query(ClassFund).delete(synchronize_session=False),
           "categories": db.query(Category).filter(Category.class_id.isnot(None))
                         .delete(synchronize_session=False),  # 系统默认类别保留
           "announcements": db.query(Announcement).delete(synchronize_session=False),
           "announcement_reads": db.query(AnnouncementRead).delete(synchronize_session=False),
           "feedbacks": db.query(Feedback).delete(synchronize_session=False),
           }
    # 班级表
    cnt["classes"] = db.query(Class).delete(synchronize_session=False)

    if keep_users:
        # 解绑所有用户的班主任/任教关系；保留管理员登录态，其它用户 session 失效
        db.execute(text("UPDATE users SET head_class_id = NULL"))
        db.execute(text("DELETE FROM teacher_classes"))
        admins = [u.id for u in db.query(User).filter(User.role == "admin").all()]
        if admins:
            db.query(Sess).filter(~Sess.user_id.in_(admins)).delete(synchronize_session=False)
        else:
            db.query(Sess).delete(synchronize_session=False)
        cnt["users_deleted"] = 0
    else:
        # 删除学生共享账号角色与普通老师账号，保留 admin（默认管理员）
        admins = [u.id for u in db.query(User).filter(User.role == "admin").all()]
        target = db.query(User)
        if admins:
            target = target.filter(~User.id.in_(admins))
        cnt["users_deleted"] = target.delete(synchronize_session=False)
        db.execute(text("DELETE FROM teacher_classes"))
        db.query(Sess).delete(synchronize_session=False)

    _purge_files(FUND_DIR)
    _purge_files(HW_DIR)
    db.commit()
    return cnt