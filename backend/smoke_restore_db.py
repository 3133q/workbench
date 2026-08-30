# -*- coding: utf-8 -*-
"""端到端验证：管理员整库 .db 备份 → 恢复"""
import io
import json
import sqlite3
import time
import urllib.request
import uuid

BASE = "http://localhost:8000/api"


def req(method, path, token=None, body=None):
    url = BASE + path
    data = None
    h = {}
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
        raise SystemExit(f"HTTP {e.code} {method} {path}: {e.read().decode('utf-8')}")


# 1. 管理员登录
_, login = req("POST", "/auth/login", body={"username": "admin", "password": "admin123"})
token = login["token"]

# 2. 下载整库备份
r = urllib.request.Request(BASE + "/export/backup-all", headers={"Authorization": f"Bearer {token}"})
with urllib.request.urlopen(r) as resp:
    db_bytes = resp.read()
assert len(db_bytes) > 1024
print(f"[1] 整库备份下载 OK（{len(db_bytes)} 字节）")

# 3. 往当前库里插入一条 marker 用户（模拟恢复前的“脏数据”）
import os
from app.config import DATA_DIR, DATABASE_URL
db_path = DATABASE_URL.replace("sqlite:///", "")
_con = sqlite3.connect(db_path)
_con.execute("INSERT INTO users (username, password_hash, display_name, role) VALUES (?, 'x', '恢复测试脏数据', 'teacher')",
             ("marker_" + uuid.uuid4().hex[:6],))
_con.commit()
marker_count = _con.execute("SELECT COUNT(*) FROM users WHERE display_name = '恢复测试脏数据'").fetchone()[0]
_con.close()
assert marker_count == 1
print(f"[2] 已插入 1 条脏数据用户，恢复后应消失")

# 4. 上传整库恢复
boundary = "----smoke" + uuid.uuid4().hex
buf = io.BytesIO()
buf.write(f"--{boundary}\r\n".encode())
buf.write(f'Content-Disposition: form-data; name="file"; filename="workbench_backup.db"\r\n'.encode())
buf.write(b"Content-Type: application/octet-stream\r\n\r\n")
buf.write(db_bytes)
buf.write(f"\r\n--{boundary}--\r\n".encode())
req_ = urllib.request.Request(
    BASE + "/admin/restore-db", data=buf.getvalue(), method="POST",
    headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
try:
    with urllib.request.urlopen(req_) as resp:
        res = json.loads(resp.read().decode("utf-8"))
except urllib.error.HTTPError as e:
    raise SystemExit(f"HTTP {e.code}: {e.read().decode('utf-8')}")
print(f"[3] 整库恢复已提交（自动备份：{res.get('auto_backup')}）")

# 5. 等后台替换完成
time.sleep(4)

# 6. 验证：脏数据消失、库能正常打开、admin 仍在
_con = sqlite3.connect(db_path)
marker_after = _con.execute("SELECT COUNT(*) FROM users WHERE display_name = '恢复测试脏数据'").fetchone()[0]
admin_cnt = _con.execute("SELECT COUNT(*) FROM users WHERE username = 'admin'").fetchone()[0]
_con.close()
assert marker_after == 0, f"脏数据未清除: {marker_after}"
assert admin_cnt == 1
print(f"[4] 恢复成功：脏数据已清除（{marker_after} 条），admin 账号完好")

# 7. 后端还能正常响应（engine 已重新打开新库）
try:
    _, login2 = req("POST", "/auth/login", body={"username": "admin", "password": "admin123"})
    assert login2.get("token")
    print("[5] 后端正常响应，admin 登录成功（恢复了会话）")
except SystemExit:
    # 恢复后的库 token 可能变化，重登即可
    _, login2 = req("POST", "/auth/login", body={"username": "admin", "password": "admin123"})
    assert login2.get("token")
    print("[5] 后端正常响应，admin 重新登录成功")

print("\n✅ 管理员整库恢复验证通过")
