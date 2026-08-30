# 班主任工作台

一款面向中小学班主任的班级管理 Web 应用，一站式管理学生资料、班级日志、成绩分析、作业布置、座位表等。

## 功能一览

- 📋 **学生资料** — 增删改查、搜索筛选、导入导出、回收站
- 📝 **班级日志** — 月历视图、奖惩记录、自定义类别、家长通知文案一键复制
- 👤 **个人记录** — 学生档案时间线、操行分、月度统计
- 📊 **成绩分析** — 导入全年级/本班成绩、智能认列、级排/班排、各科均分及格率图表
- 📈 **跨考试对比** — 均分走势、排名走势、进步/退步榜
- 🏫 **本班 vs 年段对比** — 各科平均分差值、及格率对比
- 📚 **作业布置** — 附件上传、学生共享账号查看
- 💰 **班费管理** — 收入支出、发票上传、统计汇总
- 🪑 **座位表** — 拖拽换位、按身高/视力/纪律智能排座、打印
- 🎲 **随机点名** — 全班/男/女、排除已点名、动画效果
- 📅 **值日表** — 多类型值日、拖拽换位、复制排班文本、打印
- 📑 **班级报告** — 周报/月报、饼图、趋势图、进步名单、一键复制发家长群
- 🔔 **事务提醒** — 缴费/材料/体检等，到期标红
- 📄 **成绩单导出** — 一页一学生 Excel
- 💾 **数据备份** — JSON 备份 / 整库 .db 备份与恢复
- 🗓️ **多学期管理** — 开启新学期归档
- 🔧 **管理后台** — 用户管理、整库恢复、清空全平台数据

## 技术栈

| 层 | 技术 |
|---|------|
| 前端 | Vue 3 + Vite + Element Plus + ECharts + vue-router |
| 后端 | Python FastAPI + SQLAlchemy + SQLite |
| 部署 | systemd + uvicorn |

## 本地运行

### 环境要求
- Python 3.10+
- Node.js 18+
- npm

### 启动后端
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

### 启动前端（开发模式）
```bash
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:5173

### 或：构建后通过后端访问
```bash
cd frontend
npm run build
# 后端自动托管 frontend/dist
# 浏览器打开 http://localhost:8000
```

### 默认管理员账号
- 用户名：`admin`
- 密码：`admin123`

> ⚠️ 首次部署后请立即修改管理员密码。密码在 `backend/app/config.py` 的 `ADMIN_PASSWORD` 中配置。

## 项目结构

```
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI 入口
│   │   ├── config.py        # 配置（数据库路径、管理员密码）
│   │   ├── database.py      # SQLAlchemy 引擎
│   │   ├── models.py        # ORM 模型
│   │   ├── schemas.py       # Pydantic 请求体
│   │   ├── deps.py          # 依赖注入
│   │   ├── security.py      # 密码哈希
│   │   ├── importer.py      # Excel/CSV 智能识别导入
│   │   ├── clear_service.py # 清空数据服务
│   │   └── routers/         # 各功能路由
│   ├── data/                # SQLite 数据库（gitignore）
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── main.js
│   │   ├── App.vue
│   │   ├── router.js
│   │   ├── api.js
│   │   ├── auth.js
│   │   └── views/           # 各页面组件
│   └── package.json
├── 启动后端.bat
├── 启动前端.bat
└── README.md
```

## 部署到服务器

### 环境要求
- Ubuntu 20.04+ / Debian 10+
- Python 3.10+
- Node.js 20+

### 部署步骤
```bash
# 1. 安装依赖
apt update
apt install -y python3 python3-pip python3-venv curl
curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
apt install -y nodejs

# 2. 上传项目到服务器
scp -r . root@YOUR_SERVER_IP:/opt/workbench/

# 3. 安装后端依赖
cd /opt/workbench/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 4. 构建前端
cd /opt/workbench/frontend
npm install
npm run build

# 5. 创建 systemd 服务
cat > /etc/systemd/system/workbench.service << 'EOF'
[Unit]
Description=班主任工作台 Backend
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/workbench/backend
ExecStart=/opt/workbench/backend/.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

# 6. 启动服务
systemctl daemon-reload
systemctl enable workbench
systemctl start workbench

# 7. 开放端口
ufw allow 8000/tcp
```

访问 `http://YOUR_SERVER_IP:8000`

## 开源协议

MIT License
