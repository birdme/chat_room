import sys
sys.stdout.reconfigure(encoding='utf-8')

# 1) 更新 detailed_design.md
path = r'D:\chat_room\detailed_design.md'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

if '## 17. 当前实现架构分析' in content:
    print('detailed_design.md: 第17章已存在，跳过')
else:
    new_section = "\n\n---\n\n## 17. 当前实现架构分析\n\n> 以下基于 2026-11-16 实际运行的代码仓库 `D:\\chat_room\\backend` 分析，反映当前已实现的后端架构与设计文档的对比。\n\n"
    new_section += "### 17.1 后端项目总览\n\n| 项目 | 内容 |\n|------|------|\n"
    new_section += "| **技术栈** | **FastAPI + SQLAlchemy + SQLite + WebSocket** |\n"
    new_section += "| **启动入口** | `run.py` -> `app/__init__.py::create_app()` |\n"
    new_section += "| **数据库** | SQLite (`./data/chat.db`)，使用 SQLAlchemy ORM |\n"
    new_section += "| **认证方式** | JWT (HS256, 30 分钟过期) + bcrypt 密码哈希 |\n"
    new_section += "| **运行端口** | 8000 |\n\n"
    new_section += "### 17.2 实际目录结构 vs 设计文档\n\n| 设计文档预期的路径/模块 | 实际实现的路径/模块 | 差异说明 |\n"
    new_section += "|------------------------|--------------------|---------|\n"
    new_section += "| `app/main.py` | -- | 实际使用 `run.py` 作为入口，`app/__init__.py` 包含 `create_app()` |\n"
    new_section += "| `app/models/chat_room.py` | `app/models/room.py` | 文件名简化 |\n"
    new_section += "| `app/models/application.py` | -- | 未实现入群申请模型 |\n"
    new_section += "| `app/models/message.py` (含消息索引) | `app/models/message.py` (仅为 Message 模型 + MessageStatus 枚举) | 实际未实现消息索引表，消息直接存库 |\n"
    new_section += "| `app/websocket/` 目录 | `app/api/websocket.py` + `app/core/websocket_manager.py` | 合并到 api 和 core |\n"
    new_section += "| `app/services/` (含多个服务) | `app/services/auth_service.py`, `room_service.py`, `message_service.py`, `file_service.py` | 部分实现，缺少 `user_service`, `private_service`, `search_service`, `cleanup_service`, `export_service` |\n"
    new_section += "| `app/utils/` 目录 | -- | 未实现独立的 utils 目录，工具函数分散在各模块中 |\n"
    new_section += "| `data/messages/` 消息文件存储 | -- | 实际消息存储在数据库而非文件系统 |\n"
    new_section += "| `tests/` 目录 | 仅有 `test_api_final.py` | 无独立 tests 目录 |\n"
    new_section += "| `frontend/` + `mobile/` | -- | 未实现 |\n\n"
    content += new_section
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print('detailed_design.md: 第17章已追加')

# 2) 更新 HANDOFF.md
handoff_path = r'D:\chat_room\backend\HANDOFF.md'
with open(handoff_path, 'r', encoding='utf-8') as f:
    handoff = f.read()

if '## 4. 项目架构概览' in handoff:
    print('HANDOFF.md: 架构概览章节已存在，跳过')
else:
    appendix = """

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
D:\\chat_room\\backend\\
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

"""
    handoff += appendix
    with open(handoff_path, 'w', encoding='utf-8') as f:
        f.write(handoff)
    print('HANDOFF.md: 架构概览章节已追加')

print('全部完成')