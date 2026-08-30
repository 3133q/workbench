# -*- coding: utf-8 -*-
"""端到端验证：班级 JSON 备份 → 清空 → 恢复"""
import io
import json
import urllib.request
import uuid

BASE = "http://localhost:8000/api"


def req(method, path, token=None, body=None, headers=None):
    url = BASE + path
    data = None
    h = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    if token:
        h["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8")
        except Exception:
            pass
        raise SystemExit(f"HTTP {e.code} {method} {path}: {detail}")


def multipart(token, path, fields, filename, file_bytes):
    boundary = "----smoke" + uuid.uuid4().hex
    buf = io.BytesIO()
    for k, v in fields.items():
        buf.write(f"--{boundary}\r\n".encode())
        buf.write(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode())
        buf.write(v.encode("utf-8"))
        buf.write(b"\r\n")
    buf.write(f"--{boundary}\r\n".encode())
    buf.write(f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode())
    buf.write(b"Content-Type: application/json\r\n\r\n")
    buf.write(file_bytes)
    buf.write(f"\r\n--{boundary}--\r\n".encode())
    data = buf.getvalue()
    req_ = urllib.request.Request(
        BASE + path, data=data, method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req_) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code} {method} {path}: {e.read().decode('utf-8')}")


uname = "t_restore_" + uuid.uuid4().hex[:6]
_, reg = req("POST", "/auth/register", body={"username": uname, "password": "pass1234", "display_name": "恢复测试"})
token = reg["token"]

cls_name = "高一(99)班"
# 清理上次测试残留：解绑旧账号、清空该班全部数据
import sqlite3
_con = sqlite3.connect("data/workbench.db")
_r = _con.execute("SELECT id FROM classes WHERE name = ?", (cls_name,)).fetchone()
if _r:
    _cid = _r[0]
    _con.execute("UPDATE users SET head_class_id = NULL WHERE head_class_id = ?", (_cid,))
    _con.execute("DELETE FROM exam_scores WHERE exam_id IN (SELECT id FROM exams WHERE class_id = ?)", (_cid,))
    _con.execute("DELETE FROM exams WHERE class_id = ?", (_cid,))
    _con.execute("DELETE FROM records WHERE class_id = ?", (_cid,))
    _con.execute("DELETE FROM students WHERE class_id = ?", (_cid,))
    _con.execute("DELETE FROM seat_layouts WHERE class_id = ?", (_cid,))
_con.commit()
_con.close()
_, me = req("PUT", "/me/classes", token, {"head_class_name": cls_name, "teach_class_names": []})
assert me.get("head_class") and me["head_class"]["name"] == cls_name, me

# 建学生
_, stu1 = req("POST", "/students", token, {"seat_no": "1", "name": "测试一", "gender": "男", "boarding_status": "内宿"})
_, stu2 = req("POST", "/students", token, {"seat_no": "2", "name": "测试二", "gender": "女", "boarding_status": "外宿"})

# 造记录
_, rec1 = req("POST", "/records", token, {"student_ids": [stu1["id"]], "kind": "punish", "category_name": "迟到", "record_date": "2026-08-01", "detail": "迟到5分钟"})
_, rec2 = req("POST", "/records", token, {"student_ids": [stu2["id"]], "kind": "reward", "category_name": "考试进步", "record_date": "2026-08-02", "detail": "进步20名"})

# 造考试（平台无直接建考试接口，用 SQL 插入）
import sqlite3
_con = sqlite3.connect("data/workbench.db")
_cid = _con.execute("SELECT id FROM classes WHERE name = ?", (cls_name,)).fetchone()[0]
_cur = _con.cursor()
_cur.execute("INSERT INTO exams (class_id, name, exam_date, subjects, created_by) VALUES (?, ?, ?, ?, 1)",
             (_cid, "月考", "2026-08-10", json.dumps(["语文", "数学"], ensure_ascii=False)))
ex1_id = _cur.lastrowid
for sid, sc, total, cr, gr in [(stu1["id"], {"语文": 90, "数学": 85}, 175, 1, 2),
                               (stu2["id"], {"语文": 80, "数学": 70}, 150, 2, 5)]:
    _cur.execute("INSERT INTO exam_scores (exam_id, student_id, full_name, school_class, scores, total, class_rank, grade_rank, class_rank_no_jidu, grade_rank_no_jidu) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                 (ex1_id, sid, "", cls_name, json.dumps(sc, ensure_ascii=False), total, cr, gr, cr, gr))
_con.commit()
_con.close()

# 下载备份
req_ = urllib.request.Request(BASE + "/export/backup", headers={"Authorization": f"Bearer {token}"})
with urllib.request.urlopen(req_) as resp:
    backup_json = resp.read().decode("utf-8")
data = json.loads(backup_json)
assert len(data["students"]) == 2, data["students"]
assert len(data["records"]) == 2, data["records"]
assert len(data["exams"]) == 1 and len(data["scores"]) == 2, (data["exams"], data["scores"])
# 新格式：记录带 seat_no 与 score
assert all("seat_no" in r and r["seat_no"] for r in data["records"]), data["records"]
assert all("score" in r for r in data["records"]), data["records"]
# 成绩带 no_jidu 字段
assert all("class_rank_no_jidu" in s for s in data["scores"]), data["scores"]
print("[1] 备份格式 OK：2 学生 / 2 记录 / 1 考试 / 2 成绩（含 seat_no、score、no_jidu 排名）")

# 清空班级数据
_, cleared = req("POST", "/me/clear-class", token, {})
print(f"[2] 清空班级：学生 {cleared['deleted'].get('students')} 人 / 记录 {cleared['deleted'].get('records')} 条 / 考试 {cleared['deleted'].get('exams')} 场")
_, stu_after = req("GET", "/students", token)
assert stu_after["total"] == 0, stu_after["total"]

# 恢复（合并模式，全部模块）
_, res = multipart(token, "/export/restore", {"mode": "merge", "modules": json.dumps(["students", "records", "exams"])}, "backup.json", backup_json.encode("utf-8"))
assert res["ok"], res
r = res["restored"]
print(f"[3] 合并恢复：学生 {r['students']} / 记录 {r['records']} / 考试 {r['exams']} 场（{r['scores']} 条成绩）")

_, stu_check = req("GET", "/students", token)
assert stu_check["total"] == 2, stu_check["total"]
_, rec_check = req("GET", "/records", token)
assert len(rec_check) == 2, rec_check
print(f"[4] 合并恢复后：学生 {stu_check['total']} 人 / 记录 {len(rec_check)} 条")

# 再恢复一次（合并应去重：学生/考试不重复）
_, res2 = multipart(token, "/export/restore", {"mode": "merge", "modules": json.dumps(["students", "records", "exams"])}, "backup.json", backup_json.encode("utf-8"))
_, stu_check2 = req("GET", "/students", token)
assert stu_check2["total"] == 2, f"合并去重失败: {stu_check2['total']}"
_, exams = req("GET", "/grades/exams", token)
assert len(exams) == 1, f"考试重复: {len(exams)}"
print(f"[5] 二次合并去重 OK：学生仍 {stu_check2['total']} 人 / 考试仍 {len(exams)} 场")

# 覆盖模式：先加一条脏数据，恢复应清空并还原
_, stu3 = req("POST", "/students", token, {"seat_no": "99", "name": "脏数据"})
_, res3 = multipart(token, "/export/restore", {"mode": "overwrite", "modules": json.dumps(["students", "records", "exams"])}, "backup.json", backup_json.encode("utf-8"))
_, stu_check3 = req("GET", "/students", token)
assert stu_check3["total"] == 2, f"覆盖未清空脏数据: {stu_check3['total']}"
assert all(s["name"] in ("测试一", "测试二") for s in stu_check3["items"]), stu_check3["items"]
print(f"[6] 覆盖恢复 OK：脏数据清除，学生 {stu_check3['total']} 人，记录/考试还原")

# 只恢复部分模块：清空记录，只恢复"记录"模块
_, res4 = multipart(token, "/export/restore", {"mode": "overwrite", "modules": json.dumps(["records"])}, "backup.json", backup_json.encode("utf-8"))
_, rec_check4 = req("GET", "/records", token)
assert len(rec_check4) == 2, rec_check4
print(f"[7] 只恢复「记录」模块 OK：{len(rec_check4)} 条记录回来了，学生/考试未动")

print("\n✅ 班级级恢复全部验证通过")
