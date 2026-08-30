"""端到端冒烟测试：注册、设班级、增删学生、名单导入、数据隔离、管理员接口"""
import json
import os
import sys

import httpx

BASE = "http://localhost:8000"
c = httpx.Client(base_url=BASE, timeout=30, trust_env=False)


def show(name, resp):
    try:
        body = resp.json()
    except Exception:
        body = resp.text[:200]
    print(f"[{name}] {resp.status_code}: {json.dumps(body, ensure_ascii=False)[:400]}")


r = c.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
show("admin login", r)
admin_token = r.json()["token"]

r = c.post("/api/auth/register", json={"username": "teacher1", "password": "123456", "display_name": "张老师"})
show("register t1", r)
t1 = r.json()["token"]

r = c.post("/api/auth/register", json={"username": "teacher2", "password": "123456", "display_name": "李老师"})
show("register t2", r)
t2 = r.json()["token"]

h1 = {"Authorization": f"Bearer {t1}"}
h2 = {"Authorization": f"Bearer {t2}"}

r = c.put("/api/me/classes", json={"head_class_name": "高一(1)班", "teach_class_names": []}, headers=h1)
show("t1 设置班主任班级", r)

r = c.get("/api/students", headers=h2)
show("t2 未设班级时查学生", r)

r = c.post("/api/students", json={"seat_no": "1", "name": "测试生", "gender": "男", "boarding_status": "内宿"}, headers=h1)
show("t1 新增学生", r)

csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "test_roster.csv")
with open(csv_path, "rb") as f:
    r = c.post("/api/students/import/preview", files={"file": ("test_roster.csv", f, "text/csv")}, headers=h1)
show("名单导入-预览(智能识别)", r)
preview = r.json()

with open(csv_path, "rb") as f:
    r = c.post(
        "/api/students/import/confirm",
        data={"sheet_index": "0", "mapping": json.dumps(preview["mapping"]), "update_existing": "false"},
        files={"file": ("test_roster.csv", f, "text/csv")},
        headers=h1,
    )
show("名单导入-确认", r)

r = c.get("/api/students?size=100", headers=h1)
show("t1 学生列表(应含寄读标志)", r)

r = c.put("/api/me/classes", json={"head_class_name": "高一(2)班", "teach_class_names": []}, headers=h2)
show("t2 设置自己的班级", r)

r = c.get("/api/students?size=100", headers=h2)
show("t2 学生列表(隔离验证，应为空)", r)

r = c.post("/api/students", json={"seat_no": "1", "name": "撞号测试"}, headers=h1)
show("t1 重复座号(应报错)", r)

r = c.get("/api/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
show("管理员查看用户", r)

# ---- 记录模块：批量记录、月历、个人时间线 ----
import datetime
today = datetime.date.today().isoformat()

r = c.post("/api/records", json={
    "student_ids": [2, 3], "record_date": today, "kind": "punish",
    "category_name": "上课讲话", "detail": "课堂多次讲话",
    "action": "罚抄课文10遍", "status": "待处理",
}, headers=h1)
show("记一条(批量两人, 惩罚)", r)

r = c.post("/api/records", json={
    "student_ids": [2], "record_date": today, "kind": "reward",
    "category_name": "其它", "detail": "主动帮同学", "action": "全班表扬",
    "status": "已处理",
}, headers=h1)
show("记一条(奖励)", r)

r = c.get(f"/api/records/calendar?year={int(today[:4])}&month={int(today[5:7])}", headers=h1)
show("月历统计", r)

r = c.get("/api/records?record_date=" + today, headers=h1)
show("按天查记录", r)

r = c.get("/api/records/student/2", headers=h1)
show("个人档案(李四)", r)

print("SMOKE TEST DONE")
