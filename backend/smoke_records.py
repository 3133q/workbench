"""记录模块针对性测试：用现有 teacher1 账号（已有学生）"""
import datetime
import json
import httpx

c = httpx.Client(base_url="http://localhost:8000", timeout=30, trust_env=False)


def show(name, resp):
    if isinstance(resp, dict):
        print(f"[{name}]: {json.dumps(resp, ensure_ascii=False)[:400]}")
        return
    try:
        body = resp.json()
    except Exception:
        body = resp.text[:200]
    print(f"[{name}] {resp.status_code}: {json.dumps(body, ensure_ascii=False)[:400]}")


r = c.post("/api/auth/login", json={"username": "teacher1", "password": "123456"})
show("login t1", r)
h = {"Authorization": f"Bearer {r.json()['token']}"}

r = c.get("/api/students?size=200", headers=h)
sids = [s["id"] for s in r.json()["items"] if s["status"] == "在读"]
show("已有学生(取ID)", {"ids": sids})

today = datetime.date.today().isoformat()
if sids:
    r = c.post("/api/records", json={
        "student_ids": sids[:2], "record_date": today, "kind": "punish",
        "category_name": "上课讲话", "detail": "课堂多次讲话",
        "action": "罚抄课文10遍", "status": "待处理"}, headers=h)
    show("批量记(2人, 惩罚)", r)

    r = c.post("/api/records", json={
        "student_ids": [sids[0]], "record_date": today, "kind": "reward",
        "category_name": "其它", "detail": "主动帮同学", "action": "全班表扬",
        "status": "已处理"}, headers=h)
    show("记(奖励)", r)

    r = c.get(f"/api/records/calendar?year={int(today[:4])}&month={int(today[5:7])}", headers=h)
    show("月历统计", r)

    r = c.get("/api/records?record_date=" + today, headers=h)
    show("按天查", r)

    r = c.get(f"/api/records/student/{sids[0]}", headers=h)
    show("个人档案", r)

    r = c.get("/api/categories", headers=h)
    show("类别列表", r)

print("RECORDS TEST DONE")