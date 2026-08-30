import json
import os
import tempfile

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import Integer, cast, func, or_
from sqlalchemy.orm import Session

from .. import importer
from ..database import get_db
from ..deps import get_current_user
from ..models import Class, Record, Student, User
from ..schemas import StudentIn

router = APIRouter(prefix="/api/students", tags=["students"])

ALLOWED_EXT = (".xlsx", ".xls", ".csv")


def head_class_of(user: User, db: Session):
    if not user.head_class_id:
        return None
    return db.get(Class, user.head_class_id)


def student_dict(s: Student, conduct: int | None = None) -> dict:
    return {
        "id": s.id, "seat_no": s.seat_no, "name": s.name, "gender": s.gender,
        "boarding_status": s.boarding_status, "is_ji_du": s.is_ji_du,
        "phone1": s.phone1, "phone2": s.phone2, "phone3": s.phone3,
        "address": s.address, "status": s.status, "height": s.height,
        "vision": s.vision, "note": s.note,
        "conduct": 100 + (conduct if conduct is not None else 0),
    }


def conduct_map(db: Session, class_id: int) -> dict[int, int]:
    """每个学生的操行分净增减（基础分 100 之外的部分）"""
    rows = db.query(Record.student_id, func.coalesce(func.sum(Record.score), 0)) \
        .filter(Record.class_id == class_id, Record.deleted_at.is_(None)) \
        .group_by(Record.student_id).all()
    return {sid: int(total) for sid, total in rows}


@router.get("")
def list_students(search: str = "", gender: str = "", boarding: str = "", status: str = "在读",
                  page: int = 1, size: int = 200,
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    if cls is None:
        return {"class": None, "items": [], "total": 0}
    q = db.query(Student).filter(Student.class_id == cls.id, Student.deleted_at.is_(None))
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Student.name.like(like), Student.seat_no.like(like)))
    if gender:
        q = q.filter(Student.gender == gender)
    if boarding:
        q = q.filter(Student.boarding_status == boarding)
    if status:
        q = q.filter(Student.status == status)
    total = q.count()
    items = (q.order_by(cast(Student.seat_no, Integer), Student.seat_no)
             .offset((page - 1) * size).limit(size).all())
    cm = conduct_map(db, cls.id)
    return {"class": {"id": cls.id, "name": cls.name},
            "items": [student_dict(s, cm.get(s.id)) for s in items], "total": total}


def ensure_seat_unique(db: Session, class_id: int, seat_no: str, exclude_id: int | None = None):
    q = db.query(Student).filter(Student.class_id == class_id, Student.seat_no == seat_no)
    if exclude_id:
        q = q.filter(Student.id != exclude_id)
    if q.first():
        raise HTTPException(400, f"座号 {seat_no} 在班里已存在")


@router.post("")
def create_student(body: StudentIn, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    if cls is None:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    seat = body.seat_no.strip()
    name = body.name.strip()
    if not seat or not name:
        raise HTTPException(400, "座号和姓名不能为空")
    ensure_seat_unique(db, cls.id, seat)
    s = Student(class_id=cls.id, seat_no=seat, name=name, gender=body.gender.strip(),
                boarding_status=body.boarding_status.strip(), is_ji_du=body.is_ji_du,
                phone1=body.phone1.strip(), phone2=body.phone2.strip(),
                phone3=body.phone3.strip(), address=body.address.strip(),
                status=body.status.strip() or "在读", height=body.height.strip(),
                vision=body.vision.strip(), note=body.note.strip())
    db.add(s)
    db.commit()
    db.refresh(s)
    return student_dict(s)


@router.put("/{sid}")
def update_student(sid: int, body: StudentIn, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    if cls is None:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    s = db.get(Student, sid)
    if not s or s.class_id != cls.id:
        raise HTTPException(404, "学生不存在")
    seat = body.seat_no.strip()
    name = body.name.strip()
    if not seat or not name:
        raise HTTPException(400, "座号和姓名不能为空")
    if seat != s.seat_no:
        ensure_seat_unique(db, cls.id, seat, exclude_id=s.id)
    s.seat_no, s.name = seat, name
    s.gender = body.gender.strip()
    s.boarding_status = body.boarding_status.strip()
    s.is_ji_du = body.is_ji_du
    s.phone1 = body.phone1.strip()
    s.phone2 = body.phone2.strip()
    s.phone3 = body.phone3.strip()
    s.address = body.address.strip()
    s.status = body.status.strip() or "在读"
    s.height = body.height.strip()
    s.vision = body.vision.strip()
    s.note = body.note.strip()
    db.commit()
    db.refresh(s)
    return student_dict(s)


@router.delete("/{sid}")
def delete_student(sid: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    if cls is None:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    s = db.get(Student, sid)
    if not s or s.class_id != cls.id:
        raise HTTPException(404, "学生不存在")
    from datetime import datetime
    s.deleted_at = datetime.now()  # 软删除 → 回收站
    db.commit()
    return {"ok": True}


@router.post("/start-new-term")
def start_new_term(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """多学期：开启新学期 = 当前在读学生全部归档为「毕业」，清空座位表，等待导入新生。"""
    from datetime import datetime
    cls = head_class_of(user, db)
    if cls is None:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    count = db.query(Student).filter(Student.class_id == cls.id,
                                     Student.deleted_at.is_(None),
                                     Student.status == "在读").update(
        {Student.status: "毕业", Student.updated_at: datetime.now()})
    # 清空座位表
    from ..models import SeatLayout
    layout = db.query(SeatLayout).filter(SeatLayout.class_id == cls.id).first()
    if layout:
        layout.grid = "[]"
    db.commit()
    return {"archived": int(count)}


@router.get("/trash")
def trash_students(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    if cls is None:
        return {"items": []}
    items = db.query(Student).filter(Student.class_id == cls.id,
                                     Student.deleted_at.isnot(None)).all()
    return {"items": [student_dict(s) for s in items]}


@router.post("/restore/{sid}")
def restore_student(sid: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    if cls is None:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    s = db.get(Student, sid)
    if not s or s.class_id != cls.id:
        raise HTTPException(404, "学生不存在")
    s.deleted_at = None
    db.commit()
    return {"ok": True}


@router.delete("/trash/{sid}")
def purge_student(sid: int, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """彻底删除（从回收站永久清除）"""
    cls = head_class_of(user, db)
    if cls is None:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    s = db.get(Student, sid)
    if not s or s.class_id != cls.id:
        raise HTTPException(404, "学生不存在")
    db.delete(s)
    db.commit()
    return {"ok": True}


def save_upload(file: UploadFile) -> str:
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, "只支持 xlsx / xls / csv 文件")
    fd, path = tempfile.mkstemp(suffix=ext)
    os.close(fd)
    with open(path, "wb") as f:
        f.write(file.file.read())
    return path


def build_preview(cls, names, sheet_index, header, mapping, parsed):
    has_class = any(f == "class_" for f in mapping.values())
    in_class, skipped, warnings, other_class = [], 0, [], 0
    for rn, p in parsed:
        if has_class:
            if not importer.class_matches(p.get("class_", ""), cls.name):
                skipped += 1
                other_class += 1
                continue
        if not p.get("name"):
            skipped += 1
            if len(warnings) < 5:
                warnings.append(f"第{rn}行缺姓名，已跳过")
            continue
        in_class.append({"row": rn, **p})
    if other_class:
        warnings.insert(0, f"{other_class} 行属于其他班级（或班级为空），不会导入")
    return {
        "sheets": names,
        "sheet_index": sheet_index,
        "sheet_name": names[sheet_index] if names else "",
        "header": header,
        "mapping": mapping,
        "rows_total": len(parsed),
        "rows_class": len(in_class),
        "rows_skipped": skipped,
        "warnings": warnings,
        "preview": in_class[:15],
    }


@router.post("/import/preview")
async def import_preview(file: UploadFile = File(...), sheet_index: int = Form(0),
                         user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    if cls is None:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    path = save_upload(file)
    try:
        names, idx, rows = importer.read_rows(path, sheet_index)
        header_idx = importer.guess_header(rows)
        if header_idx is None:
            raise HTTPException(400, "没识别到表头（姓名/座号等），请检查文件内容")
        sample = rows[header_idx + 1:header_idx + 12]
        mapping = importer.map_columns(rows[header_idx], sample)
        parsed = importer.parse_rows(rows, header_idx, mapping)
        return build_preview(cls, names, idx, rows[header_idx], mapping, parsed)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


@router.post("/import/confirm")
async def import_confirm(file: UploadFile = File(...), sheet_index: int = Form(0),
                         mapping: str = Form("{}"), update_existing: bool = Form(False),
                         user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    if cls is None:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    path = save_upload(file)
    try:
        names, idx, rows = importer.read_rows(path, sheet_index)
        header_idx = importer.guess_header(rows)
        if header_idx is None:
            raise HTTPException(400, "没识别到表头，请检查文件内容")
        m = json.loads(mapping or "{}")
        m = {int(k): v for k, v in m.items() if v}
        parsed = importer.parse_rows(rows, header_idx, m)
        has_class = any(f == "class_" for f in m.values())
        inserted = updated = skipped = 0
        details = []
        for rn, p in parsed:
            if has_class and not importer.class_matches(p.get("class_", ""), cls.name):
                skipped += 1
                continue
            name = p.get("name", "").strip()
            if not name:
                skipped += 1
                continue
            seat = p.get("seat_no", "").strip()
            if not seat:
                seat = str(next_seat_no(db, cls.id))
            existing = db.query(Student).filter(
                Student.class_id == cls.id, Student.seat_no == seat).first()
            if existing:
                if not update_existing:
                    skipped += 1
                    if len(details) < 5:
                        details.append(f"座号{seat} 已有学生已跳过（可勾选“更新已有”）")
                    continue
                existing.name = name
                if p.get("gender"):
                    existing.gender = p["gender"]
                if p.get("boarding"):
                    existing.boarding_status = p["boarding"]
                if p.get("jidu"):
                    existing.is_ji_du = importer.cell_str(p["jidu"]).lower() in importer.JIDU_YES
                if p.get("phone1"):
                    existing.phone1 = p["phone1"]
                if p.get("phone2"):
                    existing.phone2 = p["phone2"]
                if p.get("phone3"):
                    existing.phone3 = p["phone3"]
                if p.get("address"):
                    existing.address = p["address"]
                if p.get("note"):
                    existing.note = p["note"]
                updated += 1
            else:
                db.add(Student(
                    class_id=cls.id, seat_no=seat, name=name,
                    gender=p.get("gender", ""), boarding_status=p.get("boarding", ""),
                    is_ji_du=importer.cell_str(p.get("jidu", "")).lower() in importer.JIDU_YES,
                    phone1=p.get("phone1", ""), phone2=p.get("phone2", ""),
                    phone3=p.get("phone3", ""), address=p.get("address", ""),
                    note=p.get("note", ""), status="在读"))
                inserted += 1
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(400, "导入失败：文件内存在重复座号等冲突，请检查后重试")
        return {"inserted": inserted, "updated": updated, "skipped": skipped,
                "details": details}
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def next_seat_no(db: Session, class_id: int) -> int:
    nums = [int(s.seat_no) for s in
            db.query(Student).filter(Student.class_id == class_id).all()
            if s.seat_no.isdigit()]
    return (max(nums) + 1) if nums else 1
