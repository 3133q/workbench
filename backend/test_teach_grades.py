# -*- coding: utf-8 -*-
"""任课班成绩分析功能自测：造数据 → 导入 → 验证统计/对比 → 清理"""
import csv
import io
import json
import os
import sys

from fastapi.testclient import TestClient

sys.stdout.reconfigure(encoding="utf-8")
from app.config import ADMIN_PASSWORD
from app.main import app

c = TestClient(app)
PASS = []
FAIL = []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f"  {extra}" if extra and not cond else ""))

with c:
    # 1. 注册测试老师
    r = c.post("/api/auth/register", json={"username": "teachtest", "password": "test12345", "display_name": "测试老师"})
    check("注册测试老师", r.status_code == 200, r.text)
    r = c.post("/api/auth/login", json={"username": "teachtest", "password": "test12345"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}

    # 2. 设置班主任班 测试1班 + 任课班 测试2班(数学)
    r = c.put("/api/me/classes", headers=h, json={
        "head_class_name": "测试1班",
        "teach_classes": [{"name": "测试2班", "subject": "数学"}],
    })
    me = r.json()
    check("班级设置带科目", me["teach_classes"][0]["subject"] == "数学", str(me))
    teach_cid = me["teach_classes"][0]["id"]
    head_cid = me["head_class"]["id"]

    # 2.5 班主任班先有学生名单（成绩导入按姓名关联）
    from app.database import SessionLocal
    from app import models
    db = SessionLocal()
    for seat, name in [("1", "张三"), ("2", "李四")]:
        db.add(models.Student(class_id=head_cid, seat_no=seat, name=name))
    db.commit(); db.close()

    # 3. 造全年级成绩 CSV（含班级列）：测试1班2人 + 测试2班2人 + 测试3班1人
    csv_text = "\n".join([
        "班级,座号,姓名,语文,数学,总分",
        "测试1班,1,张三,80,90,170",
        "测试1班,2,李四,70,60,130",
        "测试2班,1,王五,85,95,180",
        "测试2班,2,赵六,60,55,115",
        "测试3班,1,孙七,90,88,178",
    ])
    def upload(mapping, exam_name, class_id=0):
        files = {"file": ("g.csv", io.BytesIO(csv_text.encode("utf-8-sig")), "text/csv")}
        data = {"sheet_index": "0", "mapping": json.dumps(mapping),
                "exam_name": exam_name, "exam_date": "2026-01-10", "class_id": str(class_id)}
        return c.post("/api/grades/import", headers=h, files=files, data=data)

    mapping = {"0": "class_", "1": "seat_no", "2": "name", "3": "subject:语文", "4": "subject:数学", "5": "total"}

    # 4. 班主任班模式导入
    r = upload(mapping, "月考")
    check("班主任班导入", r.status_code == 200 and r.json()["class_students"] == 2, r.text)
    head_exam = r.json()["exam_id"]

    # 5. 任课班模式导入（同一文件，应只留测试2班 2 行）
    r = upload({"0": "class_", "2": "name", "4": "subject:数学"}, "月考", class_id=teach_cid)
    check("任课班导入只留该班行", r.status_code == 200 and r.json()["class_students"] == 2, r.text)
    teach_exam = r.json()["exam_id"]

    # 6. 任课班考试详情：应聚焦数学，2 人
    r = c.get(f"/api/grades/exam/{teach_exam}?class_id={teach_cid}", headers=h)
    d = r.json()
    check("任课班详情聚焦单科", d["subjects"] == ["数学"] and d["student_count"] == 2, str(d.get("subjects")))
    check("任课班数学均分", d["summary"]["subject_avg"]["数学"] == 75.0, str(d["summary"]))
    detail_names = sorted(x["name"] for x in d["detail"])
    check("任课班明细为该班学生", detail_names == ["王五", "赵六"], str(detail_names))
    ranks = sorted(x["class_rank"] for x in d["detail"])
    check("任课班班排已计算", ranks == [1, 2], str(ranks))

    # 7. 考试列表隔离：班主任视角只见自己导入的
    r = c.get("/api/grades/exams", headers=h)
    check("班主任班列表只有自己考试", [e["id"] for e in r.json()] == [head_exam], r.text)
    r = c.get(f"/api/grades/exams?class_id={teach_cid}", headers=h)
    check("任课班列表只有自己考试", [e["id"] for e in r.json()] == [teach_exam], r.text)

    # 8. teach-compare：月考配对，双方数学均分
    r = c.get(f"/api/grades/teach-compare?class_id={teach_cid}", headers=h)
    tc = r.json()
    check("对比配对成功", len(tc["pairs"]) == 1, r.text)
    p = tc["pairs"][0]
    check("对比数值正确", p["head"]["avg"] == 75.0 and p["teach"]["avg"] == 75.0, str(p))

    # 9. 再导一场期中考，验证多考试配对与无配对情况
    csv_text2 = csv_text.replace("月考", "期中")
    files = {"file": ("g2.csv", io.BytesIO(csv_text2.replace("90,170", "92,172").encode("utf-8-sig")), "text/csv")}
    data = {"sheet_index": "0", "mapping": json.dumps(mapping), "exam_name": "期中", "exam_date": "2026-02-10", "class_id": "0"}
    r = c.post("/api/grades/import", headers=h, files=files, data=data)
    check("班主任班第二场导入", r.status_code == 200, r.text)
    r = c.get(f"/api/grades/teach-compare?class_id={teach_cid}", headers=h)
    pairs = r.json()["pairs"]
    check("期中只有班主任班有数据", len(pairs) == 2 and pairs[1]["teach"] is None, str(pairs))

    # 10. 任课班跨考试对比
    r = c.get(f"/api/grades/compare?class_id={teach_cid}&eids={teach_exam}", headers=h)
    check("任课班compare", r.status_code == 200 and len(r.json()["rows"]) == 2, r.text)

    # 11. 纯任课老师（无班主任班）也能用任课班模式
    c.post("/api/auth/register", json={"username": "pureteach", "password": "test12345", "display_name": "纯任课"})
    r = c.post("/api/auth/login", json={"username": "pureteach", "password": "test12345"})
    h2 = {"Authorization": f"Bearer {r.json()['token']}"}
    r = c.put("/api/me/classes", headers=h2, json={"head_class_name": "", "teach_classes": [{"name": "测试2班", "subject": "英语"}]})
    check("纯任课设置", r.status_code == 200, r.text)
    r = c.get(f"/api/grades/exams?class_id={teach_cid}", headers=h2)
    check("纯任课看同班考试列表为空(各见各导入)", r.status_code == 200 and r.json() == [], r.text)

    # 12. 越权：其他老师不能访问我的任课班？（纯任课在测试2班有权，换测试1班无权）
    r = c.get("/api/grades/exams?class_id=1", headers=h2)
    check("越权访问拒绝", r.status_code == 403, r.text)

    # 清理：删除测试考试/用户/班级
    admin = c.post("/api/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD}).json()
    ha = {"Authorization": f"Bearer {admin['token']}"}
    for eid in [head_exam, teach_exam]:
        c.post(f"/api/grades/exams/{eid}/delete", headers=h,
               params={"class_id": teach_cid if eid == teach_exam else 0})
    # 删除第三场期中
    exams = c.get("/api/grades/exams", headers=h).json()
    for e in exams:
        c.post(f"/api/grades/exams/{e['id']}/delete", headers=h)
    from app.database import SessionLocal
    from app import models
    db = SessionLocal()
    db.query(models.Student).filter(models.Student.class_id == head_cid,
                                    models.Student.name.in_(["张三", "李四"])).delete()
    for un in ["teachtest", "pureteach"]:
        u = db.query(models.User).filter(models.User.username == un).first()
        if u:
            db.query(models.Session).filter(models.Session.user_id == u.id).delete()
            db.execute(models.teacher_classes.delete().where(models.teacher_classes.c.user_id == u.id))
            db.delete(u)
    for cn in ["测试1班", "测试2班", "测试3班"]:
        cl = db.query(models.Class).filter(models.Class.name == cn).first()
        if cl:
            db.delete(cl)
    db.commit(); db.close()
    print("已清理测试数据")

print(f"\n结果: {len(PASS)} 通过, {len(FAIL)} 失败")
if FAIL:
    sys.exit(1)
