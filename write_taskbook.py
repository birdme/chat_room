import sys
sys.stdout.reconfigure(encoding="utf-8")

content = """# 内网聊天室系统 - 开发任务书

## 项目基本信息

| 项目名称 | 内网聊天室系统 |
|----------|----------------|
| 项目目录 | D:\\chat_room |
| 代码管理 | Git (master分支) |
| 技术栈后端 | Python 3.10+ (推荐 3.13) + FastAPI + SQLite + WebSocket |
| 技术栈Web前端 | Vue 3 + Element Plus |
| 技术栈移动端 | uni-app (Vue.js跨平台) |

---

## 开发环境配置

### 后端环境配置 (chat_room/backend)

#### 1. Python 环境要求
- Python 3.10 或更高版本（推荐 Python 3.13）
- 建议使用虚拟环境：python -m venv venv

#### 2. 安装依赖
```bash
cd D:\\chat_room\\backend
pip install -r requirements.txt
```

#### 3. 核心配置文件

| 文件 | 说明 |
|------|------|
| app/core/config.py | 全局配置（数据库、JWT、CORS等） |
| app/core/security.py | 密码加密、JWT Token工具 |
| app/database.py | SQLAlchemy 数据库连接 |

#### 4. 环境变量配置
复制 .env.example 为 .env 并根据需要修改：
```bash
DATABASE_URL=sqlite:///./data/chat.db
SECRET_KEY=your-secret-key-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
CORS_ORIGINS=http://localhost:5173,http://localhost:8080
```

#### 5. 初始化数据库
```bash
cd D:\\chat_room\\backend
python scripts/init_db.py
```
初始化数据：4个测试用户(密码:123456) + 3个默认聊天室

#### 6. 启动开发服务器
```bash
cd D:\\chat_room\\backend
python run.py
```
- 服务地址: http://localhost:8000
- API文档: http://localhost:8000/docs

#### 7. VS Code 调试配置
已配置 .vscode/launch.json，按 F5 直接启动调试

---

### 前端环境配置 (chat_room/web)

#### 1. Node.js 环境要求
- Node.js 18.x 或更高版本

#### 2. 安装依赖
```bash
cd D:\\chat_room\\web
npm install
```

#### 3. 环境变量配置

| 文件 | 用途 |
|------|------|
| .env.development | 开发环境配置 |
| .env.production | 生产环境配置 |

#### 4. 启动开发服务器
```bash
cd D:\\chat_room\\web
npm run dev
```
- 服务地址: http://localhost:5173

#### 5. Vite 代理配置
vite.config.js 已配置代理：
- /api -> http://localhost:8000
- /ws -> ws://localhost:8000

---

### 移动端环境配置 (chat_room/mobile)

#### 1. 开发工具
- HBuilderX (推荐): https://www.dcloud.io/hbuilderx.html

#### 2. 项目初始化
使用 HBuilderX 打开目录 D:\\chat_room\\mobile

#### 3. 运行与调试
- 浏览器运行: HBuilderX 工具栏 -> 运行 -> 运行到浏览器
- 真机调试: HBuilderX 工具栏 -> 运行 -> 运行到手机或模拟器
- App打包: HBuilderX 工具栏 -> 发行 -> 原生App-本地打包

---

## 项目目录结构

```
chat_room/
├── backend/                    # 后端代码 (FastAPI)
│   ├── app/
│   │   ├── api/               # API路由
│   │   │   ├── auth.py        # 认证模块
│   │   │   ├── users.py       # 用户信息
│   │   │   ├── rooms.py       # 聊天室
│   │   │   ├── private_chat.py# 私聊
│   │   │   ├── files.py       # 文件上传下载
│   │   │   └── ws.py          # WebSocket
│   │   ├── models/            # 数据模型 (SQLAlchemy)
│   │   │   ├── user.py        # 用户模型
│   │   │   ├── chat_room.py   # 聊天室模型
│   │   │   └── message.py     # 消息索引模型
│   │   ├── schemas/           # Pydantic模型
│   │   │   ├── user.py        # 用户Schema
│   │   │   ├── chat_room.py   # 聊天室Schema
│   │   │   └── message.py     # 消息Schema
│   │   ├── crud/              # 数据库操作
│   │   │   ├── user.py        # 用户CRUD
│   │   │   ├── chat_room.py   # 聊天室CRUD
│   │   │   └── message.py     # 消息CRUD
│   │   └── core/              # 核心配置
│   │       ├── config.py      # 全局配置
│   │       └── security.py    # JWT Token、密码加密
│   ├── data/                  # 数据存储
│   │   ├── chat.db            # SQLite数据库
│   │   ├── uploads/           # 上传文件
│   │   ├── private_chats/     # 私聊记录文件
│   │   └── room_chats/        # 聊天室记录文件
│   ├── scripts/               # 工具脚本
│   │   └── init_db.py         # 数据库初始化
│   ├── .vscode/               # VS Code配置
│   ├── .env.example           # 环境变量示例
│   ├── requirements.txt       # Python依赖
│   └── run.py                 # 启动脚本（应用入口）
│
├── web/                       # Web前端 (Vue 3)
│   ├── src/
│   │   ├── api/              # API调用
│   │   ├── components/       # 公共组件
│   │   ├── views/            # 页面组件
│   │   ├── router/           # 路由配置
│   │   ├── stores/           # Pinia状态管理
│   │   └── assets/           # 静态资源
│   ├── .env.development      # 开发环境变量
│   ├── .env.production       # 生产环境变量
│   ├── vite.config.js        # Vite配置
│   ├── package.json          # NPM依赖
│   └── start-dev.bat         # 启动脚本
│
├── mobile/                    # 移动端 (uni-app)
│   ├── pages/                # 页面目录
│   │   ├── chat/             # 聊天相关页面
│   │   ├── room/             # 聊天室页面
│   │   └── profile/          # 个人中心页面
│   ├── components/           # 组件目录
│   ├── static/               # 静态资源
│   ├── utils/                # 工具函数
│   ├── App.vue               # 应用入口
│   ├── pages.json            # 页面配置
│   └── manifest.json         # uni-app 应用配置
│
├── docs/                     # 项目文档
│   ├── 任务书.md             # 本任务书
│   └── 开发环境搭建指南.md  # 环境搭建指南
│
├── 测试相关/                  # 测试文档
│   ├── 测试方案.md           # 测试方案
│   ├── 测试用例.md           # 测试用例
│   └── 测试执行跟踪表.md     # 测试执行跟踪
│
├── requirements.md            # 需求说明书
├── detailed_design.md         # 详细设计说明书
├── chapter_14_mobile_design.md# 移动端详细设计
├── 修改建议清单.md            # 待修改事项清单
├── .gitignore                 # Git忽略文件
└── README.md                  # 项目说明
```

---

## 数据库设计

### 核心数据表 (10张)

| 表名 | 说明 | 关键字段 |
|------|------|----------|
| users | 用户表 | id, email, username, hashed_password, status, created_at, updated_at |
| login_sessions | 登录会话表 | id, user_id, token, refresh_token, user_agent, ip_address, expires_at |
| chat_rooms | 聊天室表 | id, name, description, creator_id, created_at, updated_at |
| chat_room_members | 聊天室成员表 | id, room_id, user_id, role(founder/admin/member), joined_at |
| chat_room_applications | 聊天室申请表 | id, room_id, user_id, status(pending/approved/rejected), created_at, processed_at |
| private_chats | 私聊会话表 | id, user1_id, user2_id, created_at, updated_at |
| email_codes | 邮箱验证码表 | id, email, code, type(register/login), created_at, expires_at, used |
| room_message_index | 聊天室消息索引表 | id, room_id, user_id, message_id, message_time, file_offset, line_number |
| private_message_index | 私聊消息索引表 | id, chat_id, sender_id, message_id, message_time, file_offset, line_number |
| message_read_status | 消息未读状态表 | id, user_id, chat_type(private/room), chat_id, last_read_time, updated_at |

### 索引设计
为提升查询性能，需要创建以下索引：
- users: idx_users_email(email)
- login_sessions: idx_sessions_token(token), idx_sessions_user(user_id)
- chat_room_members: idx_members_room(room_id), idx_members_user(user_id)
- room_message_index: idx_room_msg_time(room_id, message_time)
- private_message_index: idx_private_msg_time(chat_id, message_time)

---

## 任务一：后端基础设施 + 用户模块

### 负责人
后端开发工程师 A

### 工作目录
chat_room/backend

### 详细任务
1. 项目初始化 - FastAPI + Uvicorn 项目搭建
2. 数据库设计与实现 - 10张表的SQLite实现（含索引）
3. 用户模块API开发 - 注册、登录、验证码、Token刷新
4. 用户信息API - 在线用户列表、用户详情
5. 认证中间件 - JWT Token生成与验证（Access Token 24h + Refresh Token 7天）
6. 在线状态管理 - 用户登录/断开状态跟踪（内存管理）
7. 基础设施 - 日志配置、全局错误处理、业务错误码实现

### 交付物
- 后端项目代码（chat_room/backend）
- 用户管理RESTful API
- 认证系统（含双Token机制：Access Token + Refresh Token）
- 在线状态管理

---

## 任务二：消息服务 + WebSocket

### 负责人
后端开发工程师 B

### 工作目录
chat_room/backend

### 详细任务
1. 聊天室模块 - 创建、解散、申请加入、审批、踢出成员、修改角色、退群
2. 私聊模块 - 发起私聊、删除会话、发送消息
3. 消息历史API - 历史消息查询（默认2天，支持时间范围查询）、导出
4. WebSocket服务 - 实时消息、心跳检测（10-15秒间隔）、断线重连
5. 文件存储模块 - 文件上传下载、扩展名白名单校验、魔数校验、大小限制（50MB）
6. 消息存储实现 - 文件存储（按聊天室/私聊对固定文件）、并发写入保护（fcntl.flock文件锁）
7. 未读消息处理 - 已读状态更新、未读计数（基于时间戳比对）

### API路径规范
所有API路径遵循RESTful规范，以详细设计文档为准：
- 聊天室：`/api/rooms/{room_id}/members`（使用花括号路径参数）
- 文件上传：`/api/rooms/{room_id}/files`
- 统一不使用冒号路径参数（如 `:roomId`）

### 交付物
- 聊天室管理RESTful API
- 私聊RESTful API
- WebSocket实时通信服务
- 文件上传下载服务
- 消息存储系统

---

## 任务三：Web前端开发

### 负责人
前端开发工程师 A

### 工作目录
chat_room/web

### 详细任务
1. 项目初始化 - Vue 3 + Element Plus 搭建
2. 登录/注册模块 - 邮箱登录、验证码登录、注册
3. 首页布局 - 侧边栏、主聊天区域
4. 消息列表页面 - 会话列表、未读红点
5. 私聊功能 - 消息收发、图片/文件发送
6. 聊天室功能 - 聊天室列表、群聊、成员管理、成员列表弹窗
7. 通讯录页面 - 在线用户、聊天室列表
8. 个人中心 - 个人信息、修改密码、退出登录
9. WebSocket集成 - 实时消息、心跳（10-15秒）、断线重连（指数退避）

### 交付物
- 完整的Web端聊天室应用（chat_room/web）

---

## 任务四：移动端开发

### 负责人
前端开发工程师 B (移动端)

### 工作目录
chat_room/mobile

### 详细任务
1. 项目初始化 - uni-app 项目搭建（含 manifest.json 配置）
2. 登录/注册模块 - 登录、注册、服务器地址配置（首次启动引导）
3. 消息列表页面 - 会话列表、未读红点、右滑删除、下拉刷新
4. 聊天窗口 - 消息收发、键盘适配、气泡样式（己方蓝色/对方灰色）
5. 通讯录页面 - 在线用户（绿点状态）、聊天室列表（含人数）
6. WebSocket集成 - 连接管理、断线重连（指数退避：初始1s，最大30s，系数2，最多10次）
7. 个人中心 - 个人信息、服务器地址配置、修改密码、清理缓存、关于、退出登录
8. 打包部署 - Android APK、iOS IPA（企业分发/TestFlight/Ad Hoc）

### API路径说明
移动端使用的API路径以详细设计文档（RESTful规范）为准：
- 使用 `/api/rooms/{room_id}/members` 而非 `/api/room/:roomId/members`
- 使用 `/api/rooms/{room_id}/files` 而非 `/api/files/upload`

### 交付物
- 完整的移动端应用（chat_room/mobile）
- Android APK 安装包

---

## .gitignore 规范

项目根目录下创建 `.gitignore` 文件，忽略以下内容：

```
# Python
__pycache__/
*.py[cod]
*.egg-info/
venv/
.venv/
env/

# Node
node_modules/
dist/
.temp/

# 数据库（开发时本地生成，不提交）
*.db
*.sqlite

# 上传文件（开发时本地生成）
data/uploads/*
data/private_chats/*
data/room_chats/*

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# 系统
.DS_Store
Thumbs.db

# 环境变量（各开发人员自行配置）
.env
.env.local
```

---

## 代码管理规范

### Git分支策略
| 分支名 | 用途 |
|--------|------|
| master | 主分支，生产代码 |
| develop | 开发分支，集成测试 |
| feature/xxx | 功能分支，开发新功能 |
| bugfix/xxx | 修复分支，修复缺陷 |

### 提交信息规范
```
[type]: [description]
- [change 1]
- [change 2]
```
类型标识：feat(新功能), fix(修复), docs(文档), refactor(重构), test(测试)

---

## 快速启动指南

### 开发人员首次配置步骤

#### 步骤1: 后端配置 (约5分钟)
```bash
cd D:\\chat_room\\backend
python -m venv venv
venv\\Scripts\\activate
pip install -r requirements.txt
copy .env.example .env
python scripts/init_db.py
python run.py
```

#### 步骤2: 前端配置 (约3分钟)
```bash
cd D:\\chat_room\\web
npm install
npm run dev
```

#### 步骤3: 验证
- 访问 http://localhost:5173
- 测试账号: zhangsan@chinaunicom.cn / 123456

---

## 开发阶段里程碑

| 阶段 | 时间 | 里程碑 |
|------|------|--------|
| 阶段一 | D+5 | 后端基础设施 + 用户模块完成，可通过 /docs 验证 |
| 阶段二 | D+8 | 消息服务 + WebSocket 完成，可实现实时通信 |
| 阶段三 | D+15 | Web前端开发完成，可与后端联调验证 |
| 阶段四 | D+22 | 移动端开发完成，Android/iOS 可运行 |
| 阶段五 | D+28 | 全量测试 + 缺陷修复 + 文档完善 |

---

## 备注

- 后端任务一和任务二可并行开发（基于共同的数据模型层）
- Web前端和移动端可并行开发
- 所有API接口需符合详细设计文档规范（detailed_design.md 第5章）
- 详细设计与任务书不一致时，以 detailed_design.md 为准
- 移动端API路径统一使用 detailed_design.md 中的RESTful规范
- 快速启动脚本 setup_env.ps1 / setup_env.sh 已提供

---

*任务书版本：v1.3*
*更新日期：2026-11-06*
*更新内容：*
- 修正目录结构：统一入口为 run.py，去除 main.py，补齐后端6个API模块、3个模型、3个Schema、3个CRUD模块、数据子目录、测试文档等
- 补充 .gitignore 规范配置，保护敏感文件不会被意外提交
- 补充10张表的详细字段描述和索引设计说明
- 任务二细化：添加踢出成员、修改角色、退群功能，增加API路径规范说明
- 任务三细化：添加成员列表弹窗功能
- 任务四细化：添加断线重连参数（指数退避）、服务器地址配置引导、API路径统一说明
- 新增开发阶段里程碑（5个阶段，从 D+5 到 D+28）
- 移动端技术栈确认使用 uni-app，与 detailed_design.md 一致
"""

with open("D:\\chat_room\\docs\\任务书.md", "w", encoding="utf-8") as f:
    f.write(content)

print("OK, written " + str(len(content)) + " chars")
