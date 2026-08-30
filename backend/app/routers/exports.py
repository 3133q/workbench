"""导出与备份：学生名单 / 记录 / 成绩 导出 Excel，全量数据备份下载与恢复"""
import io
import json
import os
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_db, engine
from ..deps import get_current_user
from ..models import (Category, Class, Exam, ExamScore, Record, SeatLayout, Student, User)

router = APIRouter(prefix="/api/export", tags=["export"])


def _attachment_header(filename: str) -> str:
    """生成兼容中文文件名的 Content-Disposition（RFC 5987）"""
    from urllib.parse import quote
    return f"attachment; filename*=UTF-8''{quote(filename)}"


def _excel_response(buf: io.BytesIO, filename: str) -> Response:
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _attachment_header(filename)},
    )


def _make_wb():
    import openpyxl
    return openpyxl.Workbook()


def head_class_of(user: User, db: Session):
    if not user.head_class_id:
        raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
    return db.get(Class, user.head_class_id)


@router.get("/students")
def export_students(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    rows = db.query(Student).filter(Student.class_id == cls.id,
                                    Student.deleted_at.is_(None)).order_by(
        Student.seat_no).all()
    wb = _make_wb()
    ws = wb.active
    ws.title = "学生名单"
    ws.append(["座号", "姓名", "性别", "内外宿", "是否寄读", "家长电话1", "家长电话2",
               "学生本人电话", "住址", "状态", "备注"])
    for s in rows:
        ws.append([s.seat_no, s.name, s.gender, s.boarding_status,
                   "是" if s.is_ji_du else "否", s.phone1, s.phone2, s.phone3,
                   s.address, s.status, s.note])
    buf = io.BytesIO()
    wb.save(buf)
    return _excel_response(buf, f"学生名单_{cls.name}.xlsx")


@router.get("/records")
def export_records(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    rows = db.query(Record).filter(Record.class_id == cls.id,
                                   Record.deleted_at.is_(None)).order_by(
        Record.record_date.desc()).all()
    stu_map = {s.id: s for s in db.query(Student).filter(Student.class_id == cls.id,
                                                          Student.deleted_at.is_(None)).all()}
    wb = _make_wb()
    ws = wb.active
    ws.title = "班级记录"
    ws.append(["日期", "座号", "姓名", "奖惩", "类别", "说明", "处理措施", "状态"])
    for r in rows:
        s = stu_map.get(r.student_id)
        ws.append([r.record_date, s.seat_no if s else "", s.name if s else "",
                   "奖励" if r.kind == "reward" else "惩罚",
                   r.category_name, r.detail, r.action, r.status])
    buf = io.BytesIO()
    wb.save(buf)
    return _excel_response(buf, f"班级记录_{cls.name}.xlsx")


@router.get("/exam/{eid}")
def export_exam(eid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    exam = db.get(Exam, eid)
    if not exam or exam.class_id != cls.id:
        raise HTTPException(404, "考试不存在")
    try:
        subjects = json.loads(exam.subjects)
    except Exception:
        subjects = []
    es_rows = db.query(ExamScore).filter(ExamScore.exam_id == eid).all()
    stu_map = {s.id: s for s in db.query(Student).filter(Student.class_id == cls.id).all()}
    wb = _make_wb()
    ws = wb.active
    ws.title = exam.name
    ws.append(["座号", "姓名", *subjects, "总分", "班排名", "级排名"])
    detail = []
    for es in es_rows:
        s = stu_map.get(es.student_id)
        if not s:
            continue
        try:
            scores = json.loads(es.scores)
        except Exception:
            scores = {}
        detail.append([s.seat_no, s.name, *[scores.get(sub, "") for sub in subjects],
                       es.total, es.class_rank, es.grade_rank])
    detail.sort(key=lambda x: x[4] if isinstance(x[4], int) else 9999)
    for row in detail:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return _excel_response(buf, f"{exam.name}_{cls.name}.xlsx")


@router.get("/report-card/{sid}")
def export_report_card(sid: int, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """个人成绩单（一页一学生）：基本信息 + 历次考试总分/排名 + 各科成绩 + 评语位"""
    cls = head_class_of(user, db)
    s = db.get(Student, sid)
    if not s or s.class_id != cls.id:
        raise HTTPException(404, "学生不存在")
    exams = db.query(Exam).filter(Exam.class_id == cls.id).order_by(Exam.id).all()
    scores = db.query(ExamScore).filter(ExamScore.student_id == sid).all()
    by_exam = {sc.exam_id: sc for sc in scores}

    wb = _make_wb()
    ws = wb.active
    ws.title = "成绩单"
    ws.merge_cells("A1:H1")
    ws["A1"] = f"{cls.name} 学生成绩单"
    ws["A1"].font = openpyxl_styles()
    ws.merge_cells("A2:H2")
    ws["A2"] = f"姓名：{s.name}    座号：{s.seat_no}    性别：{s.gender}    内外宿：{s.boarding_status}"
    ws.merge_cells("A3:H3")
    ws["A3"] = f"家长电话：{s.phone1 or s.phone2 or s.phone3}"

    # 历次考试总览
    ws.append([])
    ws.append(["考试名称", "考试日期", "总分", "班排名", "级排名"])
    for e in exams:
        sc = by_exam.get(e.id)
        ws.append([e.name, e.exam_date, sc.total if sc else "",
                   sc.class_rank if sc else "", sc.grade_rank if sc else ""])

    # 各科历次成绩
    subjects = []
    for e in exams:
        try:
            for sub in json.loads(e.subjects):
                if sub not in subjects:
                    subjects.append(sub)
        except Exception:
            pass
    if subjects:
        ws.append([])
        ws.append(["考试", *subjects, "总分"])
        for e in exams:
            sc = by_exam.get(e.id)
            if not sc:
                continue
            try:
                scj = json.loads(sc.scores)
            except Exception:
                scj = {}
            ws.append([e.name, *[scj.get(sub, "") for sub in subjects], sc.total])

    ws.append([])
    ws.append(["班主任评语："])
    ws.append([""])
    buf = io.BytesIO()
    wb.save(buf)
    return _excel_response(buf, f"成绩单_{s.name}.xlsx")


def openpyxl_styles():
    from openpyxl.styles import Font
    return Font(bold=True, size=14)


@router.get("/backup")
def backup_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """导出当前老师所属班级的全部数据（学生/记录/考试/成绩）为 JSON，供备份。"""
    cls = head_class_of(user, db)
    students = db.query(Student).filter(Student.class_id == cls.id,
                                        Student.deleted_at.is_(None)).all()
    records = db.query(Record).filter(Record.class_id == cls.id,
                                      Record.deleted_at.is_(None)).all()
    exams = db.query(Exam).filter(Exam.class_id == cls.id).all()
    exam_ids = [e.id for e in exams]
    scores = []
    if exam_ids:
        scores = db.query(ExamScore).filter(ExamScore.exam_id.in_(exam_ids)).all()

    def stu_dict(s):
        return {"seat_no": s.seat_no, "name": s.name, "gender": s.gender,
                "boarding_status": s.boarding_status, "is_ji_du": s.is_ji_du,
                "phone1": s.phone1, "phone2": s.phone2, "phone3": s.phone3,
                "address": s.address, "status": s.status, "note": s.note}

    def exam_dict(e):
        try:
            subjects = json.loads(e.subjects)
        except Exception:
            subjects = []
        return {"id": e.id, "name": e.name, "exam_date": e.exam_date, "subjects": subjects}

    # 学生 id 映射（便于成绩关联）
    stu_by_id = {s.id: s for s in students}

    def rec_dict(r):
        s = stu_by_id.get(r.student_id)
        return {"seat_no": s.seat_no if s else "", "name": s.name if s else "",
                "record_date": r.record_date, "kind": r.kind,
                "category_name": r.category_name, "detail": r.detail,
                "action": r.action, "status": r.status, "score": r.score}

    score_list = []
    for sc in scores:
        s = stu_by_id.get(sc.student_id)
        if not s:
            continue
        try:
            scores_json = json.loads(sc.scores)
        except Exception:
            scores_json = {}
        score_list.append({
            "exam_id": sc.exam_id, "seat_no": s.seat_no, "name": s.name,
            "scores": scores_json, "total": sc.total,
            "class_rank": sc.class_rank, "grade_rank": sc.grade_rank,
            "class_rank_no_jidu": sc.class_rank_no_jidu, "grade_rank_no_jidu": sc.grade_rank_no_jidu,
        })

    data = {
        "class": cls.name,
        "exported_at": datetime.now().isoformat(),
        "students": [stu_dict(s) for s in students],
        "records": [rec_dict(r) for r in records],
        "exams": [exam_dict(e) for e in exams],
        "scores": score_list,
    }
    content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    return Response(content=content, media_type="application/json",
                    headers={"Content-Disposition": _attachment_header(f"backup_{cls.name}.json")})


@router.post("/restore")
async def restore_backup(file: UploadFile = File(...), mode: str = Form("merge"),
                         modules: str = Form("[\"students\",\"records\",\"exams\"]"),
                         user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    """从 JSON 备份恢复本班数据。mode: overwrite（覆盖）/ merge（合并）。
    modules: JSON 数组，如 ["students","records","exams"]，可只恢复部分模块。"""
    cls = head_class_of(user, db)
    content = await file.read()
    try:
        data = json.loads(content.decode("utf-8"))
    except Exception:
        raise HTTPException(400, "备份文件解析失败，请上传本平台导出的 JSON 备份文件")
    try:
        mods = json.loads(modules)
    except Exception:
        mods = ["students", "records", "exams"]
    valid_mods = {"students", "records", "exams"}
    mods = [m for m in mods if m in valid_mods]
    if not mods:
        raise HTTPException(400, "请至少选择一个要恢复的模块")
    if mode not in ("overwrite", "merge"):
        mode = "merge"

    stu_list = data.get("students") or []
    rec_list = data.get("records") or []
    exam_list = data.get("exams") or []
    score_list = data.get("scores") or []

    # —— 学生 ——
    if "students" in mods and mode == "overwrite":
        # 覆盖：删除本班现有学生，及挂在学生名下的记录/成绩/座位表引用
        stu_ids = [s.id for s in db.query(Student).filter(Student.class_id == cls.id).all()]
        db.query(Record).filter(Record.class_id == cls.id).delete(synchronize_session=False)
        if stu_ids:
            db.query(ExamScore).filter(ExamScore.student_id.in_(stu_ids)).delete(synchronize_session=False)
        db.query(SeatLayout).filter(SeatLayout.class_id == cls.id).delete(synchronize_session=False)
        db.query(Student).filter(Student.class_id == cls.id).delete(synchronize_session=False)
        db.flush()

    seat_map = {}  # seat_no -> Student（现有 + 备份合并后的）
    for s in db.query(Student).filter(Student.class_id == cls.id).all():
        seat_map[str(s.seat_no)] = s
    if "students" in mods:
        for s in stu_list:
            seat_no = str(s.get("seat_no", ""))
            if not seat_no:
                continue
            if seat_no in seat_map:
                continue  # 合并模式：同座号保留现有；覆盖模式：备份里不该有重复，跳过
            stu = Student(class_id=cls.id, seat_no=seat_no, name=s.get("name", ""),
                          gender=s.get("gender", ""), boarding_status=s.get("boarding_status", ""),
                          is_ji_du=bool(s.get("is_ji_du")), phone1=s.get("phone1", ""),
                          phone2=s.get("phone2", ""), phone3=s.get("phone3", ""),
                          address=s.get("address", ""), status=s.get("status", "在读"),
                          note=s.get("note", ""))
            db.add(stu)
            db.flush()
            seat_map[seat_no] = stu

    # —— 记录 ——
    if "records" in mods and mode == "overwrite":
        db.query(Record).filter(Record.class_id == cls.id).delete(synchronize_session=False)
        db.flush()
    rec_cnt = 0
    if "records" in mods:
        for r in rec_list:
            stu = seat_map.get(str(r.get("seat_no", "")))
            if not stu:
                continue
            db.add(Record(class_id=cls.id, student_id=stu.id,
                          record_date=r.get("record_date", ""),
                          kind=r.get("kind", "punish"),
                          category_name=r.get("category_name", ""),
                          detail=r.get("detail", ""), action=r.get("action", ""),
                          status=r.get("status", "待处理"), score=r.get("score", 0),
                          created_by=user.id))
            rec_cnt += 1

    # —— 考试 + 成绩 ——
    exam_map = {}  # 备份里的旧 exam id -> 新 Exam
    if "exams" in mods and mode == "overwrite":
        eids = [e.id for e in db.query(Exam).filter(Exam.class_id == cls.id).all()]
        if eids:
            db.query(ExamScore).filter(ExamScore.exam_id.in_(eids)).delete(synchronize_session=False)
        db.query(Exam).filter(Exam.class_id == cls.id).delete(synchronize_session=False)
        db.flush()
    exam_cnt = 0
    if "exams" in mods:
        for e in exam_list:
            name = e.get("name", "")
            if not name:
                continue
            if mode == "merge":
                exist = db.query(Exam).filter(Exam.class_id == cls.id,
                                              Exam.name == name).first()
                if exist:
                    exam_map[e.get("id")] = exist
                    continue
            ex = Exam(class_id=cls.id, name=name,
                      exam_date=e.get("exam_date", ""),
                      subjects=json.dumps(e.get("subjects") or [], ensure_ascii=False),
                      created_by=user.id)
            db.add(ex)
            db.flush()
            exam_map[e.get("id")] = ex
            exam_cnt += 1
        score_cnt = 0
        for sc in score_list:
            ex = exam_map.get(sc.get("exam_id"))
            stu = seat_map.get(str(sc.get("seat_no", "")))
            if not ex or not stu:
                continue
            if mode == "merge":
                dup = db.query(ExamScore).filter(ExamScore.exam_id == ex.id,
                                                 ExamScore.student_id == stu.id).first()
                if dup:
                    continue
            db.add(ExamScore(exam_id=ex.id, student_id=stu.id, full_name=stu.name,
                             school_class=cls.name,
                             scores=json.dumps(sc.get("scores") or {}, ensure_ascii=False),
                             total=sc.get("total", 0),
                             class_rank=sc.get("class_rank"), grade_rank=sc.get("grade_rank"),
                             class_rank_no_jidu=sc.get("class_rank_no_jidu"),
                             grade_rank_no_jidu=sc.get("grade_rank_no_jidu")))
            score_cnt += 1
    else:
        score_cnt = 0

    db.commit()
    return {
        "ok": True,
        "restored": {
            "students": len(stu_list) if "students" in mods else 0,
            "records": rec_cnt,
            "exams": exam_cnt,
            "scores": score_cnt,
        },
    }


@router.get("/backup-all")
def backup_all_db(user: User = Depends(get_current_user)):
    """整个数据库文件下载（管理员）。"""
    from ..config import DATABASE_URL
    if not DATABASE_URL.startswith("sqlite"):
        raise HTTPException(400, "当前非 SQLite 数据库")
    path = DATABASE_URL.replace("sqlite:///", "")
    try:
        with open(path, "rb") as f:
            content = f.read()
    except FileNotFoundError:
        raise HTTPException(404, "数据库文件不存在")
    return Response(content=content, media_type="application/octet-stream",
                    headers={"Content-Disposition": _attachment_header("workbench_backup.db")})