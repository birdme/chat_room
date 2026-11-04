# 内网聊天室系统详细设计说明书

## 文档信息
- 版本：v1.1
- 日期：2026-11-04
- 状态：初稿

---

## 1. 系统架构设计

### 1.1 整体架构

`
+-----------------------------------------------------------------+
|                         客户端层                                 |
|  +-------------+  +-------------+  +-------------+             |
|  |  Web 浏览器   |  |  Android   |  |    iOS      |             |
|  +------+------+  +------+------+  +------+------+             |
+---------+---------------+---------------+---------------------+
          |               |               |
          +---------------+---------------+
                          | HTTP/WebSocket
              +-----------+-----------+
              |      API 网关层        |
              |   (FastAPI + Uvicorn)  |
              +-----------+-----------+
                          |
       +------------------+------------------+
       |                  |                  |
+-----+-----+    +-------+------+    +------+-----+
|  用户模块    |    |  消息模块    |    |  文件模块    |
|  (Auth)     |    |  (Message)  |    |  (File)     |
+-----+-----+    +-------+------+    +------+-----+
       |                  |                  |
       +------------------+------------------+
                          |
         +----------------+----------------+
         |         数据访问层 (DAO)          |
         +----------------+----------------+
                          |
         +----------------+----------------+
         |         数据存储层                |
         |  +----------+   +----------+     |
         |  |  SQLite  |   |  本地文件  |     |
         |  | (数据)    |   | (上传文件) |     |
         |  +----------+   +----------+     |
         +---------------------------------+
`

### 1.2 技术选型理由

| 层级 | 技术 | 理由 |
|------|------|------|
| 后端框架 | FastAPI | 高性能、自动生成API文档、异步支持 |
| WebSocket | FastAPI WebSocket | 内置支持，与 REST API 统一 |
| 数据库 | SQLite | 轻量级、无需配置、适合内网小规模 |
| 前端框架 | Vue 3 | 组合式 API、响应式、丰富生态 |
| UI组件 | Element Plus | Vue 3 官方推荐、组件丰富 |
| 移动端 | Flutter | 跨平台、高性能 |

### 1.3 目录结构

`
chat_server/
+-- app/
|   +-- __init__.py
|   +-- main.py              # 应用入口
|   +-- config.py            # 配置文件
|   +-- database.py          # 数据库连接
|   +-- models/              # 数据模型
|   |   +-- __init__.py
|   |   +-- user.py
|   |   +-- room.py
|   +-- schemas/             # Pydantic 模型
|   +-- crud/                # 业务逻辑
|   +-- routers/             # API 路由
|   +-- services/            # 服务层
|   +-- utils/               # 工具函数
+-- static/                  # 静态文件
+-- tests/                   # 单元测试
+-- requirements.txt
+-- README.md
`

---

## 2. 模块设计

### 2.1 用户模块 (User Module)

#### 2.1.1 功能职责
- 用户注册（邮箱绑定，chinaunicom.cn结尾）
- 邮箱验证码发送与验证（有效期1天）
- 用户登录/登出（多点登录支持）
- Token 认证
- 在线状态管理

#### 2.1.2 核心类设计

`
UserService
+-- register(email, code, password) -> User
+-- login(email, password) -> Token
+-- logout(user_id, session_id) -> bool
+-- get_user_by_id(user_id) -> User
+-- get_user_by_email(email) -> User
+-- get_online_users() -> List[User]
+-- update_username(user_id, username) -> User
+-- set_show_email(user_id, show_email) -> User

EmailCodeService
+-- send_code(email, purpose) -> bool
+-- verify_code(email, code, purpose) -> bool

TokenService
+-- create_token(user_id, session_id) -> str
+-- verify_token(token) -> int
+-- decode_token(token) -> dict
`

#### 2.1.3 注册流程

1. 用户输入邮箱 -> 前端校验（chinaunicom.cn结尾）-> POST /api/send_code
2. 服务端生成6位验证码 -> 发送到邮箱 -> 保存到数据库（1天后过期）
3. 用户输入验证码和密码 -> POST /api/register
4. 服务端验证验证码 -> 密码哈希 -> 保存用户 -> 返回成功

#### 2.1.4 登录流程

1. 用户输入邮箱和密码 -> POST /api/login
2. 服务端验证密码 -> 记录登录会话（时间、IP、终端）-> 生成JWT -> 返回Token
3. 支持多点登录：每次登录创建新会话，Token与会话关联

### 2.2 消息模块 (Message Module)

#### 2.2.1 功能职责
- 私聊消息收发（支持自己给自己发）
- 群聊消息收发
- 实时推送（不存储消息）

#### 2.2.2 WebSocket 消息协议

客户端发送消息：
{
  type: message,
  message_type: private|room,
  target_id: 123,
  content: 你好,
  content_type: text|file,
  file_id: null
}

服务端推送消息：
{
  type: message,
  sender_id: 1,
  sender_name: 张三,
  message_type: private|room,
  target_id: 123,
  content: 你好,
  content_type: text|file,
  timestamp: 2026-11-04T10:00:00Z
}

系统通知：
{
  type: system,
  event: user_online|user_offline|room_member_added|room_member_approved|room_member_rejected,
  user_id: 1,
  username: 张三
}

心跳检测：
{ type: ping } / { type: pong }

### 2.3 聊天室模块 (Room Module)

#### 2.3.1 功能职责
- 创建聊天室（记录创始人、创建时间）
- 解散聊天室（记录解散时间）
- 加入聊天室（需要创始人批准，记录申请时间）
- 退出聊天室（记录离开时间）
- 聊天室成员管理

#### 2.3.2 核心类设计

`
RoomService
+-- create_room(name, creator_id) -> Room
+-- disband_room(room_id, user_id) -> bool
+-- get_room_by_id(room_id) -> Room
+-- get_all_rooms() -> List[Room]
+-- get_active_rooms() -> List[Room]
+-- get_user_rooms(user_id) -> List[Room]

RoomMemberService
+-- apply_join(room_id, user_id) -> RoomMember
+-- approve_join(room_id, user_id, approver_id) -> bool
+-- reject_join(room_id, user_id, approver_id) -> bool
+-- leave_room(room_id, user_id) -> bool
+-- get_room_members(room_id) -> List[User]
+-- get_pending_members(room_id) -> List[User]
`

### 2.4 文件模块 (File Module)

#### 2.4.1 功能职责
- 文件上传（实时转发，不存储）
- 文件类型校验

#### 2.4.2 上传流程

客户端选择文件 -> 前端校验 -> POST /api/upload -> 服务端校验 -> 生成唯一标识 -> 返回file_id -> 实时转发

#### 2.4.3 支持的文件类型

| 类型 | 扩展名 | 最大大小 |
|------|--------|----------|
| 图片 | jpg, jpeg, png, gif, webp | 50MB |
| 文档 | doc, docx, pdf, txt, xls, xlsx | 50MB |
| 压缩包 | zip, rar, 7z | 50MB |

---

## 3. 数据库设计

### 3.1 数据库概述

- 数据库类型：SQLite
- 文件位置：./data/chat.db
- 字符集：UTF-8

### 3.2 表结构

#### 3.2.1 用户表 (users)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 用户ID |
| email | TEXT | UNIQUE NOT NULL | 邮箱（chinaunicom.cn结尾） |
| username | TEXT | | 用户名（可选，用于显示） |
| password_hash | TEXT | NOT NULL | 密码哈希（bcrypt） |
| show_email | INTEGER | DEFAULT 0 | 是否公开显示邮箱（0=显示用户名，1=显示邮箱） |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 注册时间 |
| updated_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 更新时间 |

#### 3.2.2 邮箱验证码表 (email_codes)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | ID |
| email | TEXT | NOT NULL | 邮箱地址 |
| code | TEXT | NOT NULL | 6位数字验证码 |
| purpose | TEXT | NOT NULL | 用途（register/reset_password） |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 发送时间 |
| expires_at | DATETIME | NOT NULL | 过期时间（创建时间+1天） |
| used | INTEGER | DEFAULT 0 | 是否已使用（0=未使用，1=已使用） |

#### 3.2.3 登录会话表 (login_sessions)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 会话ID |
| user_id | INTEGER | FOREIGN KEY | 用户ID |
| login_time | DATETIME | DEFAULT CURRENT_TIMESTAMP | 登录时间 |
| logout_time | DATETIME | | 下线时间（可空） |
| ip_address | TEXT | NOT NULL | IP地址 |
| terminal | TEXT | NOT NULL | 终端类型（web/android/ios） |
| token | TEXT | NOT NULL | Token（关联多点登录） |

#### 3.2.4 聊天室表 (rooms)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 聊天室ID |
| name | TEXT | NOT NULL | 聊天室名称 |
| creator_id | INTEGER | FOREIGN KEY | 创始人用户ID |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| disbanded_at | DATETIME | | 解散时间（可空，为空表示未解散） |

#### 3.2.5 聊天室成员表 (room_members)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | ID |
| room_id | INTEGER | FOREIGN KEY | 聊天室ID |
| user_id | INTEGER | FOREIGN KEY | 用户ID |
| role | TEXT | DEFAULT 'member' | 角色（creator/admin/member） |
| status | TEXT | DEFAULT 'approved' | 状态（pending=待审批/approved=已通过/rejected=已拒绝/left=已离开） |
| joined_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 加入时间（审批通过时间） |
| left_at | DATETIME | | 离开时间（可空，为空表示还在群中） |
| applied_at | DATETIME | | 申请时间（可空） |

### 3.3 ER图

`
users (1) ────── (N) login_sessions
   │
   │ (creator)
   │            (1) rooms (1) ────── (N) room_members
   │                              │
   │                              │ (N)
   └──────────────────────────────┘ (user)
            email_codes (N) ────── (1) users
`

---

## 4. 接口详细设计

### 4.1 用户接口

#### 4.1.1 发送邮箱验证码
POST /api/send_code

请求：{ email: string, purpose: string }

purpose可选值：register（注册）, reset_password（重置密码）

响应200：{ success: true, message: 验证码已发送 }

响应400：{ detail: 邮箱格式错误（非chinaunicom.cn） }

响应400：{ detail: 邮箱已注册（register时） }

响应400：{ detail: 邮箱未注册（reset_password时） }

#### 4.1.2 用户注册
POST /api/register

请求：{ email: string, code: string, password: string }

响应200：{ id: 1, email: xxx@chinaunicom.cn, username: null, created_at: ... }

响应400：{ detail: 验证码错误或已过期 }

响应400：{ detail: 验证码已使用 }

#### 4.1.3 用户登录
POST /api/login

请求：{ email: string, password: string }

请求头：X-Forwarded-For（可选，用于获取真实IP）

请求头：User-Agent（用于识别终端类型）

响应200：{ access_token: eyJ..., token_type: bearer, user: {...}, session_id: 1 }

响应401：{ detail: 邮箱或密码错误 }

#### 4.1.4 用户登出
POST /api/logout

Header: Authorization: Bearer token

响应200：{ success: true }

#### 4.1.5 获取当前用户信息
GET /api/users/me
Authorization: Bearer token

响应200：{ id: 1, email: xxx@chinaunicom.cn, username: xxx, show_email: false, created_at: ... }

#### 4.1.6 更新用户信息
PUT /api/users/me
Authorization: Bearer token

请求：{ username?: string, show_email?: boolean }

响应200：{ id: 1, email: xxx@chinaunicom.cn, username: xxx, show_email: false }

#### 4.1.7 获取在线用户列表
GET /api/users/online
Authorization: Bearer token

响应200：[{ id: 1, email: xxx@chinaunicom.cn, username: xxx, show_email: false }]

### 4.2 聊天室接口

#### 4.2.1 创建聊天室
POST /api/rooms
Authorization: Bearer token

请求：{ name: string }

响应200：{ id: 1, name: 技术讨论组, creator_id: 1, created_at: ... }

#### 4.2.2 获取聊天室列表
GET /api/rooms
Authorization: Bearer token

响应200：[{ id: 1, name: 技术讨论组, member_count: 5, created_at: ..., disbanded_at: null }]

注：只返回未解散的聊天室

#### 4.2.3 获取聊天室详情
GET /api/rooms/{room_id}
Authorization: Bearer token

响应200：{ id: 1, name: 技术讨论组, creator_id: 1, creator_name: xxx, member_count: 5, created_at: ..., disbanded_at: null }

响应404：{ detail: 聊天室不存在或已解散 }

#### 4.2.4 解散聊天室
DELETE /api/rooms/{room_id}
Authorization: Bearer token

响应200：{ success: true }

响应403：{ detail: 只有创始人可以解散聊天室 }

#### 4.2.5 申请加入聊天室
POST /api/rooms/{room_id}/apply
Authorization: Bearer token

响应200：{ success: true, message: 申请已提交，等待创始人审批 }

响应400：{ detail: 已经是聊天室成员 }

响应400：{ detail: 聊天室已解散 }

#### 4.2.6 审批加入申请（创始人）
POST /api/rooms/{room_id}/approve
Authorization: Bearer token

请求：{ user_id: int, action: approve|reject }

响应200：{ success: true }

响应403：{ detail: 只有创始人可以审批 }

#### 4.2.7 获取待审批列表（创始人）
GET /api/rooms/{room_id}/pending
Authorization: Bearer token

响应200：[{ user_id: 1, username: xxx, applied_at: ... }]

#### 4.2.8 退出聊天室
POST /api/rooms/{room_id}/leave
Authorization: Bearer token

响应200：{ success: true }

#### 4.2.9 获取聊天室成员
GET /api/rooms/{room_id}/members
Authorization: Bearer token

响应200：[{ user_id: 1, username: xxx, role: creator, joined_at: ... }]

### 4.3 文件接口

#### 4.3.1 上传文件
POST /api/upload
Authorization: Bearer token
Content-Type: multipart/form-data

响应200：{ id: uuid, filename: xxx.jpg, content_type: image/jpeg, size: 1024000 }

#### 4.3.2 下载文件
GET /api/files/{file_id}
Authorization: Bearer token

响应：文件流

### 4.4 WebSocket 接口

#### 4.4.1 连接
ws://host:port/ws/chat?token=JWT_TOKEN

#### 4.4.2 消息格式
见 2.2.2 节

---

## 5. 错误处理设计

### 5.1 HTTP 错误码

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 400 | 请求参数错误 |
| 401 | 未认证/认证失败 |
| 403 | 无权限 |
| 404 | 资源不存在 |
| 413 | 文件过大 |
| 422 | 数据验证失败 |
| 500 | 服务器内部错误 |

### 5.2 业务错误码

| 错误码 | 说明 |
|--------|------|
| 1001 | 邮箱格式错误（非chinaunicom.cn） |
| 1002 | 邮箱已注册 |
| 1003 | 邮箱未注册 |
| 1004 | 邮箱或密码错误 |
| 1005 | 验证码错误或已过期 |
| 1006 | 验证码已使用 |
| 1007 | Token已过期 |
| 1008 | 无效的Token |
| 2001 | 聊天室不存在或已解散 |
| 2002 | 已经是聊天室成员 |
| 2003 | 申请已提交，待审批 |
| 2004 | 不是聊天室成员 |
| 2005 | 不是聊天室成员，无法查看 |
| 2006 | 只有创始人可以解散 |
| 2007 | 只有创始人可以审批 |
| 3001 | 接收者不存在 |
| 4001 | 文件类型不支持 |
| 4002 | 文件大小超过限制 |

---

## 6. 安全设计

### 6.1 认证与授权
- 密码使用bcrypt加密存储
- JWT Token认证，有效期24小时
- Token刷新机制
- WebSocket连接验证Token

### 6.2 输入校验
- 邮箱：必须以 @chinaunicom.cn 结尾
- 密码：6-20字符
- 用户名：可选，1-50字符
- 聊天室名称：1-50字符
- 消息内容：最大5000字符

### 6.3 文件安全
- 文件类型白名单校验
- 文件大小限制50MB
- 文件名UUID化防路径遍历
- 上传目录与应用目录隔离

### 6.4 终端识别
- 通过 User-Agent 识别终端类型（web/android/ios）
- 存入登录会话表用于审计

---

## 7. 性能与可靠性

### 7.1 性能优化
- WebSocket长连接复用
- 数据库索引优化

### 7.2 容错机制
- WebSocket断线自动重连
- 心跳保活检测(30秒间隔)
- 数据库连接池

### 7.3 监控与日志
- 请求日志记录
- 错误日志记录
- WebSocket连接状态监控
- 登录日志记录（时间、IP、终端）

---

## 8. 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-04 | 初始版本 |
| v1.1 | 2026-11-04 | 新增数据库设计章节，更新用户模块（邮箱绑定、验证码、多点登录），更新聊天室模块（加入审批、成员时间记录） |