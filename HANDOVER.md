# 后端项目交接文档

## 项目概况

- 项目路径：`D:\chat_room\backend`
- Python 虚拟环境管理：`uv`（注意：系统 PATH 中无 `uv` 命令，需通过 `C:\Users\unicom\.local\bin\uv` 或完整路径调用）
- 框架：FastAPI + SQLAlchemy + SQLite
- 当前状态：服务端可启动，但注册接口 500 错误未解决
- 最后写入时间：2026-11-19

## 已完成的模块

### 1. 项目结构

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 应用入口
│   ├── api/
│   │   ├── __init__.py
│   │   ├── auth.py          # 认证路由（注册/登录/刷新/信息）
│   │   ├── users.py         # 用户管理路由
│   │   └── messages.py      # 消息路由（待实现）
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py        # 配置（SECRET_KEY, DB URL 等）
│   │   ├── database.py      # 数据库引擎 + SessionLocal
│   │   ├── deps.py          # 依赖注入（get_db, get_current_user）
│   │   ├── middleware.py    # 异常处理中间件 + 日志
│   │   └── security.py      # JWT 令牌生成/验证 + 密码哈希
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py          # User ORM 模型
│   │   └── message.py       # Message ORM 模型
│   └── schemas/
│       ├── __init__.py
│       ├── user.py          # User Pydantic 模型
│       └── message.py       # Message Pydantic 模型
├── pyproject.toml
└── chat_room.db             # SQLite 数据库（自动生成）
```

### 2. 数据库模型

**User 表**
- id: Integer, primary key
- username: String(50), unique, not null
- password_hash: String(128), not null
- nickname: String(50), not null
- email: String(100), nullable
- avatar: String(200), nullable
- created_at: DateTime, default=utcnow
- updated_at: DateTime, onupdate=utcnow

**Message 表**
- id: Integer, primary key
- content: Text, not null
- sender_id: Integer, ForeignKey("users.id")
- created_at: DateTime, default=utcnow
- updated_at: DateTime, onupdate=utcnow

### 3. 已实现的路由

| 方法 | 路径 | 功能 | 状态 |
|------|------|------|------|
| POST | /api/auth/register | 用户注册 | ❌ 500 错误 |
| POST | /api/auth/login | 用户登录 | ✅ |
| POST | /api/auth/refresh | 刷新 Token | ✅ |
| GET | /api/auth/me | 当前用户信息 | ✅ |
| PUT | /api/auth/me | 更新当前用户信息 | ✅ |
| GET | /api/users | 用户列表 | ✅ |
| GET | /api/users/{user_id} | 用户详情 | ✅ |
| PUT | /api/users/{user_id} | 更新用户（管理员） | ✅ |
| DELETE | /api/users/{user_id} | 删除用户（管理员） | ✅ |


## 未解决的问题

### 🔴 核心问题：注册接口 500 错误

**现象**：`POST /api/auth/register` 返回 500 Internal Server Error。
**错误信息**：

```
2 validation errors for UserResponse
created_at
  Input should be a valid string [type=string_type, input_value=datetime.datetime(...), input_type=datetime]
updated_at
  Input should be a valid string [type=string_type, input_value=datetime.datetime(...), input_type=datetime]
```

**根因分析**：
- `UserResponse` 的 `created_at` 和 `updated_at` 字段类型是 `str`，但 SQLAlchemy ORM 返回的是 `datetime` 对象
- Pydantic v2 在 `from_attributes=True` + `model_validate()` 时，校验阶段就要求类型匹配 `str`，报错后终止
- `model_validator(mode="before")` 在这种情况下不会触发（Pydantic v2 内部不走 validator 路径）

**尝试过的解法**：
- ❌ `field_serializer`：校验阶段就报错，序列化器没机会运行
- ❌ `model_validator(mode="before")`：Pydantic v2 的 `from_attributes` + `model_validate` 不走该 validator
- ❌ 重写 `model_validate` 类方法：但文件热重载没生效，未验证效果

**推荐解法（按推荐程度排序）**：

1. ✅ **将字段类型改为 `Optional[datetime]`，在 FastAPI json_encoders 中序列化**（最推荐）
   - `UserResponse` 中 `created_at` / `updated_at` 类型改为 `datetime`
   - 在 FastAPI app 初始化时配置 `json_encoders={datetime: lambda v: v.isoformat()}`
   - 或在 `model_config` 中写 `json_encoders={datetime: lambda v: v.isoformat()}`

2. ✅ **直接在 auth.py 中手动序列化**（最简单快速）：
   ```python
   user_dict = {
       "id": user.id,
       "username": user.username,
       "nickname": user.nickname,
       "email": user.email,
       "avatar": user.avatar,
       "created_at": user.created_at.isoformat() if user.created_at else None,
       "updated_at": user.updated_at.isoformat() if user.updated_at else None,
   }
   return UserResponse(**user_dict)
   ```

3. ✅ **使用 Pydantic v2 的 `model_config` 的 `ser_json_timedelta` 或 coerce 配置**

### 🔴 次要问题：服务器热重载未开启

- 原启动命令无 `--reload` 参数，导致代码修改后需手动重启
- 系统 PATH 中没有 `uv` 命令，需通过完整路径 `C:\\Users\\unicom\\.local\\bin\\uv` 启动
- 启动命令示例：`C:\\Users\\unicom\\.local\\bin\\uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`

### 🟡 未实现功能

- 消息相关 API（`app/api/messages.py`）已创建路由框架但未实现具体逻辑
  - `GET /api/messages` - 获取消息列表
  - `POST /api/messages` - 发送消息
  - `PUT /api/messages/{message_id}` - 编辑消息
  - `DELETE /api/messages/{message_id}` - 删除消息
- WebSocket 实时通信（如需要）
- 前端页面（当前只有后端 API）

## 启动方式

```powershell
cd D:\\chat_room\\backend
C:\\Users\\unicom\\.local\\bin\\uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 测试方式

```powershell
$body = @{
    username="testuser1"
    password="test123456"
    nickname="测试用户"
    email="test@example.com"
} | ConvertTo-Json
Invoke-WebRequest -Uri "http://localhost:8000/api/auth/register" -Method Post -Body $body -ContentType "application/json"
```

---
*文档生成时间：2026-11-19*
