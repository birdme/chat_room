# 交接单

## 1. 任务目标
让后端登录接口支持「用户名」或「邮箱」两种方式登录。

## 2. 已完成 / 已验证通过的

### 2.1 UserLogin schema 改为支持 username 或 email
- **文件**: app/schemas/user.py
- **修改**: UserLogin 的 username 字段改为 Optional，新增 email 可选字段，pydantic validator 校验至少填一个
- **验证命令**: python -c "from app.schemas.user import UserLogin; print(UserLogin(email='a@b.com', password='123'))"
- **验证输出**: username=None email='a@b.com'

### 2.2 register 接口调用正确传参
- **文件**: app/api/auth.py
- **修改**: register() 路由中调用 create_user() 时传入 email=data.email
- **状态**: 代码语法无错，但运行时返回 500

## 3. 未完成 / 卡住的

### 3.1 register 接口返回 HTTP 500
- **表现**: POST /api/auth/register 返回 500
- **报错原文**: 未捕获到完整 stack trace（服务器未打印错误日志）
- **推测原因**: (a) 旧 SQLite 数据库中无 email 列（未重建表）；(b) Python 环境或 schema 不匹配
- **状态**: 未解决

### 3.2 login 接口尚未修改为支持 email 登录
- **文件**: app/crud/user.py
- **现状**: authenticate_user() 仍只通过 username 查询，未添加 email 查找逻辑
- **状态**: 未开始

### 3.3 缺少 email 登录测试用例
- **文件**: test_api_final.py
- **现状**: 测试脚本中 login 测试传了 email 字段，但后端尚未实现
- **状态**: 待补充

## 4. 下一步该做什么

### 4.1 修复 register 的 500 错误
- **操作**: 删除旧 SQLite 数据库文件后重启 uvicorn 重建 schema
- **命令**: Remove-Item D:\chat_room\backend\chat_room.db -Force
- **验证**: POST /api/auth/register 期望返回 201

### 4.2 修改 authenticate_user 支持 email
- **文件**: D:\chat_room\backend\app\crud\user.py
- **逻辑**: 在 authenticate_user() 中如果 username 参数含有 @ 则视为 email，通过 User.email 查询
- **新增函数**: get_user_by_email(db, email)
- **验证**: POST /api/auth/login 传 email 字段返回 200

### 4.3 补充测试用例
- **文件**: D:\chat_room\backend\test_api_final.py
- **命令**: cd D:\chat_room\backend && python test_api_final.py

## 5. 踩过的坑

### 5.1 Windows cmd 引号截断
- 在 Windows cmd 下 python -c 遇到多行字符串或特定字符会被截断，报 SyntaxError: unterminated string literal
- 替代方案: 用 PowerShell 执行，或将 Python 代码写成 .py 文件再执行

### 5.2 PowerShell 写文件编码
- 直接在 cmd 执行 Python 写文件操作易被 cmd 引号规则破坏
- 有效方案: PowerShell 的 Set-Content -Encoding UTF8 或 (Get-Content ...) -replace 方式原地修改

### 5.3 终端 charset 不一致
- cmd 默认 GBK(代码页 936)，中文显示乱码
- PowerShell 中查看文件内容须加 -Encoding UTF8


## 4. 项目架构概览

### 4.1 后端项目总览

| 项目 | 内容 |
|------|------|
| **技术栈** | **FastAPI + SQLAlchemy + SQLite + WebSocket** |
| **启动入口** | `run.py` -> `app/__init__.py::create_app()` |
| **数据库** | SQLite (`./data/chat.db`)，使用 SQLAlchemy ORM |
| **认证方式** | JWT (HS256, 30 分钟过期) + bcrypt 密码哈希 |
| **运行端口** | 8000 |

### 4.2 目录结构

```
D:\chat_room\backend\
+-- app/                     # FastAPI 应用主目录
|   +-- __init__.py          # 应用工厂 create_app() + 健康检查 + CORS
|   +-- api/                 # API 路由层
|   |   +-- auth.py          # 认证路由（register/login/me）
|   |   +-- room.py          # 聊天室 CRUD
|   |   +-- message.py       # 消息管理
|   |   +-- admin.py         # 管理员路由
|   |   +-- websocket.py     # WebSocket 端点
|   +-- core/                # 核心功能
|   |   +-- config.py        # Pydantic Settings 配置
|   |   +-- database.py      # 数据库连接
|   |   +-- security.py      # JWT + 密码哈希
|   |   +-- file_storage.py  # 文件存储
|   |   +-- websocket_manager.py  # WebSocket 连接管理
|   +-- crud/                # 数据访问层
|   |   +-- user.py          # 用户 CRUD
|   |   +-- room.py          # 聊天室 CRUD
|   |   +-- message.py       # 消息 CRUD
|   +-- models/              # SQLAlchemy 数据模型
|   |   +-- user.py          # User 模型
|   |   +-- room.py          # Room + room_members 模型
|   |   +-- message.py       # Message + Attachment + MessageStatus
|   +-- schemas/             # Pydantic 请求/响应模型
|   |   +-- user.py          # UserCreate / UserLogin / UserResponse
|   |   +-- room.py          # RoomCreate / RoomResponse
|   |   +-- message.py       # MessageCreate / MessageResponse
|   |   +-- common.py        # 通用响应模型
|   +-- services/            # 业务逻辑层
|       +-- auth_service.py  # 认证服务
|       +-- room_service.py  # 聊天室服务
|       +-- message_service.py  # 消息服务
|       +-- file_service.py  # 文件服务
+-- venv/                    # Python 虚拟环境
+-- data/
|   +-- chat.db              # SQLite 数据库
|   +-- uploads/             # 上传文件存储
+-- scripts/                 # 启动/管理脚本
+-- run.py                   # 启动入口
+-- .env                     # 环境变量
+-- requirements.txt         # Python 依赖清单
+-- HANDOFF.md               # 本交接文档
+-- problem_log.md           # 问题记录
+-- serve.log                # 运行日志
```

### 4.3 已实现的路由

| 路由前缀 | 文件 | 接口列表 |
|---------|------|---------|
| **auth** | `app/api/auth.py` | POST /register, POST /login, GET /me, PUT /me |
| **room** | `app/api/room.py` | CRUD + POST /join, POST /leave |
| **message** | `app/api/message.py` | POST /rooms/{room_id}/messages, GET 列表, DELETE /messages/{id} |
| **admin** | `app/api/admin.py` | GET 用户列表, PUT 管理用户, DELETE 聊天室, GET 统计 |
| **WebSocket** | `app/api/websocket.py` | WS /ws/{room_id}, WS /ws/online/{room_id} |
| **health** | `app/__init__.py` | GET /api/health |

### 4.4 数据库模型

| 模型 | 表名 | 核心字段 |
|------|------|---------|
| **User** | users | id, username, email, password_hash, avatar_color, role (user/admin), is_muted, is_banned, created_at, updated_at |
| **Room** | rooms | id, name, creator_id, created_at, updated_at |
| **room_members** | (关联表) | user_id, room_id |
| **Message** | messages | id, room_id, sender_id, content, msg_type, reply_to, status (active/recalled/deleted), created_at |
| **Attachment** | attachments | id, message_id, filename, original_filename, file_size, file_type, file_url, created_at |

### 4.5 WebSocket 通信

- **ConnectionManager** (`core/websocket_manager.py`)：连接管理、房间广播、私信、在线人数
- **ws/{room_id}**：接收 JSON 消息（含 msg_type、content、reply_to），存库后广播到整个房间
- **ws/online/{room_id}**：仅用于维护在线列表（心跳式连接）

### 4.6 架构特点

| 方面 | 说明 |
|------|------|
| **分层清晰** | API -> Services -> CRUD -> Models，职责分离 |
| **类型安全** | SQLAlchemy ORM + Pydantic schemas + 类型注解 |
| **实时通信** | WebSocket 双通道（消息 + 在线计数） |
| **文件上传** | 本地存储 + 静态文件挂载 |
| **管理员体系** | 角色分离 (user/admin)，独立 admin 路由 |
| **安全性** | bcrypt 密码哈希、JWT 令牌、依赖注入守卫 |

## 5. 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-16 | 初始交接单：登录支持邮箱/用户名、Register 500 错误定位、Login 邮箱查询定位 |
---

### 更新记录

#### 2026-11-17
- **新增** TokenResponse schema(app/schemas/user.py): 令牌响应模型


---
## 更新记录


#### 2026-11-17（下午）
- **已修复** 创建 app/main.py 入口文件（create_app() 工厂导出 app），解决 uvicorn app.main:app ImportError
- **已验证** python -c "from app.main import app; print('Import OK')" 成功
- **待验证** uvicorn app.main:app --reload 启动后 /api/auth/register 和 /api/auth/login 接口的完整流程
- **记录** problem_log.md 新增第 11 条「缺少 app/main.py 入口文件」
