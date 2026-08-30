import csv
import io
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Category, Exam, ExamScore, Record, Student, User
from .students import student_dict

router = APIRouter(prefix="/api/records", tags=["records"])


class RecordIn(BaseModel):
    student_ids: list[int]
    record_date: str
    kind: str = "punish"  # reward / punish
    category_name: str = ""
    detail: str = ""
    action: str = ""
    status: str = "待处理"


class RecordEdit(BaseModel):
    detail: str = None
    action: str = None
    status: str = None
    kind: str = None
    category_name: str = None
    record_date: str = None


@router.get("/defaults")
def record_defaults(user: User = Depends(get_current_user)):
    return {
        "students": [],
        "categories": [
            {"group": "出勤", "name": "迟到", "score": -1}, {"group": "出勤", "name": "请假", "score": 0},
            {"group": "出勤", "name": "早退", "score": -1}, {"group": "行为", "name": "上课讲话", "score": -1},
            {"group": "行为", "name": "带手机", "score": -2}, {"group": "行为", "name": "作业未完成", "score": -1},
            {"group": "行为", "name": "发型不合格", "score": -1}, {"group": "行为", "name": "抽烟", "score": -3},
            {"group": "行为", "name": "谈恋爱", "score": -2},
            {"group": "奖励", "name": "考试进步", "score": 2}, {"group": "奖励", "name": "成绩提升", "score": 2},
            {"group": "奖励", "name": "表现优秀", "score": 2}, {"group": "奖励", "name": "好人好事", "score": 3},
            {"group": "奖励", "name": "拾金不昧", "score": 3}, {"group": "奖励", "name": "乐于助人", "score": 2},
            {"group": "奖励", "name": "劳动积极", "score": 1}, {"group": "奖励", "name": "纪律进步", "score": 1},
            {"group": "奖励", "name": "竞赛获奖", "score": 3}, {"group": "奖励", "name": "全勤", "score": 1},
        ],
        "punish_actions": ["罚抄课文", "写检讨", "叫家长", "写保证书", "打扫卫生", "站立反思", "扣操行分"],
        "reward_actions": ["课堂表扬", "全班表扬", "加操行分", "发奖状", "家长表扬", "免作业一次", "颁发奖状"],
    }


def _require_class(user: User, db: Session):
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    return user.head_class_id


def _category_score(db: Session, class_id: int, name: str, kind: str) -> int:
    """根据类别查默认操行分值，并按奖惩类型取正负号"""
    cat = db.query(Category).filter(
        Category.name == name,
        (Category.class_id.is_(None)) | (Category.class_id == class_id),
    ).order_by(Category.class_id.is_(None)).first()
    score = cat.score if cat else 0
    if kind == "punish" and score > 0:
        score = -score
    if kind == "reward" and score < 0:
        score = abs(score)
    return score


@router.get("")
def list_records(record_date: str = "", student_id: int = None, kind: str = "",
                 category: str = "", status: str = "", month: str = "",
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    q = db.query(Record).filter(Record.class_id == class_id)
    if record_date:
        q = q.filter(Record.record_date == record_date)
    if student_id:
        q = q.filter(Record.student_id == student_id)
    if kind:
        q = q.filter(Record.kind == kind)
    if category:
        q = q.filter(Record.category_name == category)
    if status:
        q = q.filter(Record.status == status)
    if month:
        q = q.filter(Record.record_date.like(f"{month}%"))
    q = q.filter(Record.deleted_at.is_(None))
    rows = q.order_by(Record.record_date.desc(), Record.id.desc()).all()

    stu_map = {s.id: s for s in db.query(Student).filter(Student.class_id == class_id).all()}
    out = []
    for r in rows:
        s = stu_map.get(r.student_id)
        if not s:
            continue
        out.append({
            "id": r.id, "record_date": r.record_date, "kind": r.kind,
            "category_name": r.category_name, "detail": r.detail, "action": r.action,
            "status": r.status, "score": r.score,
            "student": {"id": s.id, "seat_no": s.seat_no, "name": s.name},
        })
    return out


@router.get("/calendar")
def calendar_month(year: int, month: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    prefix = f"{year:04d}-{month:02d}"
    rows = db.query(Record.record_date, func.count(Record.id),
                    func.sum(case((Record.kind == "punish", 1), else_=0)),
                    func.sum(case((Record.kind == "reward", 1), else_=0))) \
        .filter(Record.class_id == class_id, Record.record_date.like(prefix + "%"),
                Record.deleted_at.is_(None)) \
        .group_by(Record.record_date).all()
    return {r: {"punish": int(p), "reward": int(rw)} for r, c, p, rw in rows}


@router.get("/student/{sid}")
def student_records(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    s = db.get(Student, sid)
    if not s or s.class_id != class_id:
        raise HTTPException(404, "学生不存在")
    rows = db.query(Record).filter(Record.student_id == sid,
                                   Record.deleted_at.is_(None)).order_by(
        Record.record_date.desc(), Record.id.desc()).all()
    total = db.query(func.coalesce(func.sum(Record.score), 0)).filter(
        Record.student_id == sid, Record.deleted_at.is_(None)).scalar() or 0
    return {
        "student": student_dict(s, int(total)),
        "conduct": 100 + int(total),
        "records": [{
            "id": r.id, "record_date": r.record_date, "kind": r.kind,
            "category_name": r.category_name, "detail": r.detail, "action": r.action,
            "status": r.status, "score": r.score,
        } for r in rows],
    }


@router.post("")
def add_record(body: RecordIn, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    if not body.student_ids:
        raise HTTPException(400, "请选择学生")
    if body.kind not in ("reward", "punish"):
        raise HTTPException(400, "奖惩类型不正确")
    if not body.category_name:
        raise HTTPException(400, "请选择类别")
    rdate = body.record_date or date.today().isoformat()
    score = _category_score(db, class_id, body.category_name, body.kind)
    count = 0
    for sid in body.student_ids:
        s = db.get(Student, sid)
        if not s or s.class_id != class_id:
            continue
        db.add(Record(class_id=class_id, student_id=sid, record_date=rdate,
                      kind=body.kind, category_name=body.category_name,
                      detail=body.detail.strip(), action=body.action.strip(),
                      status=body.status, score=score, created_by=user.id))
        count += 1
    db.commit()
    return {"count": count, "score": score}


@router.put("/{rid}")
def edit_record(rid: int, body: RecordEdit, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    r = db.get(Record, rid)
    if not r or r.class_id != class_id:
        raise HTTPException(404, "记录不存在")
    for field in ("detail", "action", "status", "kind", "category_name", "record_date"):
        v = getattr(body, field)
        if v is not None:
            setattr(r, field, v)
    db.commit()
    return {"ok": True}


@router.delete("/{rid}")
def delete_record(rid: int, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    r = db.get(Record, rid)
    if not r or r.class_id != class_id:
        raise HTTPException(404, "记录不存在")
    r.deleted_at = datetime.now()  # 软删除 → 回收站
    db.commit()
    return {"ok": True}


@router.get("/trash")
def trash_records(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    rows = db.query(Record).filter(Record.class_id == class_id,
                                   Record.deleted_at.isnot(None)).all()
    stu_map = {s.id: s for s in db.query(Student).filter(Student.class_id == class_id).all()}
    out = []
    for r in rows:
        s = stu_map.get(r.student_id)
        out.append({
            "id": r.id, "record_date": r.record_date, "kind": r.kind,
            "category_name": r.category_name, "detail": r.detail,
            "student": {"id": s.id if s else None, "name": s.name if s else ""},
        })
    return {"items": out}


@router.post("/restore/{rid}")
def restore_record(rid: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    r = db.get(Record, rid)
    if not r or r.class_id != class_id:
        raise HTTPException(404, "记录不存在")
    r.deleted_at = None
    db.commit()
    return {"ok": True}


@router.delete("/trash/{rid}")
def purge_record(rid: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    r = db.get(Record, rid)
    if not r or r.class_id != class_id:
        raise HTTPException(404, "记录不存在")
    db.delete(r)
    db.commit()
    return {"ok": True}


@router.get("/stats")
def record_stats(start: str = "", end: str = "", month: str = "",
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """违纪统计：类别分布 + 每日趋势（按起止日期或最近30天）"""
    class_id = _require_class(user, db)
    today = date.today()
    _start = start or (today - timedelta(days=29)).isoformat()
    _end = end or today.isoformat()

    q = db.query(Record).filter(Record.class_id == class_id,
                                Record.deleted_at.is_(None),
                                Record.record_date >= _start,
                                Record.record_date <= _end)
    if month:
        q = q.filter(Record.record_date.like(month + "%"))

    # 违纪统计口径：kind=punish 且 不是“请假”（请假为中性，不计违纪）
    not_absent = Record.category_name != "请假"
    by_category = q.filter(Record.kind == "punish", not_absent) \
        .with_entities(Record.category_name, func.count(Record.id)) \
        .group_by(Record.category_name).order_by(func.count(Record.id).desc()).all()

    daily_lines = q.filter(Record.kind == "punish", not_absent) \
        .with_entities(Record.record_date, func.count(Record.id)) \
        .group_by(Record.record_date).order_by(Record.record_date).all()

    kind_summary = q.with_entities(Record.kind, func.count(Record.id)) \
        .group_by(Record.kind).all()

    return {
        "by_category": [{"name": n, "count": c} for n, c in by_category],
        "daily": [{"date": d, "count": c} for d, c in daily_lines],
        "kind": {k: int(c) for k, c in kind_summary},
    }


def _period_range(ptype: str, ref: date):
    if ptype == "week":
        monday = ref - timedelta(days=ref.weekday())
        return monday, monday + timedelta(days=6)
    return ref.replace(day=1), (ref.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


@router.get("/summary")
def record_summary(ptype: str = "week", ref: str = "", user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """周报/月报汇总：出勤、违纪分类、奖励、进步学生"""
    class_id = _require_class(user, db)
    ref_date = date.fromisoformat(ref) if ref else date.today()
    start, end = _period_range(ptype, ref_date)
    s, e = start.isoformat(), end.isoformat()

    rows = db.query(Record, Student).join(Student, Record.student_id == Student.id) \
        .filter(Record.class_id == class_id, Record.deleted_at.is_(None),
                Record.record_date >= s, Record.record_date <= e).all()

    attendance = {}
    behavior = {}   # 行为明细：含出勤 + 行为 + 奖励全部类别
    rewards = 0
    punish_count = 0
    student_punish = {}
    detail = []
    for r, stu in rows:
        if r.kind == "reward":
            rewards += 1
            behavior[r.category_name] = behavior.get(r.category_name, 0) + 1
            detail.append({
                "record_date": r.record_date, "kind": r.kind,
                "category_name": r.category_name, "detail": r.detail,
                "action": r.action, "status": r.status, "score": r.score,
                "student": {"id": stu.id, "seat_no": stu.seat_no, "name": stu.name},
            })
            continue
        # 出勤类别：进顶部出勤统计
        if r.category_name in ("迟到", "请假", "早退"):
            attendance[r.category_name] = attendance.get(r.category_name, 0) + 1
        if r.category_name == "请假":
            # 请假中立：进行为明细（灰色），但不算违纪（不计违纪人次/图表/违纪榜），不扣分不加分
            behavior[r.category_name] = behavior.get(r.category_name, 0) + 1
            detail.append({
                "record_date": r.record_date, "kind": r.kind,
                "category_name": r.category_name, "detail": r.detail,
                "action": r.action, "status": r.status, "score": r.score,
                "student": {"id": stu.id, "seat_no": stu.seat_no, "name": stu.name},
            })
            continue
        punish_count += 1
        student_punish[stu.name] = student_punish.get(stu.name, 0) + 1
        # 迟到/早退及自定义违纪进行为明细
        behavior[r.category_name] = behavior.get(r.category_name, 0) + 1
        detail.append({
            "record_date": r.record_date, "kind": r.kind,
            "category_name": r.category_name, "detail": r.detail,
            "action": r.action, "status": r.status, "score": r.score,
            "student": {"id": stu.id, "seat_no": stu.seat_no, "name": stu.name},
        })
    detail.sort(key=lambda d: d["record_date"], reverse=True)

    # 行为明细类别归类：出勤与自定义按记录类型，请假固定为中性（灰色）
    kind_of = {}
    for d in detail:
        if d["category_name"] not in kind_of:
            kind_of[d["category_name"]] = "neutral" if d["category_name"] == "请假" else d["kind"]
    behavior = {n: {"count": c, "kind": "neutral" if n == "请假" else kind_of.get(n, "punish")} for n, c in behavior.items()}

    top = sorted(student_punish.items(), key=lambda kv: kv[1], reverse=True)[:5]

    # 成绩进步：最近两场考试排名对比
    exams = db.query(Exam).filter(Exam.class_id == class_id).order_by(Exam.id.desc()).limit(2).all()
    improved = []
    if len(exams) >= 2:
        e1, e2 = exams[1], exams[0]
        scores = db.query(ExamScore).filter(ExamScore.exam_id.in_([e1.id, e2.id]),
                                            ExamScore.student_id.isnot(None)).all()
        by_stu = {}
        for sc in scores:
            by_stu.setdefault(sc.student_id, {})[sc.exam_id] = sc
        stu_map = {s.id: s for s in db.query(Student).filter(Student.class_id == class_id).all()}
        for sid, m in by_stu.items():
            if e1.id in m and e2.id in m and m[e1.id].grade_rank and m[e2.id].grade_rank:
                diff = m[e2.id].grade_rank - m[e1.id].grade_rank
                if diff > 0:
                    improved.append({"name": stu_map[sid].name if sid in stu_map else m[e1.id].full_name,
                                     "up": diff})
        improved.sort(key=lambda x: x["up"], reverse=True)
        improved = improved[:10]

    return {
        "period": {"start": s, "end": e},
        "attendance": attendance,
        "behavior": behavior,
        "rewards": rewards,
        "punish_total": punish_count,
        "detail": detail,
        "top_students": [{"name": n, "count": c} for n, c in top],
        "improved": improved,
    }


@router.get("/export")
def export(class_id: int = None, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    cls_id = _require_class(user, db)
    rows = db.query(Record).filter(Record.class_id == cls_id,
                                   Record.deleted_at.is_(None)).order_by(
        Record.record_date.desc()).all()
    stu_map = {s.id: s for s in db.query(Student).filter(Student.class_id == cls_id).all()}
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["日期", "座号", "姓名", "奖惩", "类别", "说明", "处理措施", "状态"])
    for r in rows:
        s = stu_map.get(r.student_id)
        w.writerow([r.record_date, s.seat_no if s else "", s.name if s else "",
                    "奖励" if r.kind == "reward" else "惩罚",
                    r.category_name, r.detail, r.action, r.status])
    csv_bom = "\ufeff" + buf.getvalue()
    return Response(content=csv_bom, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=records.csv"})