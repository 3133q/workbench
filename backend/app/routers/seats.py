import json
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Class, Record, SeatLayout, Student, User

router = APIRouter(prefix="/api/seats", tags=["seats"])


def _require_class(user: User, db: Session) -> int:
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    return user.head_class_id


def _get_layout(db: Session, class_id: int) -> SeatLayout:
    layout = db.query(SeatLayout).filter(SeatLayout.class_id == class_id).first()
    if not layout:
        layout = SeatLayout(class_id=class_id, rows=6, cols=8, grid="[]")
        db.add(layout)
        db.commit()
        db.refresh(layout)
    return layout


def _grid_of(layout: SeatLayout) -> list:
    try:
        return json.loads(layout.grid or "[]")
    except Exception:
        return []


@router.get("")
def get_seats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    layout = _get_layout(db, class_id)
    grid = _grid_of(layout)
    stu_map = {s.id: s for s in
               db.query(Student).filter(Student.class_id == class_id,
                                        Student.deleted_at.is_(None),
                                        Student.status == "在读").all()}
    assigned = []
    for row in grid:
        for sid in row:
            if sid and sid in stu_map:
                assigned.append(sid)
    free = [{"id": s.id, "seat_no": s.seat_no, "name": s.name, "gender": s.gender}
            for s in stu_map.values() if s.id not in assigned]
    free.sort(key=lambda x: (x["seat_no"].isdigit() is False, int(x["seat_no"]) if x["seat_no"].isdigit() else x["seat_no"]))
    return {
        "rows": layout.rows, "cols": layout.cols, "grid": grid,
        "students": [{"id": s.id, "seat_no": s.seat_no, "name": s.name, "gender": s.gender}
                     for s in stu_map.values()],
        "free": free,
    }


class SeatSaveIn(BaseModel):
    rows: int = 6
    cols: int = 8
    grid: list = []


@router.post("")
def save_seats(body: SeatSaveIn, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    class_id = _require_class(user, db)
    layout = _get_layout(db, class_id)
    rows = max(1, min(15, body.rows))
    cols = max(1, min(15, body.cols))
    layout.rows, layout.cols = rows, cols
    grid = []
    for r in range(rows):
        row = body.grid[r] if r < len(body.grid) else []
        grid.append([row[c] if c < len(row) else None for c in range(cols)])
    layout.grid = json.dumps(grid, ensure_ascii=False)
    db.commit()
    return {"ok": True}


class SeatAutoIn(BaseModel):
    rows: int = 6
    cols: int = 8
    rules: list[str] = ["height"]  # height / vision / discipline，可多选
    priority_ids: list[int] = []   # 优先坐前排的学生（如近视、需关注）
    field: str = ""               # 自定义排序字段：seat_no / name / exam:{eid} / 空=不启用


@router.post("/auto")
def auto_seats(body: SeatAutoIn, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    """自动排座：优先名单坐最前，其余按规则排序后蛇形填充。靠前=讲台方向。"""
    class_id = _require_class(user, db)
    students = db.query(Student).filter(Student.class_id == class_id,
                                        Student.deleted_at.is_(None),
                                        Student.status == "在读").all()

    # 最近30天违纪次数
    start = (date.today() - timedelta(days=30)).isoformat()
    punish_rows = db.query(Record.student_id, func.count(Record.id)) \
        .filter(Record.class_id == class_id, Record.deleted_at.is_(None),
                Record.kind == "punish", Record.record_date >= start) \
        .group_by(Record.student_id).all()
    punish_map = {sid: int(c) for sid, c in punish_rows}

    # 自定义字段：某场考试总分（高→低排前面）
    exam_scores = {}
    field = body.field or ""
    if field.startswith("exam:"):
        try:
            eid = int(field.split(":", 1)[1])
        except (ValueError, IndexError):
            eid = None
        if eid:
            from ..models import ExamScore
            for sc in db.query(ExamScore).filter(ExamScore.exam_id == eid,
                                                 ExamScore.student_id.isnot(None)).all():
                exam_scores[sc.student_id] = sc.total if sc.total is not None else 0

    def base_sort_key(stu: Student) -> float:
        s = 0.0
        if "height" in body.rules:
            try:
                s += float(stu.height or 0) or 170
            except ValueError:
                s += 170
        if "vision" in body.rules:
            try:
                v = float(stu.vision) or 5.0
            except ValueError:
                v = 5.0
            s += max(0.0, 5.0 - v) * 10
        if "discipline" in body.rules:
            s -= punish_map.get(stu.id, 0) * 5
        return s

    def field_key(stu: Student):
        """自定义字段排序键（数值越小排越前）"""
        if field == "seat_no":
            return (0, int(stu.seat_no) if str(stu.seat_no).isdigit() else 9999)
        if field == "name":
            return (0, stu.name or "")
        if exam_scores:
            # 总分高的排前面（数值大的键小）
            return (-(exam_scores.get(stu.id, -1)), stu.name or "")
        return (1, 0)

    priority_set = set(body.priority_ids or [])
    prio_students = [s for s in students if s.id in priority_set]
    rest_students = [s for s in students if s.id not in priority_set]
    # 优先名单内部也按规则排序（近视最严重的最前等）
    ordered = sorted(prio_students, key=base_sort_key)
    # 其余：优先按字段排序（如果启用了字段），再按规则
    if field:
        rest_sorted = sorted(rest_students, key=field_key)
    else:
        rest_sorted = sorted(rest_students, key=base_sort_key)
    ordered.extend(rest_sorted)

    rows, cols = max(1, min(15, body.rows)), max(1, min(15, body.cols))
    grid = [[None] * cols for _ in range(rows)]
    i = 0
    for r in range(rows):
        c_range = range(cols) if r % 2 == 0 else range(cols - 1, -1, -1)
        for c in c_range:
            if i < len(ordered):
                grid[r][c] = ordered[i].id
                i += 1
    return {"rows": rows, "cols": cols, "grid": grid,
            "placed": i, "total": len(students)}
