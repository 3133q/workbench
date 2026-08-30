import json
import os
import tempfile
import unicodedata
from collections import defaultdict
from statistics import mean

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import importer
from ..database import get_db
from ..deps import get_current_user
from ..models import Class, Exam, ExamScore, Student, User, teacher_classes

router = APIRouter(prefix="/api/grades", tags=["grades"])

ALLOWED_EXT = (".xlsx", ".xls", ".csv")


def head_class_of(user, db):
    if not user.head_class_id:
        return None
    return db.get(Class, user.head_class_id)


def teach_entry_of(user, db, class_id):
    """返回该用户在指定任课班的关联行（含 subject），不存在返回 None。"""
    return db.execute(teacher_classes.select().where(
        teacher_classes.c.user_id == user.id,
        teacher_classes.c.class_id == class_id)).first()


def resolve_class(user, db, class_id):
    """解析成绩操作的目标班级。
    class_id 为空 → 班主任班；否则校验为本人班主任班或任课班。
    返回 (Class, mode('head'/'teach'), subject)。"""
    if not class_id:
        cls = head_class_of(user, db)
        if cls is None:
            raise HTTPException(400, "请先在「班级设置」里设置班主任班级")
        return cls, "head", ""
    class_id = int(class_id)
    if user.head_class_id and class_id == user.head_class_id:
        return db.get(Class, class_id), "head", ""
    row = teach_entry_of(user, db, class_id)
    if not row:
        raise HTTPException(403, "无权访问该班级成绩")
    cls = db.get(Class, class_id)
    if not cls:
        raise HTTPException(404, "班级不存在")
    return cls, "teach", getattr(row, "subject", "") or ""


def _norm_name(name):
    return unicodedata.normalize("NFKC", name or "").strip().lower()


def parse_scores_cell(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
        return round(f, 2)
    except (ValueError, TypeError):
        return None


@router.get("/subjects")
def known_subjects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """数据库里出现过的科目，供识别参考"""
    subs = set()
    for es in db.query(ExamScore).all():
        try:
            subs.update(json.loads(es.scores).keys())
        except Exception:
            pass
    return sorted(subs)


@router.post("/preview")
async def grade_preview(file: UploadFile = File(...), sheet_index: int = Form(0),
                        class_id: int = Form(0),
                        user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resolve_class(user, db, class_id)
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, "只支持 xlsx / xls / csv 文件")
    fd, path = tempfile.mkstemp(suffix=ext)
    try:
        os.close(fd)
        with open(path, "wb") as f:
            f.write(file.file.read())
        # 只读少量行做识别，不上传全文
        names, idx, rows = importer.read_rows(path, sheet_index)
        header_idx = importer.guess_header(rows)
        if header_idx is None:
            raise HTTPException(400, "没识别到表头（姓名/座号等），请检查文件内容")
        header = [importer.cell_str(c) for c in rows[header_idx]]
        sample = rows[header_idx + 1:header_idx + 12]
        # 列类型推断
        columns = []
        for ci, h in enumerate(header):
            vals = [parse_scores_cell(r[ci]) for r in sample if ci < len(r)]
            scores = [v for v in vals if v is not None]
            fields = _classify_column(h, ci, sample)
            columns.append({"index": ci, "label": h, "fields": fields, "score_ratio": len(scores) / max(len(vals), 1)})
        return {"sheets": names, "sheet_index": idx, "sheet_name": names[idx],
                "header": header, "columns": columns,
                "row_count": _count_real_rows(rows, header_idx)}
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _classify_column(h, ci, sample):
    """返回候选字段标签列表，前端下拉选。优先判断是否是科目/姓名/座号/班级/总分"""
    fields = []
    lowered = h
    # 明确关键字。注意：排名/名次必须排在“班级”之前，否则“班级排名”会被误认成班级列
    if any(k in lowered for k in ["姓名", "名字"]):
        fields = ["name"]
    elif any(k in lowered for k in ["座号", "学号", "考号"]):
        fields = ["seat_no"]
    elif any(k in lowered for k in ["排名", "名次"]):
        fields = ["sensor"]  # 不导入排名，系统自己算
    elif lowered == "班级" or lowered == "班别":
        fields = ["class_"]
    elif any(k in lowered for k in ["总分", "合计", "总成绩"]):
        fields = ["total"]
    else:
        # 可能是科目（语文/数学/...）——看样例是否多为数字，科目名取列头
        numeric = sum(1 for r in sample if ci < len(r) and parse_scores_cell(r[ci]) is not None)
        if numeric >= max(2, len(sample) * 0.5) and h:
            fields = [f"subject:{h}"]  # 带真实科目名，避免前端拿不到列名
        else:
            fields = []  # 未知列，默认当科目候选或忽略
    return fields


def _count_real_rows(rows, header_idx):
    return sum(1 for i in range(header_idx + 1, len(rows)) if any(
        importer.cell_str(c) for c in rows[i]))


@router.post("/import")
async def grade_import(file: UploadFile = File(...), sheet_index: int = Form(0),
                       mapping: str = Form("{}"), exam_name: str = Form(""),
                       exam_date: str = Form(""), class_id: int = Form(0),
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """确认导入成绩。班主任班模式：全量入库（含其他班），本班学生关联 student_id，其他班仅存
       full_name/school_class 用于算真实级排。任课班模式：只保留目标班行，学生不关联名单
       （无 student_id），班排按班级名匹配计算。"""
    cls, mode, teach_subject = resolve_class(user, db, class_id)
    if not exam_name.strip():
        raise HTTPException(400, "请填写考试名称（如 2026年1月期末）")
    mapping_obj = json.loads(mapping or "{}")

    ext = os.path.splitext(file.filename or "")[1].lower()
    fd, path = tempfile.mkstemp(suffix=ext)
    try:
        os.close(fd)
        with open(path, "wb") as f:
            f.write(file.file.read())
        try:
            names, idx, rows = importer.read_rows(path, sheet_index)
        except Exception:
            raise HTTPException(400, "文件解析失败，请检查是否为 Excel/CSV")
        header_idx = importer.guess_header(rows)
        if header_idx is None:
            raise HTTPException(400, "没识别到表头，请检查文件内容")

        # 组织列字段：{col_index: (类型, 科目名)}
        col_meta = {}
        for k, v in mapping_obj.items():
            k = int(k)
            if not v:
                continue
            if v == "name":
                col_meta[k] = ("name", "")
            elif v == "seat_no":
                col_meta[k] = ("seat_no", "")
            elif v == "total":
                col_meta[k] = ("total", "")
            elif v == "class_":
                col_meta[k] = ("class_", "")
            elif v == "sensor":
                col_meta[k] = ("sensor", "")
            elif v.startswith("subject:"):
                col_meta[k] = ("subject", v.split(":", 1)[1])
            else:
                col_meta[k] = ("subject", v)

        has_class = any(v == "class_" for v in mapping_obj.values())
        # 所有本班学生：姓名 -> Student，用于关联本班（任课班无名单，不关联）
        class_students = {}
        if mode == "head":
            class_students = {s.name: s for s in db.query(Student).filter(Student.class_id == cls.id).all()}

        subjects = []
        rows_data = []  # 班主任班：全量（含其他班）；任课班：仅目标班行
        for i in range(header_idx + 1, len(rows)):
            r = rows[i]
            name = seat = school_class = ""
            total = None
            scores = {}
            for ci, (tp, subj) in col_meta.items():
                val = r[ci] if ci < len(r) else None
                if tp == "name":
                    name = importer.cell_str(val)
                elif tp == "seat_no":
                    seat = importer.cell_str(val)
                elif tp == "total":
                    total = parse_scores_cell(val)
                elif tp == "class_":
                    school_class = importer.cell_str(val)
                elif tp == "subject":
                    sc = parse_scores_cell(val)
                    if sc is not None:
                        scores[subj] = sc
                        if subj not in subjects:
                            subjects.append(subj)
            if not name:
                continue
            if mode == "teach":
                # 任课班：有班级列则只保留目标班行；无班级列则全部行视为该班
                if has_class and not (school_class and importer.class_matches(school_class, cls.name)):
                    continue
                if total is None and scores:
                    total = round(sum(scores.values()), 2)
                rows_data.append({"student_id": None, "name": name, "seat": seat,
                                  "school_class": school_class or cls.name,
                                  "scores": scores, "total": total})
                continue
            # 判断是否本班：按班级列匹配，若无班级列则按姓名在学生表里找本班同名
            is_class = False
            if has_class:
                is_class = bool(school_class) and importer.class_matches(school_class, cls.name)
            else:
                is_class = name in class_students
            sid = class_students.get(name).id if (is_class and name in class_students) else None
            rows_data.append({"student_id": sid, "name": name, "seat": seat,
                              "school_class": school_class, "scores": scores, "total": total})

        class_count = len(rows_data) if mode == "teach" else sum(1 for d in rows_data if d["student_id"])
        if class_count == 0:
            if has_class:
                samples = []
                for i in range(header_idx + 1, len(rows)):
                    r = rows[i]
                    for ci, (tp, _s) in col_meta.items():
                        if tp == "class_" and ci < len(r):
                            v = importer.cell_str(r[ci])
                            if v and v not in samples:
                                samples.append(v)
                    if len(samples) >= 5:
                        break
                raise HTTPException(
                    400,
                    f"选择了「筛选本班（班级列）」，但班级列的值（如：{'、'.join(samples) or '空'}）与目标班级「{cls.name}」不匹配，"
                    "因此没有识别到该班学生。请检查：1) 是否把正确的班级列选为「筛选本班」；"
                    "2) 若这份文件只含该班成绩，请把班级列改回「(忽略)」。")
            if mode == "head":
                raise HTTPException(400, "这份文件里没有匹配到本班学生，请检查姓名或班级列（若导入单班成绩，请勿选择「筛选本班」）")
            raise HTTPException(400, "这份文件里没有识别到有效成绩行，请检查列映射")

        exam = Exam(class_id=cls.id, name=exam_name.strip(), exam_date=exam_date,
                    subjects=json.dumps(subjects), created_by=user.id)
        db.add(exam)
        db.flush()

        for rd in rows_data:
            db.add(ExamScore(exam_id=exam.id, student_id=rd["student_id"],
                             full_name=rd["name"], school_class=rd["school_class"],
                             scores=json.dumps(rd["scores"]), total=rd["total"]))
        db.commit()

        recompute_exam_ranks(db, exam.id, class_name=cls.name if mode == "teach" else None)
        return {"exam_id": exam.id, "imported": len(rows_data),
                "class_students": class_count, "subjects": subjects, "mode": mode}
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _rank_all(items):
    """items: [(key, total)]。返回 {key: rank}，同分同名次。"""
    srt = sorted(items, key=lambda x: x[1] if x[1] is not None else -1, reverse=True)
    ranks = {}
    last_total, last_rank = None, 1
    for pos, (key, total) in enumerate(srt, 1):
        if last_total is not None and total == last_total:
            r = last_rank
        else:
            r = pos
        ranks[key] = r
        last_total, last_rank = total, r
    return ranks


def recompute_exam_ranks(db: Session, exam_id: int, class_name: str = None):
    """级排 = 本考试全部考生（全年级池）中的排名；班排 = 仅本班学生中的排名。
    class_name 传入时（任课班，无学生名单）：班排按 school_class 模糊匹配圈人。"""
    es_rows = db.query(ExamScore).filter(ExamScore.exam_id == exam_id).all()
    exam = db.get(Exam, exam_id)
    if not exam:
        return

    # 级排（全部考生，按是否有总分参与）
    grade_items = [(e.id, e.total) for e in es_rows if e.total is not None]
    grade_map = _rank_all(grade_items)

    if class_name:
        rows_in_class = [e for e in es_rows
                         if e.school_class and importer.class_matches(e.school_class, class_name)]
        class_items = [(e.id, e.total) for e in rows_in_class if e.total is not None]
        class_map = _rank_all(class_items)
        no_jidu_map = class_map  # 任课班无寄读概念
    else:
        class_id = exam.class_id
        class_ids = {s.id for s in db.query(Student).filter(Student.class_id == class_id).all()}
        # 班排
        rows_in_class = [e for e in es_rows if e.student_id in class_ids]
        class_items = [(e.id, e.total) for e in rows_in_class if e.total is not None]
        class_map = _rank_all(class_items)
        # 不含寄读班排
        jidu_ids = {s.id for s in db.query(Student).filter(Student.class_id == class_id,
                                                            Student.is_ji_du == True).all()}
        rows_no_jidu = [e for e in rows_in_class if e.student_id not in jidu_ids]
        no_jidu_items = [(e.id, e.total) for e in rows_no_jidu if e.total is not None]
        no_jidu_map = _rank_all(no_jidu_items)

    for e in es_rows:
        e.grade_rank = grade_map.get(e.id)
        e.class_rank = class_map.get(e.id)
        e.class_rank_no_jidu = no_jidu_map.get(e.id)
    db.commit()

@router.get("/exams")
def exam_list(class_id: int = 0, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    cls, mode, _subject = resolve_class(user, db, class_id)
    exams = (db.query(Exam)
             .filter(Exam.class_id == cls.id, Exam.created_by == user.id)
             .order_by(Exam.exam_date, Exam.id).all())
    out = []
    for e in exams:
        try:
            subjects = json.loads(e.subjects)
        except Exception:
            subjects = []
        cnt = db.query(ExamScore).filter(ExamScore.exam_id == e.id).count()
        out.append({"id": e.id, "name": e.name, "exam_date": e.exam_date,
                    "subjects": subjects, "student_count": cnt})
    return out


def _get_owned_exam(db, user, eid, cls):
    e = db.get(Exam, eid)
    if not e or e.class_id != cls.id or e.created_by != user.id:
        raise HTTPException(404, "考试不存在")
    return e


@router.post("/exams/{eid}/delete")
def delete_exam(eid: int, class_id: int = 0, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    cls, _mode, _subject = resolve_class(user, db, class_id)
    e = _get_owned_exam(db, user, eid, cls)
    db.query(ExamScore).filter(ExamScore.exam_id == eid).delete()
    db.delete(e)
    db.commit()
    return {"ok": True}


@router.get("/exam/{eid}")
def exam_detail(eid: int, class_id: int = 0, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    cls, mode, teach_subject = resolve_class(user, db, class_id)
    e = _get_owned_exam(db, user, eid, cls)
    try:
        subjects = json.loads(e.subjects)
    except Exception:
        subjects = []
    es_rows = db.query(ExamScore).filter(ExamScore.exam_id == eid).all()

    detail = []
    if mode == "head":
        stu_map = {s.id: s for s in db.query(Student).filter(Student.class_id == cls.id).all()}
        class_es = []
        for es in es_rows:
            s = stu_map.get(es.student_id)
            if not s:
                continue
            class_es.append(es)
            try:
                scores = json.loads(es.scores)
            except Exception:
                scores = {}
            detail.append({
                "student_id": s.id, "seat_no": s.seat_no, "name": s.name,
                "scores": scores, "total": es.total,
                "class_rank": es.class_rank, "grade_rank": es.grade_rank,
                "class_rank_no_jidu": es.class_rank_no_jidu,
                "is_ji_du": s.is_ji_du,
            })
        focus = subjects
    else:
        # 任课班：无学生名单，明细从成绩行构建；统计聚焦所教科目
        class_es = [es for es in es_rows
                    if es.school_class and importer.class_matches(es.school_class, cls.name)]
        if not class_es:
            class_es = list(es_rows)
        for es in class_es:
            try:
                scores = json.loads(es.scores)
            except Exception:
                scores = {}
            detail.append({
                "student_id": None, "seat_no": "", "name": es.full_name,
                "scores": scores, "total": es.total,
                "class_rank": es.class_rank, "grade_rank": es.grade_rank,
                "class_rank_no_jidu": es.class_rank_no_jidu,
                "is_ji_du": False,
            })
        focus = [teach_subject] if (teach_subject and teach_subject in subjects) else subjects

    totals = []
    sub_scores = {s: [] for s in focus}
    for es in class_es:
        try:
            scores = json.loads(es.scores)
        except Exception:
            scores = {}
        totals.append(es.total if es.total is not None else 0)
        for sub in focus:
            if sub in scores:
                sub_scores[sub].append(scores[sub])

    # 年段(全校池)统计：同一考试里所有考生（含其他班），用于横向对比本班水平
    grade_sub = {s: [] for s in focus}
    grade_totals = []
    for es in es_rows:
        try:
            sc = json.loads(es.scores)
        except Exception:
            sc = {}
        if es.total is not None:
            grade_totals.append(es.total)
        for sub in focus:
            if sub in sc:
                grade_sub[sub].append(sc[sub])

    avg_total = round(mean(totals), 2) if totals else 0
    def _avg(v):
        return round(mean(v), 2) if v else 0
    def _pass(v):
        return round(sum(1 for x in v if x >= 60) / len(v) * 100, 1) if v else 0
    return {
        "id": e.id, "name": e.name, "exam_date": e.exam_date, "subjects": focus,
        "mode": mode, "teach_subject": teach_subject if mode == "teach" else "",
        "student_count": len(detail),
        "has_grade_pool": len(grade_totals) > len(totals),
        "summary": {
            "avg_total": avg_total,
            "max_total": max(totals) if totals else 0,
            "min_total": min(totals) if totals else 0,
            "pass_rate": round(sum(1 for t in totals if t >= 60) / len(totals) * 100, 1) if totals else 0,
            "subject_avg": {s: _avg(v) for s, v in sub_scores.items()},
            "subject_pass": {s: _pass(v) for s, v in sub_scores.items()},
            "rank_distribution": _rank_dist(totals),
        },
        "grade": {
            "count": len(grade_totals),
            "avg_total": _avg(grade_totals),
            "pass_rate": _pass(grade_totals),
            "subject_avg": {s: _avg(v) for s, v in grade_sub.items()},
            "subject_pass": {s: _pass(v) for s, v in grade_sub.items()},
        },
        "detail": sorted(detail, key=lambda d: d["class_rank"] if d["class_rank"] else 9999),
    }


def _rank_dist(totals):
    counts = {"前10": 0, "前20": 0, "前50": 0, "前100": 0, "其他": 0}
    if not totals:
        return counts
    # 简化为分数段分布（按满分100每科约估），此处按总分占比大致切分
    full = 1
    # 不精确，改为基于升序排名：取本班名次分布
    return counts


@router.get("/student/{sid}")
def student_grade_series(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cls = head_class_of(user, db)
    s = db.get(Student, sid)
    if not s or s.class_id != cls.id:
        raise HTTPException(404, "学生不存在")
    exams = db.query(Exam).filter(Exam.class_id == cls.id).order_by(Exam.exam_date, Exam.id).all()
    class_students = db.query(Student).filter(Student.class_id == cls.id).all()
    class_ids = {st.id: st for st in class_students}

    # 预取所有本班学生在每场考试的成绩，避免 N+1
    all_es = {}  # exam_id -> list[ExamScore]
    for e in exams:
        all_es[e.id] = db.query(ExamScore).filter(ExamScore.exam_id == e.id).all()

    series = []
    sub_rank_acc = defaultdict(lambda: defaultdict(list))  # subject -> exam_id -> [scores of each subject]? 改用下
    # 先建逐考试各科分数表（仅本班），用于算名次
    sub_scores_per_exam = {}  # exam_id -> subject -> {student_id: score}
    for eid, es_rows in all_es.items():
        table = {}
        for es in es_rows:
            if es.student_id not in class_ids:
                continue
            try:
                sc = json.loads(es.scores)
            except Exception:
                sc = {}
            for k, v in sc.items():
                table.setdefault(k, {})[es.student_id] = v
        sub_scores_per_exam[eid] = table

    for e in exams:
        es = next((x for x in all_es[e.id] if x.student_id == sid), None)
        if not es:
            continue
        try:
            scores = json.loads(es.scores)
        except Exception:
            scores = {}
        # 各科班内名次：分数倒序，同分同名次
        sub_ranks = {}
        table = sub_scores_per_exam[e.id]
        for sub, m in (table.items() if table else []):
            if sub not in scores:
                continue
            self_score = scores[sub]
            better = sum(1 for other in m.values() if other is not None and other > self_score)
            sub_ranks[sub] = better + 1
        series.append({
            "exam_id": e.id, "exam_name": e.name, "exam_date": e.exam_date,
            "total": es.total, "class_rank": es.class_rank, "grade_rank": es.grade_rank,
            "class_rank_no_jidu": es.class_rank_no_jidu, "scores": scores, "sub_ranks": sub_ranks,
        })
    # 优劣势科判定：该科班内名次 vs 总分班内名次，跨考试平均
    strengths, weaknesses = _judge_subjects(sid, series)
    return {"student": {"id": s.id, "seat_no": s.seat_no, "name": s.name},
            "series": series, "strengths": strengths, "weaknesses": weaknesses}


def _judge_subjects(sid, series):
    """按名次判定优缺点：某科班内名次 vs 总分班内名次，跨考试取平均。
    优点：不受试卷难易影响，与排名一致。名次越小越好。"""
    diff_sum = defaultdict(int)
    cnt = defaultdict(int)
    for item in series:
        cr = item.get("class_rank")
        sub_ranks = item.get("sub_ranks") or {}
        if not cr or not sub_ranks:
            continue
        for sub, sr in sub_ranks.items():
            # 总分名次 - 该科名次：正数=该科排位优于总分排位 => 优势科
            diff_sum[sub] += (cr - sr)
            cnt[sub] += 1
    strengths, weaknesses = [], []
    for sub, n in cnt.items():
        avg_diff = diff_sum[sub] / n
        if avg_diff >= 2:  # 平均每科比总分名次好2名以上
            strengths.append(sub)
        elif avg_diff <= -2:
            weaknesses.append(sub)
    return strengths, weaknesses


@router.get("/compare")
def cross_exam_compare(eids: str = "", class_id: int = 0,
                       user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """班级跨考试对比：选定多场考试，返回班级学生历次总分/班排/级排矩阵 + 各科均分走势。"""
    cls, mode, _subject = resolve_class(user, db, class_id)
    try:
        ids = [int(x) for x in eids.split(",") if x.strip()]
    except Exception:
        raise HTTPException(400, "考试参数错误")
    if not ids:
        raise HTTPException(400, "请选择考试")

    exams = (db.query(Exam)
             .filter(Exam.class_id == cls.id, Exam.created_by == user.id, Exam.id.in_(ids))
             .order_by(Exam.exam_date, Exam.id).all())
    if not exams:
        raise HTTPException(404, "考试不存在")
    eid_list = [e.id for e in exams]

    es_by_exam = {}
    for eid in eid_list:
        es_by_exam[eid] = db.query(ExamScore).filter(ExamScore.exam_id == eid).all()

    # 每场考试的科目并集
    all_subs = []
    for e in exams:
        try:
            for s in json.loads(e.subjects):
                if s not in all_subs:
                    all_subs.append(s)
        except Exception:
            pass

    # 学生矩阵：班主任班按名单为行；任课班无名单，按成绩行姓名并集为行
    rows = []
    if mode == "head":
        class_students = {s.id: s for s in db.query(Student).filter(Student.class_id == cls.id).all()}
        for sid, s in class_students.items():
            entry = {"student_id": sid, "seat_no": s.seat_no, "name": s.name, "exams": []}
            for e in exams:
                es = next((x for x in es_by_exam[e.id] if x.student_id == sid), None)
                entry["exams"].append({
                    "exam_id": e.id, "total": es.total if es else None,
                    "class_rank": es.class_rank if es else None,
                    "grade_rank": es.grade_rank if es else None,
                })
            rows.append(entry)
        rows.sort(key=lambda r: r["seat_no"])
    else:
        by_name = {}
        for e in exams:
            for x in es_by_exam[e.id]:
                if x.school_class and not importer.class_matches(x.school_class, cls.name):
                    continue
                if x.full_name not in by_name:
                    by_name[x.full_name] = {"student_id": None, "seat_no": "",
                                            "name": x.full_name, "exams": []}
        rows = list(by_name.values())
        for entry in rows:
            for e in exams:
                es = next((x for x in es_by_exam[e.id] if x.full_name == entry["name"]), None)
                entry["exams"].append({
                    "exam_id": e.id, "total": es.total if es else None,
                    "class_rank": es.class_rank if es else None,
                    "grade_rank": es.grade_rank if es else None,
                })
        rows.sort(key=lambda r: r["name"])

    # 各科均分走势
    subject_trend = {s: [] for s in all_subs}
    for e in exams:
        es_rows = [x for x in es_by_exam[e.id]]
        for sub in all_subs:
            vals = []
            for x in es_rows:
                try:
                    sc = json.loads(x.scores)
                except Exception:
                    sc = {}
                if sub in sc:
                    vals.append(sc[sub])
            subject_trend[sub].append(round(mean(vals), 2) if vals else None)

    return {
        "exams": [{"id": e.id, "name": e.name, "exam_date": e.exam_date} for e in exams],
        "rows": rows,
        "subjects": all_subs,
        "subject_trend": subject_trend,
    }


def _subject_stats(es_rows, subject):
    """某科目一组分数：均分/最高/最低/及格率/人数。无数据返回 None。"""
    vals = []
    for es in es_rows:
        try:
            sc = json.loads(es.scores)
        except Exception:
            sc = {}
        if subject in sc and isinstance(sc[subject], (int, float)):
            vals.append(sc[subject])
    if not vals:
        return None
    return {"avg": round(mean(vals), 2), "max": max(vals), "min": min(vals),
            "pass_rate": round(sum(1 for v in vals if v >= 60) / len(vals) * 100, 1),
            "count": len(vals)}


def _class_rows_of(es_rows, cls_name):
    """任课班考试的班级行：按班级名匹配；匹配不到时视为整份都是该班。"""
    rows = [es for es in es_rows
            if es.school_class and importer.class_matches(es.school_class, cls_name)]
    return rows if rows else list(es_rows)


@router.get("/teach-compare")
def teach_class_compare(class_id: int, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    """班主任班 vs 任课班：老师所教科目按考试名配对，返回双方均分/及格率序列。"""
    cls, mode, teach_subject = resolve_class(user, db, class_id)
    if mode != "teach":
        raise HTTPException(400, "请选择任课班级")
    if not teach_subject:
        raise HTTPException(400, "请先在「班级设置」里为这个任课班设置所教科目")
    head = head_class_of(user, db)
    if head is None:
        raise HTTPException(400, "与班主任班对比需要先设置班主任班级")

    head_exams = (db.query(Exam)
                  .filter(Exam.class_id == head.id, Exam.created_by == user.id)
                  .order_by(Exam.exam_date, Exam.id).all())
    teach_exams = (db.query(Exam)
                   .filter(Exam.class_id == cls.id, Exam.created_by == user.id)
                   .order_by(Exam.exam_date, Exam.id).all())
    teach_by_key = {}
    for e in teach_exams:
        teach_by_key.setdefault(_norm_name(e.name), e)

    pairs = []
    for he in head_exams:
        try:
            if teach_subject not in json.loads(he.subjects):
                continue  # 班主任班这场考试没考这一科
        except Exception:
            continue
        te = teach_by_key.get(_norm_name(he.name))
        h_rows = [es for es in db.query(ExamScore).filter(ExamScore.exam_id == he.id).all()
                  if es.student_id is not None]
        h_stats = _subject_stats(h_rows, teach_subject)
        t_stats = None
        if te:
            t_rows = _class_rows_of(db.query(ExamScore).filter(ExamScore.exam_id == te.id).all(), cls.name)
            t_stats = _subject_stats(t_rows, teach_subject)
        if h_stats or t_stats:
            pairs.append({"name": he.name, "exam_date": he.exam_date,
                          "head": h_stats, "teach": t_stats})
    return {"subject": teach_subject, "head_class": head.name, "teach_class": cls.name,
            "pairs": pairs}