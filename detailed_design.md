# 内网聊天室系统详细设计说明书

## 文档信息
- 版本：v3.3
- 日期：2026-12-11
- 状态：已同步当前实际实现

> 本文档已根据当前代码同步更新。
> 当前系统不设系统级管理员，也不提供“申请入群审批”和“邀请审批”流程。
> 群内权限由 `founder`（群主）、`admin`（群内管理员）、`member`（普通成员）三类角色控制。
> 公开聊天室可直接加入；不公开聊天室由群主或群内管理员邀请，被邀请人接受后加入。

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
         |  | (用户/聊天室/|   │ (附件文件) |     |
         |  |  消息/私聊)  |   │  (UPLOAD_DIR)|  |
         |  +----------+   +----------+     |
         +---------------------------------+
`

### 1.2 技术栈
- 后端：Python 3.13 + FastAPI
- ORM：SQLAlchemy 2.0
- 数据库：SQLite
- WebSocket：FastAPI WebSocket
- 认证：JWT (HS256) + bcrypt 密码哈希
- 文件存储：本地文件系统（流式写入，1MB 分块）
- 配置：Pydantic Settings（支持环境变量覆盖）
- 前端：Vue 3 + Vite 5 + Element Plus 2 + Pinia + Vue Router + axios
- 前端按需引入：`unplugin-vue-components` + `ElementPlusResolver`，组件、指令与样式随模板使用自动进入产物
- 前端工程化：ESLint 8 + Prettier，提供 `npm run lint` / `npm run build`
- 函数式 API（`ElMessage` / `ElMessageBox`）在主入口显式引入组件样式；`zh-cn` 语言包由根组件 `ElConfigProvider` 注入

---

## 2. 功能模块设计

### 2.1 用户模块 (Auth)
- 用户注册（邮箱+密码，可选昵称/头像；昵称为空时默认取邮箱 `@` 前内容）
- 用户登录（仅邮箱 + 密码；`username` 不作为登录标识）
- 获取/更新个人资料（GET/PUT /api/auth/me）
- JWT 令牌认证（默认 4 小时过期，可通过 `ACCESS_TOKEN_EXPIRE_MINUTES` 覆盖）

### 2.2 聊天室模块
- 创建聊天室
- 获取/修改聊天室信息
- 加入/退出聊天室（join/leave）
- 删除聊天室（仅群主或群内管理员，软删除）
- 成员列表查询（返回群内角色）
- 群主设置/取消群内管理员
- 群主或群内管理员邀请成员；被邀请人接受/拒绝邀请
- 最大成员数限制与成员数统计
- 成员数与当前在线人数展示
- 不提供入群申请、入群审批和邀请审批

### 2.3 私聊模块
- 通过 WebSocket 建立/加入私聊会话
- 发送私聊消息（WebSocket）
- 会话参与者权限校验
- 私聊消息以 JSONL 文件存储（`private_{小ID}-{大ID}.json`），数据库仅保留索引

### 2.4 文件模块
- 文件上传（流式写入，1MB 分块）
- 文件下载
- 文件类型校验（扩展名白名单）
- 文件大小限制（默认 100MB）
- 文件信息查询
- 安全头（X-Content-Type-Options: nosniff）

---

## 3. 数据库设计

### 3.1 表总览

| 表名 | 说明 |
|------|------|
| users | 用户表（含活跃状态/最后登录时间） |
| rooms | 聊天室表 |
| room_members | 聊天室成员关联表 |
| room_invites | 聊天室邀请记录表 |
| messages | 消息表（聊天室 + 私聊统一存放） |
| attachments | 文件附件表 |
| private_chats | 私聊会话表 |

> **当前实现说明**：消息以 JSONL 文件存储（`data/messages/room_{room_id}.json`、
> `private_{小ID}-{大ID}.json`），数据库 `messages` 表仅作为索引兼容现有功能。
> 文件（附件）在 `attachments` 表记录元数据，实际文件落在 `UPLOAD_DIR` 目录。

### 3.2 详细表结构

#### 3.2.1 users - 用户表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 用户ID |
| username | VARCHAR(50) | UNIQUE NOT NULL | 用户名（当前注册流程为邮箱） |
| password_hash | TEXT | NOT NULL | 密码哈希 |
| nickname | VARCHAR(50) | NOT NULL | 昵称 |
| avatar | VARCHAR(255) | DEFAULT '' | 头像 URL |
| email | VARCHAR(100) | DEFAULT '' | 邮箱（邮箱注册时与 username 一致，供后续验证码使用） |
| is_active | BOOLEAN | DEFAULT TRUE | 是否活跃（禁用 = False） |
| last_login | DATETIME | | 最后登录时间 |
| created_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 更新时间 |

**关联关系**：
- 一对多 → messages（sender_id）
- 多对多 → rooms（通过 room_members 中间表）
- 一对多 → private_chats（user1_id / user2_id）
- 一对多 → attachments（sender_id 概念延伸）

> 用户表不再包含系统级 `role` 字段；权限按聊天室成员角色判定。

#### 3.2.2 rooms - 聊天室表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 聊天室 ID |
| name | VARCHAR(100) | NOT NULL | 聊天室名称 |
| description | TEXT | DEFAULT '' | 聊天室描述 |
| type | VARCHAR(20) | DEFAULT 'group' | 类型（group/private） |
| owner_id | INTEGER | NOT NULL, FK = users.id | 所有者 ID |
| max_members | INTEGER | DEFAULT 200 | 最大成员数（可用环境变量覆盖默认值） |
| is_active | BOOLEAN | DEFAULT TRUE | 是否活跃（False = 关闭） |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | DATETIME | DEFAULT CURRENT_TIMESTAMP 自动更新 | 更新时间 |

**说明**：
- 成员关系通过 `room_members` 关联表维护（user_id, room_id, joined_at, role）
- 创建聊天室时自动将创建者加入成员表，并写入 `role='founder'`
- 群主角色固定；群内管理员由群主设置或取消
- 成员数上限检查在 `RoomService.join_room` 中使用 count 查询（避免加载全量成员）

**索引**：
- `(room_id, created_at)` 复合索引（消息按聊天室+时间排序）

#### 3.2.3 room_members - 聊天室成员关联表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| room_id | INTEGER | PRIMARY KEY, FK = rooms.id | 聊天室 ID |
| user_id | INTEGER | PRIMARY KEY, FK = users.id | 用户 ID |
| joined_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 加入时间 |
| role | VARCHAR(20) | DEFAULT 'member' | 群内角色：founder / admin / member |

**约束**：联合主键 (room_id, user_id)

**角色说明**：
- `founder`：群主，固定为房间 `owner_id`，可设置/取消管理员
- `admin`：群内管理员，可邀请成员、移除普通成员、修改房间、删除消息、置顶消息
- `member`：普通成员，可查看成员、发送消息、导出聊天记录

#### 3.2.3.1 room_invites - 聊天室邀请记录表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 邀请 ID |
| room_id | INTEGER | NOT NULL, FK = rooms.id | 聊天室 ID |
| inviter_id | INTEGER | NOT NULL, FK = users.id | 邀请人 ID |
| invitee_id | INTEGER | NOT NULL, FK = users.id | 被邀请人 ID |
| status | VARCHAR(20) | DEFAULT 'pending' | 状态：pending/accepted/rejected/canceled |

**约束**：UNIQUE(room_id, invitee_id)

**说明**：
- 仅群主或群内管理员可以创建邀请
- 同一房间对同一用户只保留一条记录；重复邀请会重置为 `pending`
- 邀请没有“待审批”状态；被邀请人接受后直接写入 `room_members`

#### 3.2.4 messages - 消息表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 消息 ID |
| room_id | INTEGER | NULLABLE, FK = rooms.id, indexed | 聊天室 ID（聊天室消息非空） |
| private_chat_id | INTEGER | NULLABLE, FK = private_chats.id, indexed | 私聊会话 ID（私聊消息非空） |
| sender_id | INTEGER | NOT NULL, FK = users.id, indexed | 发送者 ID |
| msg_type | VARCHAR(20) | DEFAULT 'text' | 消息类型：text/image/file/system/notice |
| content | TEXT | DEFAULT '' | 消息内容 |
| reply_to | INTEGER | DEFAULT 0 | 回复的消息 ID |
| is_pinned | BOOLEAN | DEFAULT FALSE, indexed | 是否置顶 |
| is_deleted | BOOLEAN | DEFAULT FALSE | 是否已删除 |
| mentions | TEXT | DEFAULT '[]' | 提及的用户 ID JSON 数组 |
| edit_history | TEXT | DEFAULT '[]' | 编辑历史 JSON 数组 |
| read_users | TEXT | DEFAULT '[]' | 已读用户 ID JSON 数组 |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP, indexed | 创建时间 |
| updated_at | DATETIME | DEFAULT CURRENT_TIMESTAMP 自动更新 | 更新时间 |

**说明**：
- 本表作为消息**索引**保留，实际聊天记录以 JSONL 文件为权威来源
- 聊天室消息和私聊消息统一存放在本表，通过 `room_id` / `private_chat_id` 区分
- JSONL 文件路径由 `ChatRecordService` 根据 `room_id` / 私聊双方 ID 计算
- 复合索引 `(room_id, created_at)` 支持聊天室历史消息的快速查询
- `is_deleted` 为软删除

#### 3.2.5 attachments - 文件附件表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 附件 ID |
| message_id | INTEGER | NOT NULL, FK = messages.id | 关联消息 ID |
| filename | VARCHAR(255) | NOT NULL | 保存的文件名（UUID 化） |
| original_name | VARCHAR(255) | NOT NULL | 原始文件名 |
| file_path | VARCHAR(500) | NOT NULL | 相对存储路径 |
| file_size | INTEGER | DEFAULT 0 | 文件大小（字节） |
| mime_type | VARCHAR(100) | DEFAULT '' | MIME 类型 |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 上传时间 |

#### 3.2.6 private_chats - 私聊会话表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 私聊会话 ID |
| user1_id | INTEGER | NOT NULL, FK = users.id | 用户 1（小 ID） |
| user2_id | INTEGER | NOT NULL, FK = users.id | 用户 2（大 ID） |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| is_active | BOOLEAN | DEFAULT TRUE | 是否活跃 |

**约束**：UNIQUE(user1_id, user2_id) — 两个用户之间只有一个私聊会话

**说明**：
- 会话创建时自动将两个用户 ID 按大小规范化（小在前），保证唯一约束的一致性

#### 3.2.7 login_sessions - 登录会话表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 会话 ID |
| session_id | VARCHAR(36) | UNIQUE NOT NULL | 会话唯一标识（UUID） |
| user_id | INTEGER | NOT NULL, FK = users.id | 用户 ID |
| username | VARCHAR(50) | NOT NULL | 用户名 |
| nickname | VARCHAR(50) | DEFAULT '' | 昵称 |
| ip | VARCHAR(50) | DEFAULT '' | 客户端 IP 地址 |
| terminal_type | VARCHAR(20) | DEFAULT 'pc' | 终端类型：pc / mobile |
| is_active | BOOLEAN | DEFAULT TRUE | 是否活跃（退出登录设置为 False） |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| last_seen_at | DATETIME | 可空 | 最近一次有效连接/心跳时间 |
| last_disconnected_at | DATETIME | 可空 | 该终端全部 WebSocket 断开的时间，作为离线宽限期起点 |
| expires_at | DATETIME | 可空 | 过期时间（默认 Token 过期时间，即 4 小时） |

**说明**：
- 登录成功后创建会话记录，`is_active` 默认 `True`，`expires_at` 默认 `now + ACCESS_TOKEN_EXPIRE_MINUTES` 分钟
- 登录时 `ip` 先按终端归一化规则处理再落库，同一 `(归一化 IP, terminal_type)` 的旧活跃会话会被置为 `False`
- WebSocket 建连成功及收到有效心跳时更新 `last_seen_at`，并清除 `last_disconnected_at`
- 房间/私聊 WebSocket 断开时，若该 `session_id` 仍有任意 WebSocket 连接，会话保持活跃；该终端全部连接断开后仅记录 `last_disconnected_at`，由后台同步在超过宽限期后置为 `False`
- 退出登录时立即将对应会话 `is_active` 置为 `False`
- 查询活跃会话时，`expires_at` 已过期的会话自动视为不活跃
- 同一用户可以有多个活跃会话（不同终端使用不同 `session_id`），互不影响

---

## 4. 消息与文件存储规则（当前实现）

> **核心设计要求**：聊天记录使用 JSONL 文件存储，不使用数据库保存聊天消息主体。
> 数据库仅保留消息索引（`messages` 表）用于支持搜索/置顶/已读等辅助功能，
> 实际聊天记录以 JSONL 文件为唯一权威来源（用于导出/清理/提醒）。

### 4.1 JSONL 消息文件存储

#### 文件命名规则

- 聊天室：`data/messages/room_{room_id}.json`
- 私聊：`data/messages/private_{小用户ID}-{大用户ID}.json`

#### 文件格式（JSONL）

- 每行一条 JSON 记录
- 字段：`msg_id`、`sender_id`、`sender_name`、`content`、`msg_type`、`timestamp`、`room_id`/`private_chat_id`、`attachments`

#### 实现模块

- `app/services/chat_record_service.py` — JSONL 写入/读取/统计/清理
- `app/utils/file_lock.py` — 跨平台文件锁（Windows msvcrt / POSIX fcntl）
- `app/utils/file_utils.py` — 路径构造、倒序读取、按时间过滤

消息发送时（`MessageService.send_message`、`FileService.upload_file`）会**同步写入 JSONL 文件**，
同时写入 `messages` 表作为索引兼容现有功能（搜索/置顶/已读等）。

### 4.2 消息索引表（兼容）

- `messages` 表（见 3.2.4）作为消息索引保留，用于兼容现有搜索/置顶/已读功能
- 消息主体仍以 JSONL 文件为权威来源

### 4.3 附件文件存储

#### 目录结构
```
{UPLOAD_DIR}/
├── files/
│   └── {room_id}/
│       └── {YYYY}/{MMDD}/
│           └── {uuid}.{ext}      ← 实际保存的文件（UUID 化，避免路径遍历）
```

#### 文件命名规则
- 实际文件名：`{uuid4-hex}.{ext}`（例如 `a3f8c1e2...9f0d.png`）
- `ext` 来自原始文件扩展名的小写形式，且必须在 `ALLOWED_EXTENSIONS` 白名单内
- 原始文件名（用户可控）保存在 `attachments.original_name` 字段，不参与文件系统路径

#### 文件元数据
文件上传成功后创建一条 `attachments` 记录，包含：
- `message_id`：关联的消息 ID（会自动创建一条 `msg_type=file` 的系统消息）
- `filename`：UUID 化文件名
- `original_name`：原始文件名
- `file_path`：相对 UPLOAD_DIR 的路径（如 `files/1/2026/1124/uuid.jpg`）
- `file_size` / `mime_type`：大小与 MIME 类型

### 4.4 并发控制

JSONL 文件写入在文件锁保护下执行（`FileLock`），防止多进程并发写入冲突。
附件文件写入采用 1MB 分块流式写入，避免大文件一次性读入内存。

## 5. API接口设计

> 以下为当前实际实现的 API 接口清单（由 OpenAPI schema 生成）。
> 原 v1.x 中描述的部分接口（邮箱验证码、入群申请、入群审批、私聊 REST 历史查询等）
> 在当前实现中未提供或已改为 WebSocket 方式，已在相应位置标注。

### 5.1 认证模块

#### 5.1.1 注册
- URL: POST /api/auth/register
- 认证: 无需
- 请求体: { username, password, nickname?, email?, avatar? }
- 响应 (201): { access_token, expires_in, user: UserResponse }
- 说明: 注册成功后直接返回 JWT Token
- `username` 使用邮箱账号；前端同时提交 `email`
- `email` 缺省时后端使用 `username`
- `nickname` 缺省时后端取邮箱 `@` 前内容
- 同一邮箱重复注册返回 400 `AUTH_001`
- 邮箱验证码登录为后续扩展；当前 `email` 字段为其预留数据基础

#### 5.1.2 登录
- URL: POST /api/auth/login
- 认证: 无需
- 请求体: { email, password, username? }
- 响应: { access_token, expires_in, user: UserResponse }
- 说明: 仅按 `email` 查找用户；兼容历史请求中的 `username`，但要求其与 `email` 一致，否则拒绝登录

#### 5.1.3 获取当前用户
- URL: GET /api/auth/me
- 请求头: Authorization: Bearer {token}
- 响应: UserResponse

#### 5.1.4 更新当前用户
- URL: PUT /api/auth/me
- 请求头: Authorization: Bearer {token}
- 请求体: UserUpdate（可更新 nickname / email / avatar / password）
- 响应: UserResponse

#### 5.1.5 刷新当前终端 Token
- URL: POST /api/auth/refresh
- 请求头: Authorization: Bearer {token}
- 响应: { access_token, expires_in, user: UserResponse }
- 说明: 必须携带包含有效 `session_id` 的 Token；刷新后沿用同一登录会话

#### 5.1.6 活跃会话列表
- URL: GET /api/sessions/active
- 请求头: Authorization: Bearer {token}
- 响应: 按用户聚合的活跃会话数组；每项含 `user_id / username / nickname / is_online / terminal_count / terminals`
- 说明: 终端按 `(归一化 IP, terminal_type)` 去重；查看本人终端返回完整 IP，查看他人终端返回脱敏 IP

#### 5.1.7 获取指定用户的终端详情
- URL: GET /api/sessions/active/{user_id}/terminals
- 请求头: Authorization: Bearer {token}
- 响应: 该用户去重后的终端数组（含 `ip`、`terminal_type`、`connected_at`）
- 说明: 用户无活跃会话时返回 404

#### 5.1.8 退出当前终端
- URL: POST /api/sessions/logout
- 请求头: Authorization: Bearer {token}
- 请求体: { session_id? }
- 说明: 携带 `session_id` 时只失效该登录会话并仅关闭对应 WebSocket；不携带时退出全部终端；`session_id` 与 Token 不匹配或不属于当前用户时返回 401

### 5.2 聊天室模块

#### 5.2.1 聊天室列表
- URL: GET /api/rooms
- 请求头: Authorization: Bearer {token}
- 参数: skip?=0, limit?=50
- 响应: [RoomResponse]
- 响应字段包含 `member_count`（成员总数）和 `online_count`（当前连接房间 WebSocket 的在线人数）
- 公开房间全员可见；不公开房间仅成员可见

#### 5.2.2 创建聊天室
- URL: POST /api/rooms
- 请求头: Authorization: Bearer {token}
- 请求体: { name, description?, type?, max_members? }
- 响应 (201): RoomResponse
- 说明: 创建者自动加入成员表
- `type=group` 表示公开聊天室，所有用户可加入且列表可见
- `type=private` 表示不公开聊天室，仅成员可见，非成员不可通过 join 直接加入

#### 5.2.3 获取聊天室详情
- URL: GET /api/rooms/{room_id}
- 请求头: Authorization: Bearer {token}
- 响应: RoomResponse

#### 5.2.4 更新聊天室
- URL: PUT /api/rooms/{room_id}
- 请求头: Authorization: Bearer {token}
- 请求体: { name?, description?, max_members?, is_active? }
- 响应: RoomResponse
- 说明: 仅群主或群内管理员可修改

#### 5.2.5 删除聊天室
- URL: DELETE /api/rooms/{room_id}
- 请求头: Authorization: Bearer {token}
- 响应: { message: "删除成功" }
- 说明: 仅群主或群内管理员可删除（软删除，将 `is_active` 置为 `False`）

#### 5.2.6 加入聊天室
- URL: POST /api/rooms/{room_id}/join
- 请求头: Authorization: Bearer {token}
- 响应: { message: "加入成功" }
- 说明: 公开房间所有用户可直接加入；不公开房间仅群主/群内管理员可直接加入，其他用户需接受邀请后加入；已满员返回 409（`ROOM_004`）
- 不提供“申请入群”接口，也不存在管理员审批加入流程

#### 5.2.6.1 获取可邀请用户
- URL: GET /api/rooms/invitable-users
- 请求头: Authorization: Bearer {token}
- 响应: [RoomMemberResponse]
- 说明: 返回当前用户有权邀请的用户；当前用户必须是至少一个房间的群主或群内管理员；排除自己及已成为相关房间成员的用户

#### 5.2.6.2 创建房间邀请
- URL: POST /api/rooms/{room_id}/invites
- 请求头: Authorization: Bearer {token}
- 请求体: { invitee_id }
- 响应 (201): RoomInviteResponse
- 说明: 仅群主或群内管理员可邀请；在线离线用户均可邀请；同一房间同一被邀请人只保留一条记录，重复邀请会重置为 pending
- 邀请由被邀请人本人接受/拒绝，不需要管理员二次审批

#### 5.2.6.3 获取我的待处理邀请
- URL: GET /api/rooms/invites
- 请求头: Authorization: Bearer {token}
- 响应: [RoomInviteResponse]
- 说明: 返回当前用户所有 pending 邀请，包含房间名和邀请人昵称

#### 5.2.6.4 同意邀请
- URL: POST /api/rooms/invites/{invite_id}/accept
- 请求头: Authorization: Bearer {token}
- 响应: { message: "已加入聊天室" }
- 说明: 校验被邀请人、pending 状态、房间有效性和人数；同意后加入成员表

#### 5.2.6.5 拒绝邀请
- URL: POST /api/rooms/invites/{invite_id}/reject
- 请求头: Authorization: Bearer {token}
- 响应: { message: "已拒绝邀请" }
- 说明: 仅被邀请人可拒绝；拒绝后不加入房间

#### 5.2.7 退出聊天室
- URL: POST /api/rooms/{room_id}/leave
- 请求头: Authorization: Bearer {token}
- 响应: { message: "退出成功" }
- 说明: 房间所有者不能退出（需先转让/删除）

#### 5.2.8 获取成员列表
- URL: GET /api/rooms/{room_id}/members
- 请求头: Authorization: Bearer {token}
- 响应: [RoomMemberResponse]
- 响应字段包含 `role`：`founder`（群主）/ `admin`（群内管理员）/ `member`（普通成员）

#### 5.2.9 导出聊天室聊天记录
- URL: GET /api/rooms/{room_id}/export
- 请求头: Authorization: Bearer {token}
- 响应: 文本文件下载（txt, UTF-8, CRLF 换行）
- 说明: 要求聊天室成员、群主或群内管理员；从 `data/messages/room_{room_id}.json` 读取并导出行格式化文本

### 5.3 消息模块

#### 5.3.1 发送消息
- URL: POST /api/messages
- 请求头: Authorization: Bearer {token}
- 请求体: { room_id, msg_type?, content?, reply_to? }
- 响应 (201): MessageResponse
- 说明: 要求当前用户是该聊天室成员

#### 5.3.2 获取聊天室历史消息
- URL: GET /api/messages/room/{room_id}
- 请求头: Authorization: Bearer {token}
- 参数: skip?=0, limit?=100
- 响应: [MessageResponse]

#### 5.3.3 搜索消息
- URL: GET /api/messages/search
- 请求头: Authorization: Bearer {token}
- 参数: room_id (required), keyword?, sender_id?, msg_type?, page?=1, page_size?=50
- 响应: [MessageResponse]

#### 5.3.4 删除消息
- URL: DELETE /api/messages/{message_id}
- 请求头: Authorization: Bearer {token}
- 响应: { message: "删除成功" }
- 说明: 发送者本人或该聊天室群主/群内管理员可删除（软删除）

#### 5.3.5 置顶/取消置顶消息
- URL: POST /api/messages/{message_id}/pin
- 请求头: Authorization: Bearer {token}
- 响应: { message: "操作成功" }
- 说明: 聊天室群主或群内管理员可操作

#### 5.3.6 上传文件
- URL: POST /api/messages/upload
- 请求头: Authorization: Bearer {token}
- 请求体: multipart/form-data (file, room_id)
- 响应: { message: "上传成功", file: original_name }
- 说明: 流式写入（1MB 分块），需为聊天室成员

#### 5.3.7 获取文件信息
- URL: GET /api/messages/files/{attachment_id}/info
- 请求头: Authorization: Bearer {token}
- 响应: { id, original_name, file_size, mime_type, file_path, exists }

#### 5.3.8 下载文件
- URL: GET /api/messages/files/{attachment_id}/download
- 请求头: Authorization: Bearer {token}
- 响应: 文件二进制 (attachment)
- 说明: 响应带 X-Content-Type-Options: nosniff 安全头

#### 5.3.9 导出私聊聊天记录
- URL: GET /api/private/{target_user_id}/export
- 请求头: Authorization: Bearer {token}
- 响应: 文本文件下载（txt, UTF-8, CRLF 换行）
- 说明: 要求当前用户与 `target_user_id` 之间存在私聊会话且为参与者；
  从 `data/messages/private_{小ID}-{大ID}.json` 读取并导出行格式化文本

### 5.4 群内管理模块

> 当前系统不提供 `/api/admin/*` 系统管理员接口，也不存在用户级 `role` 字段。
> 以下权限均以“当前用户在该聊天室中的角色”为准。

#### 5.4.1 移除成员
- URL: DELETE /api/rooms/{room_id}/members/{user_id}
- 请求头: Authorization: Bearer {token}
- 响应: { message: "已移除成员" }
- 说明: 群主或群内管理员可操作；不能移除群主；群内管理员不能移除其他管理员

#### 5.4.2 设置/取消群内管理员
- URL: PUT /api/rooms/{room_id}/members/{user_id}/role
- 请求头: Authorization: Bearer {token}
- 请求体: { role: "admin" | "member" }
- 响应: RoomMemberResponse
- 说明: 仅群主可操作；群主角色固定，不能修改；目标用户必须是该聊天室成员

### 5.5 系统

#### 5.5.1 健康检查
- URL: GET /api/health
- 认证: 无需
- 响应: { status: "ok", version }

### 5.6 WebSocket 接口

#### 5.6.1 聊天室 WebSocket
- URL: WS /ws/room/{room_id}?token={token}
- 说明: 实时接收/发送聊天室消息、心跳、在线人数等

#### 5.6.2 私聊 WebSocket
- URL: WS /ws/private/{private_chat_id}?token={token}
- 说明: 实时接收/发送私聊消息、心跳

#### 5.6.3 兼容旧版 WebSocket
- URL: WS /ws/{room_id}?token={token}
- 说明: 旧版前端兼容路径，行为与 5.6.1 一致

#### 5.6.4 全局通知 WebSocket
- URL: WS /ws/notifications?token={token}
- 说明: 登录用户打开应用后常连；不绑定房间/私聊，用于在侧边栏等页面接收新消息通知
- 推送格式: `{"type": "new_message_notification", "message": {...MessageResponse...}}`
- 收到后前端按 `message.room_id` / `message.private_chat_id` + `message.sender_id` 累加未读计数

#### 5.6.5 连接欢迎消息与心跳协议

所有 WebSocket 连接建立后只向当前连接发送 `connected`：

```json
{
  "type": "connected",
  "user_id": 22,
  "room_id": 5,
  "private_chat_id": null,
  "conn_id": 140234567890,
  "online_count": 3
}
```

通知通道额外携带 `"channel": "notifications"`，房间/私聊连接的原 `connected` 字段保持不变。

- `conn_id` 由服务端根据连接对象生成，用于区分同一用户的多条连接
- 客户端心跳发送 `{"type":"ping"}` 或 `{"type":"ping","conn_id":<服务端值>}`
- 服务端始终以当前连接作用域中的 `conn_id` 为准，不信任客户端传入值；仅刷新该连接的 `last_pong`
- 心跳超时只清理对应连接，不影响同一用户的其他终端

#### WebSocket 消息类型

| type | 方向 | 说明 |
|------|------|------|
| `ping` | C→S | 心跳请求，服务端返回 `pong` |
| `pong` | C→S | 客户端心跳确认 |
| `typing` | C→S | 输入中状态通知（广播给房间） |
| `stop_typing` | C→S | 停止输入通知 |
| `read` | C→S | 已读回执 |
| `new_message` | S→C | 新消息广播（含聊天室/私聊） |
| `private_message` | C→S | 私聊消息别名（兼容旧版） |
| `edit_message` | C→S | 编辑消息 |
| `delete_message` | C→S | 删除消息 |
| `pin_message` | C→S | 置顶/取消置顶 |
| `join_room` | C→S | 加入房间通知 |
| `leave_room` | C→S | 离开房间通知 |
| `message_deleted` | S→C | 消息已删除广播 |
| `message_pinned` | S→C | 消息已置顶广播 |
| `connected` | S→C | 连接成功欢迎消息 |
| `new_message_notification` | S→C | 全局未读通知（`/ws/notifications` 推送） |
| `error` | S→C | 错误消息 |

WebSocket 关闭码：

| 关闭码 | 场景 |
|--------|------|
| 4001 | 无效 Token、Token 缺少用户信息、用户不存在、登录会话失效/过期、会话与 Token 不匹配 |
| 4003 | 非房间成员、非私聊参与者 |
| 4004 | 房间不存在、私聊会话不存在 |

## 6. 错误码设计

### 6.1 HTTP 状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 201 | 创建成功 |
| 400 | 请求参数错误 / 业务逻辑错误 |
| 401 | 未认证 / Token 无效 |
| 403 | 无权限 |
| 404 | 资源不存在 |
| 409 | 资源冲突（如聊天室人数已满） |
| 422 | Pydantic 数据验证失败 |
| 500 | 服务器内部错误 |

### 6.2 业务错误码（服务层 error_code）

当前实现通过 Services 层抛出 `ServiceError(message, error_code)`，
由 API 层转换为 HTTP 状态码（通常 4xx）。

| 模块 | 错误码 | 说明 | HTTP 状态 |
|------|--------|------|-----------|
| 认证 | `AUTH_001` | 用户名已存在 / 邮箱已注册 / 注册失败 | 400 |
| 认证 | `AUTH_002` | 用户名/邮箱或密码错误 | 401 |
| 聊天室 | `ROOM_002` | 聊天室不存在或已关闭 | 404 |
| 聊天室 | `ROOM_003` | 不是聊天室成员 / 无权修改 | 403 |
| 聊天室 | `ROOM_004` | 聊天室人数已满 | 409 |
| 聊天室 | `ROOM_005` | 群主不能退出 / 不能移除群主 | 400 |
| 聊天室 | `ROOM_006` | 用户不存在 | 400 |
| 聊天室 | `ROOM_007` | 用户已是聊天室成员 | 400 |
| 聊天室 | `ROOM_008` | 邀请不存在或无权操作 | 404 |
| 聊天室 | `ROOM_009` | 邀请已处理 | 400 |
| 聊天室 | `ROOM_010` | 无效的成员角色 | 400 |
| 聊天室 | `ROOM_011` | 该用户不在聊天室中 | 400 |
| 消息 | `MSG_001` | 聊天室不存在或已关闭 | 404 |
| 消息 | `MSG_002` | 不是该聊天室成员 / 私聊参与者校验失败 | 403 |
| 消息 | `MSG_003` | 消息不存在 | 404 |
| 消息 | `MSG_004` | 无权删除/置顶消息 | 403 |
| 消息 | `MSG_005` | 私聊会话不存在 / 必须指定聊天室或私聊 | 400 |
| 文件 | `FILE_001` | 聊天室不存在或已关闭 | 404 |
| 文件 | `FILE_002` | 不是聊天室成员 / 无权访问文件 | 403 |
| 文件 | `FILE_003` | 不支持的文件类型 | 400 |
| 文件 | `FILE_004` | 文件大小超出限制 | 400 |
| 文件 | `FILE_005` | 文件不存在 | 404 |

> 系统已移除 `/api/admin/*` 与 `ADMIN_*` 错误码。群管理越权统一返回 `ROOM_003`，角色非法返回 `ROOM_010`。

---

## 7. 安全设计

### 7.1 认证与授权

- 密码使用 bcrypt 哈希存储（`passlib[bcrypt]`）
- 单 JWT Token 认证（HS256 + SECRET_KEY），默认 240 分钟过期
- `SECRET_KEY` 可通过环境变量注入（生产环境必须设置，默认值仅用于开发）
- WebSocket 连接通过 token query parameter 验证

### 7.2 输入校验

- 用户名：必填，最长 50 字符
- 昵称：必填，最长 50 字符（`UserCreate.nickname` 支持 `max_length`）
- 邮箱：可选，`EmailStr` 校验（需要 `email-validator`）
- 密码：注册时必填，长度校验在 schema 中约束
- 聊天室名称：1-100 字符
- 消息内容：文本消息
- 分页参数：`limit` 有最大值约束（如消息 `le=200`）

### 7.3 文件安全

- 扩展名白名单校验（`ALLOWED_EXTENSIONS`），已排除浏览器可渲染类型（svg/html/js/py 等）
- 文件大小限制：默认 100MB（`MAX_UPLOAD_SIZE`，可用环境变量覆盖）
- 文件名 UUID 化（`{uuid}.{ext}`），防路径遍历
- 流式写入（1MB 分块），避免大文件 OOM
- 下载响应带 `X-Content-Type-Options: nosniff` 安全头
- `FileService.get_file_url` 校验聊天室成员或群主/群内管理员权限后才返回文件信息

### 7.4 中间件

- 请求日志中间件：记录请求日志
- 全局异常中间件：将自定义业务异常兜底为 4xx
- 速率限制中间件：内存实现（60/min 默认，10/min 认证接口），定期清理 `_records`

### 7.5 部署注意事项

- 多实例/多进程部署时，内存版速率限制不共享 → 生产建议使用 Redis 等共享存储
- 静态文件 `/static` 仅挂载 `UPLOAD_DIR`，且扩展名白名单已排除可执行/可渲染文件

## 8. 聊天交互过程（当前实现）

> 聊天记录以 JSONL 文件存储（`data/messages/`），交互流程基于 REST API + WebSocket。
> 发送消息时 **同步写入 JSONL 文件** 和 `messages` 索引表。

### 8.1 聊天室消息流程

```
发送者 (REST / WS)                    FastAPI 服务                         聊天室成员
     |                                      |                                    |
     |--- POST /api/messages              -->|                                    |
     |--- WS new_message (也可走 WS)       -->|                                    |
     |                                      |--- 1. 验证聊天室成员资格              |
     |                                      |--- 2. 写入 JSONL 聊天记录文件          |
     |                                      |       + 写入 messages 索引表          |
     |                                      |--- 3. (WS) broadcast new_message --> | 
     |<--- 201 MessageResponse            ---|                                    |
```

### 8.2 私聊消息流程

```
发送者 (WS)                        FastAPI 服务                           接收者
     |                                      |                                    |
     |--- WS private_message             -->|                                    |
     |                                      |--- 1. 验证私聊参与者                 |
     |                                      |--- 2. 创建/复用 private_chat         |
     |                                      |--- 3. 写入 messages 表               |
     |                                      |--- 4. WS push new_message      --> |
     |<--- 消息已写入                    ---|                                    |
```

### 8.3 查看历史消息

```
用户打开聊天室
        │
        ▼
GET /api/messages/room/{room_id}?skip=&limit=
        │
        ▼
SQL 查询：SELECT * FROM messages WHERE room_id=? AND is_deleted=0
        ORDER BY created_at DESC LIMIT ? OFFSET ?
        │
        ▼
SQLAlchemy joinedload(Message.sender) 联合加载发送者信息
        │
        ▼
返回 [MessageResponse]
```

#### 性能说明

- 复合索引 `(room_id, created_at)` 支持聊天室历史消息的分页查询
- `is_deleted` 过滤为软删除，不真正删除记录
- `limit` 参数有上限（默认 100，最大 200），防止大结果集

---

## 9. 清理/保留机制（当前实现）

### 9.1 配置项

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `AUTO_CLEANUP_ENABLED` | `true` | 是否启用自动清理 |
| `CLEANUP_CHECK_INTERVAL_HOURS` | `2` | 清理/提醒检查间隔（小时） |
| `CLEANUP_HOUR` | `3` | 每日清理执行时间（凌晨3点起可执行） |
| `RETENTION_DAYS` | `2` | 保留天数（超过此天数会删除） |
| `WARN_BEFORE_EXPIRE_MINUTES` | `60` | 到期前提前提醒时长（分钟） |

### 9.2 到期提醒流程

后台定时任务（每 `CLEANUP_CHECK_INTERVAL_HOURS` 小时执行一次）：

1. 扫描 `data/messages/*.json` 文件
2. 读取每个文件的最新消息时间戳
3. 计算剩余时间：`expires_at = latest_ts + RETENTION_DAYS`
4. 若 `0 < 剩余时间 <= WARN_BEFORE_EXPIRE_MINUTES`，推送 `retention_warning`

提醒消息格式（WebSocket `system_notice`）：
```json
{
  "type": "system_notice",
  "sub_type": "retention_warning",
  "chat_type": "room" | "private",
  "chat_id": 5,
  "content": "当前聊天记录将在 X 分钟后过期，请及时导出需要保存的内容",
  "retention_days": 2,
  "expires_at": "2026-11-26T03:00:00+00:00"
}
```

### 9.3 清理流程

后台定时任务（凌晨3点起可执行）：

1. 扫描 `data/messages/*.json` 文件
2. 若最新消息时间超过 `RETENTION_DAYS`，删除文件
3. 删除后推送 `cleanup_notification` 通知

清理通知格式（WebSocket `system_notice`）：
```json
{
  "type": "system_notice",
  "sub_type": "cleanup_notification",
  "chat_type": "room" | "private",
  "chat_id": 5,
  "content": "当前聊天记录因已超过保留期限（2 天）已被自动清理",
  "retention_days": 2
}
```

### 9.4 当前状态

| 功能 | 状态 |
|------|------|
| 自动清理定时任务 | ✅ 已实现（`cleanup_service.py`，每2小时检查） |
| 到期提醒 | ✅ 已实现（`retention_warning` 通过 WS 推送） |
| 清理通知 | ✅ 已实现（`cleanup_notification` 通过 WS 推送） |
| 导出聊天记录 | ✅ 已实现：`GET /api/rooms/{room_id}/export`、`GET /api/private/{target_user_id}/export` |
| 消息保留策略 | `RETENTION_DAYS` 默认 2 天 |

## 10. 性能与可靠性

### 10.1 性能优化

- WebSocket 长连接复用（心跳/在线状态/消息推送）
- SQL 复合索引 `(room_id, created_at)` 支持聊天室历史快速分页
- 批量成员数查询 `get_room_member_counts`（避免 N+1）
- 用户搜索下沉到 SQL `LIKE`（不在 Python 层过滤）
- 认证接口速率限制（10/min）、默认接口 60/min

### 10.2 容错机制

- WebSocket 断线自动重连（前端默认 3s 重试，可通过 `VITE_WS_RECONNECT_INTERVAL_MS` 覆盖）
- 心跳保活检测：客户端默认每 25s 发送 `ping`，服务端默认每 45s 检查一次，连接 60s 无心跳判超时
- 登录会话离线宽限期默认 180s，后台每 70s 按 `session_id` 同步一次；全部时长均集中在后端 Settings 与前端 `realtimeConfig.js`
- 全局异常中间件：自定义业务异常兜底为 4xx
- 文件上传流式写入（1MB 分块），失败时不会留下不完整大文件
- 消息软删除（`is_deleted`），不真正删除记录

### 10.3 监控与日志

- 请求日志中间件（`RequestLogMiddleware`）：记录 API 请求
- 错误日志：`logger.error(..., exc_info=True)` 记录异常堆栈
- WebSocket 连接状态通过 `manager.py` 管理
- 速率限制中间件：内存字典，定期清理过期记录

---

## 11. 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-04 | 初始版本 |
| v1.1 | 2026-11-04 | 新增数据库设计章节，更新用户模块 |
| v1.4 | 2026-11-04 | 统一聊天记录存储方案（原设计为 JSONL 文件存储） |
| v2.0 | 2026-11-24 | **评审后更新**：API 路由全部走 services、WS 统一委托服务层、移除旧 file_storage、安全修复（扩展白名单收紧、nosniff 头）、配置支持环境变量覆盖、速率限制清理、认证支持用户名/邮箱登录 |
| v2.1 | 2026-11-24 | **恢复 JSONL 文件存储**（核心设计要求）：新增 `chat_record_service.py`、跨平台 `file_lock.py`，消息发送时同步写入 `data/messages/*.json` 文件 |
| v2.2 | 2026-11-24 | **新增导出接口 + 清理机制**：`GET /api/rooms/{room_id}/export`、`GET /api/private/{target_user_id}/export`；新增 `cleanup_service.py`（每2小时检查、凌晨3点清理、到期提醒、清理通知） |
| v2.3 | 2026-12-02 | **前端 review 修复（F-01~F-16）**：修复 API 路径不匹配、后端补 `DELETE /api/rooms/{room_id}`、增加 Nginx 生产部署参考、删除废弃文件（chat store/axios），统一 snake_case 字段命名、聊天历史分页与无限滚动、样式合并、vite ESM 兼容 |
| v2.4 | 2026-12-03 | **多终端登录 + 私聊功能**：新增 `login_sessions` 表、`GET /api/sessions/active`、WebSocket 多连接、`GET /api/private/{id}` 私聊会话、`PrivateChat.vue` 私聊页面 |
| v2.5 | 2026-12-08 | **会话生命周期管理**：`expires_at` 过期判断、JWT 携带 `session_id`、WS 连接关联会话状态同步、退出登录失效会话 |
| v2.6 | 2026-12-11 | **全局未读通知**：新增 `/ws/notifications` 常连通知通道、`new_message_notification` 推送、前端隐藏 Tab 角标提示 |
| v2.7 | 2026-12-11 | **聊天室公开性与邀请机制**：公开房间自由加入；不公开房间仅创建者邀请、被邀请人同意后加入且仅成员可见；新增 `room_invites` 表与邀请 API |
| v2.8 | 2026-12-11 | **邮箱注册与房间管理体验**：注册改为邮箱账号、昵称默认取邮箱前缀；用户列表支持昵称/邮箱显示切换；房间列表显示成员数/在线数；创建者可从侧边栏删除房间；创建后自动进入房间 |
| v2.9 | 2026-12-11 | **登录身份收敛**：登录明确为邮箱唯一标识；`username` 仅作为兼容字段且必须与邮箱一致；前端登录表单改为提交 `email/password` |
| v3.0 | 2026-12-11 | **多终端会话去重与展示**：会话按 `(归一化IP, terminal_type)` 去重，本机回环/IPv6 映射地址归一；重复登录保留最新记录；退出时精确失效当前会话；侧边栏终端列表修复遮挡；测试用例并入 `tests/` 目录 |
| v3.1 | 2026-12-11 | **登录会话在线状态可靠性**：服务启动清理残留假在线会话；后台 70 秒同步数据库会话与 WebSocket 连接；断线保留宽限期；心跳精确返回 `conn_id`；全局通知连接恢复对应会话 |
| v3.2 | 2026-12-11 | **实时状态与前端构建收敛**：会话在线改为 `last_disconnected_at` 起算 180 秒宽限期并按 `session_id` 粒度同步；心跳时序统一配置并精确到连接；Element Plus 改按需引入，补齐 ESLint 配置，构建移除大 chunk 警告 |
| v3.3 | 2026-12-11 | **群内角色与邀请收敛**：移除系统级管理员与 `/api/admin/*`；`room_members` 增加 `founder/admin/member` 角色；群主可设置/取消管理员；群主或管理员可邀请成员；不提供入群申请、入群审批与邀请审批；同步接口、错误码、界面与架构章节 |

## 12. 界面设计与交互说明

> 本章以 `demo/` 目录下的前端原型为参考，描述各页面的布局结构、交互流程及其依赖的后端 API 和数据表。开发时应以此作为前后端联调的界面依据。

### 12.1 界面总览

| 页面 | 访问路径/触发方式 | 对应 demo 文件 | 状态 |
|------|------------------|----------------|------|
| 登录/注册页 | 未登录时默认展示 | `index.html` → `#auth-page` | ✅ 已实现 |
| 欢迎页（默认） | 登录后，未选择会话时展示 | `index.html` → `#welcome-panel` | ✅ 已实现 |
| 在线用户列表 | 侧边栏「用户列表」标签 | `index.html` → `#users-panel` | ✅ 已实现 |
| 聊天室列表 | 侧边栏「聊天室」标签 | `index.html` → `#rooms-panel` | ✅ 已实现 |
| 私聊窗口 | 点击在线用户 | `index.html` → `#private-chat-panel` | ✅ 已实现 |
| 聊天室窗口 | 点击聊天室 | `index.html` → `#room-chat-panel` | ✅ 已实现 |
| 创建聊天室弹窗 | 点击聊天室列表「+」按钮 | `index.html` → `#create-room-modal` | ✅ 已实现 |

###12.2 登录/注册页

####12.2.1 布局结构

```
┌─────────────────────────────────────┐
│       渐变背景色                     │
│   ┌─────────────────────────┐       │
│   │      内网聊天室          │       │
│   │                         │       │
│   │   [登录] [注册]          │       │
│   │                         │       │
│   │  ┌─────────────────┐    │       │
│   │  │ 邮箱输入框        │    │       │
│   │  └─────────────────┘    │       │
│   │  ┌─────────────────┐    │       │
│   │  │ 密码输入框        │    │       │
│   │  └─────────────────┘    │       │
│   │                         │       │
│   │   [      登 录       ]  │       │
│   └─────────────────────────┘       │
└─────────────────────────────────────┘
```

- **背景**: 渐变色（`linear-gradient(135deg, #667eea, #764ba2)`）
- **容器**: 居中白色卡片，圆角 12px
- **标签切换**: 「登录」/「注册」两个标签页，激活态下划线/高亮

####12.2.2 登录表单

| 字段 | 类型 | 验证规则 | 对应 API |
|------|------|----------|----------|
| 邮箱 | `input[type=email]` | 必填，邮箱格式 | `POST /api/auth/login` |
| 密码 | `input[type=password]` | 必填 | `POST /api/auth/login` |
| 提交按钮 | `button[type=submit]` | — | — |

####12.2.3 注册表单

| 字段 | 类型 | 验证规则 | 对应 API |
|------|------|----------|----------|
| 邮箱 | `input[type=email]` | 必填，邮箱格式 | `POST /api/auth/register` |
| 密码 | `input[type=password]` | 必填，6-20位 | `POST /api/auth/register` |
| 确认密码 | `input[type=password]` | 必填，与密码一致 | `POST /api/auth/register` |
| 昵称 | `input[type=text]` | 选填；为空时默认取邮箱 `@` 前内容 | `POST /api/auth/register` |
| 提交按钮 | `button[type=submit]` | — | — |

####12.2.4 交互流程

1. 页面加载时，默认展示"登录"标签
2. 用户切换标签时，登录/注册表单切换显示，高亮标签切换
3. 登录成功 → 隐藏 `#auth-page`，显示 `#main-page`
4. 注册成功 → 自动切换到登录标签（或自动登录）

####12.2.5 依赖的 API

| API | 用途 |
|-----|------|
| `POST /api/auth/register` | 注册新用户 |
| `POST /api/auth/login` | 邮箱密码登录 |
| `POST /api/auth/code` | 发送验证码（扩展用） |
| `POST /api/auth/code-login` | 验证码登录（扩展用） |

####12.2.6 依赖的数据表

- `users` — 用户注册、登录验证
- `login_sessions` — 登录成功后创建会话记录

---

###12.3 主界面布局

####12.3.1 整体结构

```
┌──────────────────────────────────────────────┐
│  ┌──────────────┐  ┌────────────────────────┐│
│  │  用户信息      │  │  聊天窗口标题栏         ││
│  │  [头像] 张三   │  │  [返回] 李四  ⋮        ││
│  │  ● 在线  🚪    │  │                        ││
│  ├──────────────┤  │                        ││
│  │ [用户列表][聊天室]│  │  消息列表              ││
│  ├──────────────┤  │  ┌────────────────┐    ││
│  │ 在线用户 4     │  │  │  [头像] 李四    │    ││
│  │ ● 李四        │  │  │  你好！         │    ││
│  │ ● 王五        │  │  │  10:30          │    ││
│  │ ● 赵六        │  │  └────────────────┘    ││
│  │ ○ 孙七        │  │  ┌────────────────┐    ││
│  │              │  │  │  [头像] 我      │    ││
│  │              │  │  │  你好，我想...   │    ││
│  │              │  │  │  10:31          │    ││
│  │              │  │  └────────────────┘    ││
│  │              │  │                        ││
│  │              │  │  ──────────────────    ││
│  │              │  │  📎 输入消息... [发送]  ││
│  └──────────────┘  └────────────────────────┘│
└──────────────────────────────────────────────┘
```

- **布局**: 左侧固定宽度侧边栏（280px）+ 右侧自适应聊天区域
- **侧边栏**: 顶部用户信息、中间标签切换、下方列表内容
- **聊天区域**: 标题栏 + 消息列表 + 输入栏

####12.3.2 设计规格

| 元素 | 规格 |
|------|------|
| 侧边栏宽度 | 280px |
| 顶部标题栏高度 | 60px |
| 输入栏高度 | 自适应，最小 48px |
| 消息气泡最大宽度 | 70% |
| 气泡圆角 | 8px |
| 气泡内边距 | 10px |
| 用户头像尺寸 | 36px（侧边栏）、32px（消息列表） |

####12.3.3 颜色方案

| 用途 | 色值 |
|------|------|
| 主色（按钮/自己消息/选中态） | `#409eff` |
| 成功/在线 | `#67c23a` |
| 警告 | `#e6a23c` |
| 危险/错误 | `#f56c6c` |
| 信息/离线 | `#909399` |
| 主文字 | `#303133` |
| 常规文字 | `#606266` |
| 次要文字 | `#909399` |
| 边框 | `#dcdfe6` |
| 页面背景 | `#f5f7fa` |
| 对方消息气泡 | `#e9e9e9`（灰色） |
| 自己消息气泡 | `#409eff`（蓝色，白色文字） |

---

###12.4 用户信息栏（侧边栏顶部）

####12.4.1 布局

```
┌──────────────────────────┐
│  ┌────┐                   │
│  │ 张  │  张三             │
│  │     │  ● 在线           │
│  └────┘              [🚪]  │
└──────────────────────────┘
```

- **头像**: 用户名的第一个字，白色文字，主色背景（36px 圆形）
- **用户名**: 当前登录用户的用户名
- **在线状态**: 绿色圆点 + "在线" 文字
- **退出按钮**: 点击后退出登录

####12.4.2 交互

- 点击退出按钮，清除登录状态，返回 `#auth-page`
- 头像颜色可按用户生成固定颜色

####12.4.3 依赖的 API

| API | 用途 |
|-----|------|
| `POST /api/sessions/logout` | 退出当前终端并失效对应登录会话 |

####12.4.4 依赖的数据表

- `users` — 读取用户信息
- `login_sessions` — 登出时失效当前终端会话（无 `session_id` 时失效全部终端）

---

###12.5 在线用户列表

####12.5.1 布局

```
┌──────────────────────────┐
│  在线会话                     │  ← 按终端会话粒度展示，同用户可多行
├──────────────────────────┤
│  ┌──┐                     │
│  │李│ 李四    ●  [手机 192.168.1.10]   │
│  └──┘                     │
│  ┌──┐                     │
│  │王│ 王五    ●  [PC 10.0.0.2]        │
│  └──┘                     │
│  ┌──┐                     │
│  │王│ 王五    ●  [PC 10.0.0.3]        │  ← 同一用户双PC同时在线
│  └──┘                     │
│  ┌──┐                     │
│  │赵│ 赵六    ●  [PC 192.168.1.20]    │
│  └──┘                     │
│  ┌──┐                     │
│  │孙│ 孙七    ○  [手机 10.0.0.5]      │
│  └──┘                     │
└──────────────────────────┘
```

- **列表标题**: "在线会话" + 当前活跃用户总数（右上角），按用户粒度展示
- **显示模式**: 标题右侧提供下拉框，可在「昵称」和「邮箱」之间切换，选择保存到 localStorage
- **用户项**: 头像（首字母，颜色随机）+ 昵称或邮箱 + 在线/离线状态点 + `N个终端`
- **状态点**: `●` 绿色为在线，`○` 灰色为离线，右侧仅显示该用户当前活跃终端数
- **终端详情**: 点击用户项后展开终端列表，显示 `[终端类型 IP地址]`；同一用户不同IP即为不同物理设备；再次点击折叠
- **终端去重**: 登录会话按 `(归一化IP, terminal_type)` 去重后统计与展示。回环地址 `localhost`、`127.0.0.1`、`::1` 与 IPv4 映射 IPv6 地址归一为同一本机终端；同一浏览器重复登录只显示最新一条终端记录
- **布局防遮挡**: 用户项允许换行，终端列表以 `flex: 1 1 100%` 独占下一行，并通过 `margin-left/right` 与头像列对齐，避免展开时覆盖用户名或状态
- **头像颜色**: 不同用户不同颜色（demo 中预设颜色序列：#409eff, #67c23a, #e6a23c, #909399）

####12.5.3 未读与隐藏面板提示

- **用户未读数**: 每个用户项右侧显示红色徽标，key 为 `private_{user_id}`，由全局通知通道实时累加
- **隐藏面板提示**: 当当前面板为「聊天室」时，隐藏的用户列表未读总数显示在「用户列表」Tab 右上角红色角标
- **切换行为**: 点击「用户列表」Tab 后隐藏角标消失，改为各用户项显示各自未读数

####12.5.2 交互流程

1. 页面加载时默认显示"在线会话"标签
2. 点击在线会话中的某个终端 → 右侧切换为私聊窗口（`#private-chat-panel`），消息将投递到该用户的**所有在线会话**
3. 点击离线会话 → 可发起私聊，但对方离线时消息暂存，上线后推送

####12.5.3 依赖的 API

| API | 用途 |
|-----|------|
| `GET /api/sessions/active` | 获取所有活跃用户列表（多终端只返回终端数） |
| `GET /api/sessions/active/{user_id}/terminals` | 展开用户后获取该用户终端详情（终端类型和IP；他人IP脱敏） |
| `GET /api/private/:target_user_id` | 创建/获取与该用户的私聊会话 |

####12.5.4 依赖的数据表

- `users` — 用户基本信息
- `login_sessions` — 所有登录会话记录（含IP、终端类型、过期时间）
- `private_chats` — 私聊会话记录

---

###12.6 聊天室列表

####12.6.1 布局

```
┌──────────────────────────┐
│  聊天室              [+]  │
├──────────────────────────┤
│  💬 技术交流  5成员/2在线 │
│  💬 休闲娱乐  3成员/1在线 🗑 │
│  💬 项目讨论  8成员/0在线 │
└──────────────────────────┘
```

- **列表标题**: "聊天室" + 创建按钮（`+`）
- **聊天室项**: 图标（💬）+ 聊天室名 + 成员数/在线数
- **删除按钮**: 仅创建者可见，显示在房间项右侧；点击后弹确认框
- **激活态**: 当前选中的聊天室有高亮背景

####12.6.2 交互流程

1. 点击「聊天室」标签，切换到聊天室列表
2. 点击聊天室 → 右侧切换为聊天室窗口（`#room-chat-panel`）
3. 点击 `+` 按钮 → 弹出"创建聊天室"弹窗
4. 创建成功 → 自动进入新聊天室并建立房间 WebSocket（在线数立即变为 1）
5. 群主点击删除按钮 → 确认后软删除房间；若当前正在该房间页面则返回首页

####12.6.2.1 未读与隐藏面板提示

- **聊天室未读数**: 每个聊天室图标右侧显示红色徽标，key 为 `room_{room_id}`，由全局通知通道实时累加
- **隐藏面板提示**: 当当前面板为「用户列表」时，隐藏的聊天室未读总数显示在「聊天室」Tab 右上角红色角标
- **切换行为**: 点击「聊天室」Tab 后隐藏角标消失，改为各聊天室项显示各自未读数

####12.6.3 依赖的 API

| API | 用途 |
|-----|------|
| `GET /api/rooms` | 获取用户可用的聊天室列表 |
| `GET /api/rooms/:id/members` | 获取聊天室成员列表 |
| `POST /api/rooms` | 创建聊天室 |
| `POST /api/rooms/:id/join` | 直接加入公开聊天室 |
| `GET /api/rooms/:id/messages` | 获取聊天室历史消息 |

####12.6.4 依赖的数据表

- `rooms` — 聊天室基本信息
- `room_members` — 聊天室成员关联及群内角色

> 不包含入群申请记录表。

---

###12.7 私聊窗口

####12.7.1 布局

```
┌──────────────────────────────────┐
│  ┌──┐                             │
│  │李│ 李四  ●              📥 ⋮  │
│  └──┘                             │
├──────────────────────────────────┤
│  ┌─────────────────────────────┐ │
│  │ 李四 你好！有什么可以帮你的？│ │
│  │ 10:30                       │ │
│  └─────────────────────────────┘ │
│         ┌──────────────────────┐ │
│         │ 我 你好，我想咨询一下  │ │
│         │    项目的问题  10:31  │ │
│         └──────────────────────┘ │
│  ┌─────────────────────────────┐ │
│  │ 李四 好的，请说              │ │
│  │ 10:32                       │ │
│  └─────────────────────────────┘ │
├──────────────────────────────────┤
│  📎  输入消息...          [发送] │
└──────────────────────────────────┘
```

####12.7.2 功能分区

| 区域 | 元素 | 说明 |
|------|------|------|
| 标题栏 | 对方头像 + 用户名 + 在线状态 + 操作按钮 | 操作按钮：导出聊天记录(📥)、更多操作(⋯) |
| 消息列表 | 消息气泡（接收/发送） | 对方消息左对齐灰色气泡，自己消息右对齐蓝色气泡 |
| 输入栏 | 附件按钮 + 文本输入框 + 发送按钮 | 支持回车发送 |

####12.7.3 消息气泡结构

**接收消息（对方）:**
```
┌─────────────────────────────────────┐
│ [头像]                               │
│        ┌────────────────────────┐   │
│        │ 李四                    │   │
│        │ 消息内容                 │   │
│        │               10:30     │   │
│        └────────────────────────┘   │
└─────────────────────────────────────┘
```

**发送消息（自己）:**
```
┌─────────────────────────────────────┐
│                    ┌──────────────┐ │
│                    │ 我            │ │
│                    │ 消息内容       │ │
│                    │     10:31    │ │
│                    └──────────────┘ │
│                              [头像] │
└─────────────────────────────────────┘
```

####12.7.4 交互流程

1. 点击用户列表中的某用户 → 标题栏显示该用户信息，消息列表加载历史消息
2. 输入消息后按 Enter 或点击「发送」
3. 新消息追加到消息列表底部，自动滚动到底部
4. 对方有新消息通过 WebSocket 实时推送到界面上
5. 点击导出(📥) → 下载私聊聊天记录文件

####12.7.5 依赖的 API

| API | 用途 |
|-----|------|
| `GET /api/private/:target_user_id` | 创建/获取私聊会话 |
| `GET /api/messages/private/:private_chat_id` | 获取私聊历史消息 |
| `GET /api/private/:target_user_id/export` | 导出私聊聊天记录 |
| WebSocket `/ws/private/:private_chat_id` | 实时发送/接收私聊消息 |

####12.7.6 依赖的数据表

- `messages` — 消息内容
- `private_chats` — 私聊会话（`user1_id` / `user2_id`）

---

###12.8 聊天室窗口

####12.8.1 布局

```
┌──────────────────────────────────┐
│  💬 技术交流          (5人)       │
│                         👥 📥 ⋮  │
├──────────────────────────────────┤
│  ┌─────────────────────────────┐ │
│  │  欢迎来到"技术交流"聊天室     │ │
│  └─────────────────────────────┘ │
│  ┌─────────────────────────────┐ │
│  │王 王五                       │ │
│  │ 大家早上好！        10:28    │ │
│  └─────────────────────────────┘ │
│  ┌─────────────────────────────┐ │
│  │赵 赵六                       │ │
│  │ 早上好！昨天那个...  10:29   │ │
│  └─────────────────────────────┘ │
│         ┌──────────────────────┐ │
│         │我 还没呢，正在排查    │ │
│         │               10:30  │ │
│         └──────────────────────┘ │
│  ┌─────────────────────────────┐ │
│  │王 王五                       │ │
│  │ 需要帮忙吗？        10:31    │ │
│  └─────────────────────────────┘ │
├──────────────────────────────────┤
│  📎  输入消息...          [发送] │
└──────────────────────────────────┘
```

####12.8.2 功能分区

| 区域 | 元素 | 说明 |
|------|------|------|
| 标题栏 | 聊天室图标 + 名称 + 成员数 + 操作按钮 | 操作按钮：成员列表(👥)、导出(📥)、更多(⋯) |
| 消息列表 | 系统消息 + 成员消息气泡 | 系统消息居中显示，成员消息带头像和用户名 |
| 输入栏 | 附件按钮 + 文本输入框 + 发送按钮 | 与私聊输入栏相同 |

####12.8.3 消息类型

| 类型 | 样式 | 示例 |
|------|------|------|
| 系统消息 | 居中显示，次要文字 | "欢迎来到"技术交流"聊天室" |
| 成员消息 | 左对齐（对方）或右对齐（自己），带头像 | 各成员发的消息 |
| 文件消息 | 气泡内嵌入文件卡片 | 图片/文档预览（扩展） |

####12.8.4 交互流程

1. 点击聊天室列表中的聊天室 → 标题栏更新，加载聊天室历史消息
2. 输入消息后发送 → 所有在线成员实时收到消息
3. 点击 👥 按钮 → 弹出成员列表弹窗（含在线状态）
4. 点击 📥 → 导出聊天室聊天记录

####12.8.5 依赖的 API

| API | 用途 |
|-----|------|
| `GET /api/rooms/:id/messages` | 获取聊天室历史消息 |
| `GET /api/rooms/:id/members` | 获取成员列表 |
| `GET /api/rooms/:id/export` | 导出聊天室聊天记录 |
| WebSocket `room_message` | 实时发送/接收聊天室消息 |
| WebSocket `room_message_recall` | 撤回聊天室消息 |
| WebSocket `room_message_delete` | 删除聊天室消息（群主/群内管理员） |

####12.8.6 依赖的数据表

- `rooms` — 聊天室信息
- `room_members` — 成员关联及群内角色
- `messages` — 消息内容

---

###12.9 创建聊天室弹窗

####12.9.1 布局

```
┌──────────────────────────┐
│  创建聊天室           ✕   │
├──────────────────────────┤
│  聊天室名称               │
│  ┌────────────────────┐  │
│  │ 请输入聊天室名称     │  │
│  └────────────────────┘  │
│  (1-50字)                │
│  可见性                  │
│  ○ 公开   ○ 不公开       │
├──────────────────────────┤
│  [取消]          [创建]  │
└──────────────────────────┘
```

####12.9.2 交互流程

1. 点击侧边栏「聊天室」标签页中的 `+` 按钮 → 弹出模态弹窗
2. 输入聊天室名称（1-50字）
3. 选择可见性：「公开」或「不公开」
4. 点击「创建」→ 调用 API 创建聊天室
5. 创建成功后，弹窗关闭，聊天室列表刷新，自动选中新聊天室
6. 点击「取消」或 `✕` → 关闭弹窗

####12.9.3 依赖的 API

| API | 用途 |
|-----|------|
| `POST /api/rooms` | 创建聊天室 |

####12.9.4 依赖的数据表

- `rooms` — 新增聊天室记录
- `room_members` — 创建者自动成为成员，角色为 `founder`
- `room_invites` — 不公开房间后续邀请记录

####12.9.5 群主/群内管理员邀请用户

1. 房间群主或群内管理员进入聊天室页面
2. 标题栏显示绿色「邀请」按钮
3. 点击「邀请」→ 弹出用户选择框，候选列表来自 `/api/rooms/invitable-users`
4. 选择用户并点击「发送邀请」→ 调用 `POST /api/rooms/{room_id}/invites`
5. 对方在线或离线均可收到邀请；登录后可在用户列表面板的「邀请」入口看到待处理邀请
6. 对方点击「同意」→ 加入房间；点击「拒绝」→ 不加入

> 邀请无需管理员二次审批；被邀请人的接受/拒绝即为最终结果。

---

###12.10 欢迎页（默认页）

####12.10.1 布局

```
┌──────────────────────────────────┐
│                                    │
│            💬                      │
│                                    │
│    欢迎使用内网聊天室               │
│                                    │
│  选择左侧的用户发起私聊，           │
│  或加入聊天室开始群聊               │
│                                    │
└──────────────────────────────────┘
```

- **用途**: 未选择任何会话时的默认空白页
- **内容**: 居中图标 + 标题 + 引导文字

####12.10.2 交互

- 点击左侧用户/聊天室时，欢迎页隐藏，对应的聊天窗口显示

---

###12.11 界面与后端 API 映射总表

| 界面元素 | 触发动作 | 后端 API | 数据表 |
|----------|----------|----------|--------|
| 登录表单提交 | 登录 | `POST /api/auth/login` | `users`, `login_sessions` |
| 注册表单提交 | 注册 | `POST /api/auth/register` | `users`, `login_sessions` |
| 退出按钮点击 | 登出 | `POST /api/sessions/logout` | `login_sessions` |
| 在线会话列表加载 | 展示活跃会话（按终端粒度） | `GET /api/sessions/active` | `users`, `login_sessions` |
| 展开用户终端 | 查看终端详情 | `GET /api/sessions/active/:user_id/terminals` | `login_sessions` |
| 点击用户项 | 打开私聊 | `GET /api/private/:target_user_id` | `private_chats` |
| 聊天室列表加载 | 展示聊天室 | `GET /api/rooms` | `rooms`, `room_members` |
| 点击聊天室项 | 打开聊天室 | `GET /api/messages/room/:id` | `messages`, `rooms` |
| 创建聊天室提交 | 创建聊天室 | `POST /api/rooms` | `rooms`, `room_members` |
| 点击 👥 成员按钮 | 查看成员 | `GET /api/rooms/:id/members` | `room_members`, `users` |
| 群主设置管理员 | 设置/取消管理员 | `PUT /api/rooms/:id/members/:user_id/role` | `room_members` |
| 群主/管理员邀请 | 发送邀请 | `POST /api/rooms/:id/invites` | `room_invites` |
| 被邀请人处理 | 同意/拒绝邀请 | `POST /api/rooms/invites/:id/accept` / `reject` | `room_invites`, `room_members` |
| 发送消息（私聊） | 发送私聊 | WebSocket `/ws/private/{private_chat_id}` | `messages` |
| 发送消息（聊天室） | 发送群消息 | WebSocket `/ws/room/{room_id}` | `messages` |
| 删除消息 | 删除 | WebSocket `delete_message` / `DELETE /api/messages/:id` | `messages` |
| 上传文件 | 发送文件 | `POST /api/messages/upload` | `attachments` + 文件系统 |
| 导出聊天记录 | 下载记录 | `GET /api/rooms/:id/export` 等 | — |

---

###12.12 demo 界面运行说明

开发人员可在本地直接打开 `demo/index.html` 查看界面效果：

```bash
# 方式一：直接在浏览器中打开
start D:\chat_room\demo\index.html

# 方式二：使用 VS Code Live Server 运行（推荐）
# 右键 demo/index.html → Open with Live Server
```

> **注意**: demo 为纯静态前端原型，所有表单提交均为模拟行为（`e.preventDefault()`），不会实际调用后端 API。开发时应参考界面布局和交互流程，对接真实的 API 和 WebSocket 消息。

### 12.13 当前 Vue 前端与 demo 差异及修改方案

> 本章记录当前 Vue 前端（`web/src/`）与客户认可的 demo 原型之间的差异，以及需要补充实现的修改方案。

#### 12.13.1 差异对照表

> 下表为更新后的当前实现状态（2026-12-11）。

| 功能 | demo 原型 | 当前 Vue 前端 | 状态 |
|------|-----------|-------------|------|
| 侧边栏 | 侧边栏有"用户列表 + 聊天室"两个 Tab，可切换 | `AppLayout.vue` 提供"用户列表 / 聊天室"两个 Tab | ✅ 已实现 |
| 在线用户列表 | 按终端粒度展示，用户后标注 `[PC IP]` / `[手机 IP]` | 显示 `N 个终端`，点击展开 `[终端类型 IP]`；本人 IP 完整、他人脱敏 | ✅ 已实现 |
| 聊天室"离线"标签 | 无 | 标题栏展示"成员数 / 在线人数"，不再显示 WebSocket 连接状态 | ✅ 已实现 |
| 发送文件 | 输入框左侧有"📎"按钮 | 输入框左侧 📎 上传，上传后发送文件消息 | ✅ 已实现 |
| 导出聊天记录 | 标题栏有"📥"按钮 | 标题栏 📥 调用 `GET /api/rooms/{room_id}/export` | ✅ 已实现 |
| 成员列表 | 标题栏有"👥"按钮 | 标题栏 👥 打开成员列表，群主可设置/取消管理员 | ✅ 已实现 |
| 邀请成员 | 群主/管理员可邀请 | 标题栏"邀请"按钮，调用 `/api/rooms/{room_id}/invites` | ✅ 已实现 |
| 欢迎页 | 默认展示欢迎页 | 路由 `/` 为 `Welcome.vue`，点击会话后才进入聊天 | ✅ 已实现 |
| 多终端 | 同一用户可多终端在线（PC/手机） | 支持多终端，详见 12.13.3 | ✅ 已实现 |

#### 12.13.2 前端修改方案（对照 demo）

> 以下方案基于详细设计中 12.3~12.9 中的界面设计实现，最终呈现效果以 `demo/index.html` 为准。

**侧边栏结构（对应 12.3/12.4/12.5 章节）：**

```
┌──────────────────────────────┐
│ [头像] 张三    [在线]     🚪 │
├──────────────────────────────┤
│ [用户列表] [聊天室]           │  ← Tab 切换
│                              │
│  ● 李四    [手机 192.168.1.1] │  ← 按终端粒度展示
│  ● 王五    [PC 10.0.0.2]     │  ← 同一用户多终端可选显示多行
│  ● 王五    [PC 10.0.0.3]     │  ← 同一用户多个PC
│  💬 技术交流  5人             │  ← 聊天室列表
│  💬 休闲娱乐  3人             │
└──────────────────────────────┘
```

**聊天窗口结构（对应 12.7/12.8 章节）：**

```
┌──────────────────────────────────┐
│ ←  技术交流    (5人)  👥 📥 ⋯   │  ← 成员/导出/更多
├──────────────────────────────────┤
│ 消息列表（气泡样式）              │
├──────────────────────────────────┤
│ 📎 [输入消息...]        [发送]   │  ← 文件附件
└──────────────────────────────────┘
```

#### 12.13.3 多终端登录与会话管理（补充设计）

**需求：**
- 支持同一用户同一时间在多个终端（PC / 手机）同时登录，互不冲突
- 每个终端独立会话，会话记录含 IP、终端类型
- 在线用户列表按终端粒度展示，用户可显示多行（多个 IP）
- 用户头像后标注 `[PC IP]` 或 `[手机 IP]`，多个终端时显示 IP 地址来区分

**后端支持（已实现）：**

| API | 作用 |
|-----|------|
| `GET /api/sessions/active` | 返回所有活跃会话列表（按会话粒度，含终端类型/IP） |
| `GET /api/sessions/active/{user_id}/terminals` | 返回指定用户的终端详情（他人 IP 脱敏） |
| `POST /api/sessions/logout` | 退出当前终端（携带 `session_id`）或全部终端（不携带） |
| `POST /api/auth/refresh` | 刷新当前终端 Token，沿用同一登录会话 |
| `login_sessions` 表 | 记录登录会话（含 user_id, ip, terminal_type, is_active, created_at, expires_at） |

**WebSocket 连接模型修改：**
- `websocket/manager.py` 需要从 `active_connections[user_id]`（单连接）改为 `active_connections[user_id] -> list[Connection]`（多连接列表）
- 每条连接需记录 `client_info.ip` 和 `terminal_type`（PC/手机）
- 同一用户的多条连接均可接收消息，广播时向该用户的所有在线会话推送

**会话生命周期管理（`is_active` / `expires_at` 更新逻辑）：**

> 以下为当前实现（2026-12-08）的会话生命周期管理规则。

| 事件 | 操作 | 说明 |
|------|------|------|
| 登录成功 | 创建 `login_sessions` 记录 | `is_active = True`，`expires_at = now + 240min`（与 Token 过期时间一致） |
| 注册成功 | 创建 `login_sessions` 记录（注册即登录） | 同上 |
| WebSocket 建立连接 | 从 JWT token 中获取 `session_id`，更新对应会话 `is_active = True`、`last_seen_at = now` 并清除 `last_disconnected_at`；聊天连接与全局通知连接均适用 | 保证任一实时通道活跃时会话在线 |
| WebSocket 心跳 | 收到该连接有效 `ping`/`pong` 时更新 `last_pong` 与对应会话 `last_seen_at` | 心跳必须按 `conn_id` / `session_id` 精确更新 |
| WebSocket 断开 | 该 `session_id` 的最后一个连接断开时记录 `last_disconnected_at`，不立即置离线；后台同步超过 180s 宽限期后置为 `False` | 避免页面切换、短暂断线或 3 秒自动重连期间误下线 |
| 主动退出登录 | 精确失效 JWT 中的当前 `session_id`，并仅关闭该会话的 WebSocket 连接；同一 IP / 终端类型的其他浏览器实例不受影响 | 调用 `POST /api/sessions/logout`；无 `session_id` 时兼容旧逻辑退出全部终端 |
| 查询活跃会话（`GET /api/sessions/active`） | 先检查 `expires_at`，已过期则自动置为 `False` | 防止 Token 过期但 WS 连接仍活跃的异常状态 |
| 后端启动 | 清空内存连接后同步一次；仅将最后断开/最近在线时间已超过 180s 宽限期的历史 active 会话置为 `False` | 避免重启后假在线，同时保留宽限期内的合法重连窗口 |
| 周期同步 | 每 70 秒比较数据库 active 会话的 `session_id` 与 WebSocket 在线会话集合；无连接且超过 180s 宽限期的会话置为 `False` | 多终端按会话粒度判定，不因同一用户另一终端在线而整体保活 |
| 服务关闭 | 取消周期任务，统一关闭全部 WebSocket，并强制同步全部活跃会话为离线 | 保证退出路径可复用且状态不残留 |

**JWT Token 与 Session 的关联：**
```json
// login_sessions.session_id 会写入 JWT payload 中
// JWT payload:
{ "sub": "22", "session_id": "f1f99028-...", "exp": 1796283941000 }
```

通过 `session_id` 将 HTTP 会话和 WebSocket 连接关联，使：
- 退出登录能精确失效对应会话
- WS 断开能精确更新对应会话状态
- 会话列表能准确反映每个终端的实时在线状态

---

## 13. 前端功能增强

### 13.1 聊天室成员列表弹窗

#### 13.1.1 功能描述
在聊天室聊天窗口中，提供成员列表查看功能，方便用户了解当前聊天室有哪些成员。

#### 13.1.2 触发方式
- 点击聊天窗口右上角的"👥 成员"按钮
- 弹出成员列表模态框

#### 13.1.3 界面设计
- 模态框标题："成员列表"
- 成员展示内容：
  - 成员头像（可使用默认头像）
  - 成员昵称（无昵称时显示用户名）
  - 成员角色标识（群主/管理员；普通成员不显示标签）
- 群主查看成员时，普通成员和管理员行尾显示「设为管理员」/「取消管理员」操作
- 按加入时间排序，成员数量较多时弹窗内滚动
- 关闭按钮 + 点击弹窗外部关闭

#### 13.1.4 API调用
- 调用 GET /api/rooms/{room_id}/members 获取成员列表
- 需要携带有效的 JWT Token

#### 13.1.5 数据展示示例
`
👤 张三  [群主]
👤 李四  [管理员]        取消管理员
👤 王五                   设为管理员
`

#### 13.1.6 错误处理
- 网络错误：显示"获取成员列表失败，请重试"
- 无权限：提示"只有聊天室成员才能查看成员列表"
- 成员列表为空：显示"暂无成员"

---

## 14. 版本历史（续）

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.5 | 2026-11-05 | 新增前端成员列表弹窗功能，方便用户查看聊天室成员 |

| v1.5 | 2026-11-06 | 新增系统消息(system_notice)，清理策略改为默认保留2天并自动清理，新增到期提醒流程，导出流程增加提醒通知 |









## 15. 手机端详细设计

### 15.1 技术选型

#### 15.1.1 框架选择：uni-app

考虑到团队自己开发，且需要同时支持 Android 和 iOS，推荐使用 **uni-app**：

| 对比项     | 原生 App       | uni-app (Vue.js) | Flutter |
| ------- | ------------ | ---------------- | ------- |
| 开发语言    | Kotlin/Swift | Vue.js           | Dart    |
| 人员要求    | 两套人马         | 一套（前端）           | 一套      |
| 体验      | ★★★★★        | ★★★★☆            | ★★★★★   |
| 上手难度    | 较难           | 简单               | 中等      |
| 社区生态    | 好            | 很好               | 好       |
| **推荐度** | -            | **✓ 推荐**         | -       |

**uni-app 优势**：

- 一套代码同时输出 Android、iOS、H5
- 语法简单，前端团队可直接上手
- 配套 UI 组件库（uView）成熟
- 内网场景完全够用

#### 15.1.2 服务器地址配置

- 支持用户在**设置页面**手动配置服务器地址
- 配置项包括：
  - API_BASE：HTTP 接口地址（如 http://192.168.1.100:3000）
  - WS_URL：WebSocket 地址（如 ws://192.168.1.100:3001）
- 配置信息存储在本地（uni.getStorageSync）
- 首次启动引导用户配置服务器地址

---

### 15.2 功能模块

| 功能模块    | 说明              | 优先级 |
| ------- | --------------- | --- |
| 启动页     | Logo + 加载动画     | P0  |
| 登录/注册   | 与 Web 端共用后端 API | P0  |
| 首页（消息）  | 聊天列表，类似微信对话列表   | P0  |
| 通讯录     | 在线用户列表 + 聊天室列表  | P0  |
| 聊天窗口    | 私聊/群聊消息收发       | P0  |
| 我的      | 个人信息、设置、退出登录    | P1  |
| 创建聊天室   | 发起新聊天室          | P1  |
| 文件/图片发送 | 本地文件选择上传        | P2  |

> **说明**：消息推送（离线通知）为可选功能，本次开发暂不实现。

---

### 15.3 页面流程图

`
                         App 启动
                           │
                           ▼
                    ┌───────────────┐
                    │   启动页      │  (1-2秒)
                    └───────┬───────┘
                            ▼
               ┌────────────┴────────────┐
               ▼                          ▼
         ┌─────────────┐          ┌─────────────┐
         │ 已登录？    │──否──→   │  登录/注册  │
         └──────┬──────┘          └──────┬──────┘
                 │ 是                     │
                 ▼                        │
          ┌───────────────┐               │
          │   底部导航栏   │               │
          │ 消息 | 通讯录 |               │
          │      | 我的   │               │
          └───────┬───────┘               │
                  │                       │
                  ▼                       │
          ┌───────────────┐               │
          │   消息列表页   │               │
          │ (聊天列表)    │               │
          └───────┬───────┘               │
                  │ 点击会话              │
                  ▼                       │
          ┌───────────────┐               │
          │   聊天窗口     │               │
          │ (私聊/群聊)   │               │
          └───────────────┘               │
                                                    │
                                                    ←── 登录成功后返回
`

---

### 15.4 页面详细设计

#### 15.4.1 登录/注册页

- 邮箱 + 密码登录（与 Web 端一致）
- 注册页：邮箱 + 密码 + 确认密码 + 昵称（可选，与 Web 端一致）
- 记住密码选项
- 背景使用渐变色（同 Web 端风格：蓝色主题）

#### 15.4.2 首页（消息列表）

- 顶部标题：\"消息\"
- 列表项：头像 + 名称 + 最后一条消息 + 时间 + 未读数红点
- 右滑删除会话
- 下拉刷新
- 右上角\"+\"：发起私聊 / 创建群聊

#### 15.4.3 通讯录页

- 顶部标题：\"通讯录\"
- 分段一：\"在线用户\"（带在线状态绿点）
- 分段二：\"聊天室\"（带人数）
- 点击用户 → 进入私聊
- 点击聊天室 → 进入群聊
- 右上角\"创建群聊\"按钮

#### 15.4.4 聊天窗口

- 顶部：对方头像/名称 + 在线状态
- 中间：消息列表（气泡样式，左侧对方/右侧自己）
- 底部：输入框 + 发送按钮 + 附件按钮（图片/文件）
- 键盘弹出时界面自动上推

#### 15.4.5 我的（个人中心）

- 头像 + 用户名 + 邮箱
- 功能项：服务器地址设置、修改密码、清理缓存、关于、退出登录

---

### 15.5 与后端通信设计

#### 15.5.1 接口地址配置

在\"我的\"页面提供服务器地址配置功能：
- 首次使用时引导用户配置
- 支持修改 API 地址和 WebSocket 地址
- 配置成功后保存到本地存储

配置文件示例：
`javascript
// 本地存储的配置
const config = {
  API_BASE: 'http://192.168.1.100:3000',
  WS_URL: 'ws://192.168.1.100:3001'
};
`

#### 15.5.2 API 接口清单

| 接口                                               | 方法   | 说明             |
| -------------------------------------------------- | ---- | -------------- |
| /api/auth/login                                    | POST | 登录             |
| /api/auth/register                                 | POST | 注册             |
| /api/auth/me                                       | GET  | 获取当前用户         |
| /api/auth/me                                       | PUT  | 更新当前用户         |
| /api/auth/refresh                                  | POST | 刷新当前终端 Token   |
| /api/sessions/active                               | GET  | 活跃会话列表（按终端粒度） |
| /api/sessions/active/{user_id}/terminals           | GET  | 指定用户的终端详情      |
| /api/sessions/logout                               | POST | 退出当前终端         |
| /api/rooms                                     | GET  | 聊天室列表          |
| /api/rooms                                   | POST | 创建聊天室          |
| /api/rooms/{room_id}/join                          | POST | 直接加入公开聊天室      |
| /api/rooms/{room_id}/leave                         | POST | 用户主动退群         |
| /api/rooms/{room_id}/members                          | GET  | 获取聊天室成员        |
| /api/rooms/{room_id}/members/{user_id}                | DELETE | 移除成员           |
| /api/rooms/{room_id}/members/{user_id}/role           | PUT  | 设置/取消群内管理员    |
| /api/rooms/invitable-users                           | GET  | 可邀请用户列表        |
| /api/rooms/{room_id}/invites                         | POST | 创建房间邀请         |
| /api/rooms/invites                                   | GET  | 我的待处理邀请        |
| /api/rooms/invites/{invite_id}/accept                | POST | 接受邀请           |
| /api/rooms/invites/{invite_id}/reject                | POST | 拒绝邀请           |
| /api/messages/room/{room_id}                         | GET  | 获取聊天室历史消息      |
| /api/rooms/{room_id}/export                           | GET  | 导出聊天室聊天记录     |
| /api/messages                                       | POST | 发送聊天室消息        |
| /api/messages/search                                | GET  | 搜索消息           |
| /api/messages/{message_id}                          | DELETE | 删除消息          |
| /api/messages/{message_id}/pin                      | POST | 置顶/取消置顶        |
| /api/messages/upload                                | POST | 上传文件           |
| /api/messages/files/{attachment_id}/info            | GET  | 文件信息           |
| /api/messages/files/{attachment_id}/download        | GET  | 下载文件           |
| /api/private/{target_user_id}                       | GET  | 获取私聊会话信息       |
| /api/private/{target_user_id}/export                | GET  | 导出私聊聊天记录       |

#### 15.5.3 WebSocket 消息

| 事件 | 方向 | 说明 |
|------|------|------|
| `connected` | S→C | 连接成功（含 `conn_id`、`online_count`） |
| `ping` / `pong` | C→S / S→C | 心跳请求与响应 |
| `new_message` | S→C | 新消息广播（聊天室/私聊统一） |
| `private_message` | C→S | 私聊消息别名（兼容旧版） |
| `typing` / `stop_typing` | C→S | 输入中 / 停止输入状态 |
| `read` | C→S | 已读回执 |
| `edit_message` | C→S | 编辑消息 |
| `delete_message` | C→S | 删除消息 |
| `pin_message` | C→S | 置顶/取消置顶 |
| `join_room` / `leave_room` | C→S | 加入/离开房间通知 |
| `message_deleted` | S→C | 消息已删除广播 |
| `message_pinned` | S→C | 消息已置顶广播 |
| `new_message_notification` | S→C | 全局未读通知（`/ws/notifications`） |
| `error` | S→C | 错误消息 |

> 当前实现不推送 `room_application` / `application_result`，因为系统不提供入群申请和审批流程。


##### 14.5.3.1 断线重连机制

采用**指数退避算法**实现自动重连：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| 初始间隔 | 1000ms | 首次重连等待时间 |
| 最大间隔 | 30000ms | 最大等待时间（30秒） |
| 退避系数 | 2 | 每次失败后间隔翻倍 |
| 最大重试次数 | 10 | 超过后停止自动重连 |

**重连流程：**
`
1. 监听 onClose / onError 事件
2. 检查重试次数是否超限
3. 计算等待时间：interval = min(initialInterval * (factor ^ retryCount), maxInterval)
4. 等待 interval 毫秒后尝试重新连接
5. 连接成功后重置重试计数器和间隔
6. 若达到最大重试次数，提示用户手动重试
`

**实现示例（uni-app）：**
`javascript
let retryCount = 0;
let reconnectTimer = null;
const initialInterval = 1000;
const maxInterval = 30000;
const factor = 2;
const maxRetries = 10;

function handleClose() {
    if (retryCount >= maxRetries) {
        uni.showToast({ title: '连接已断开，请手动重试', icon: 'none' });
        return;
    }
    const interval = Math.min(initialInterval * Math.pow(factor, retryCount), maxInterval);
    reconnectTimer = setTimeout(() => {
        connectWebSocket();
        retryCount++;
    }, interval);
}

function connectWebSocket() {
    uni.connectSocket({ url: WS_URL });
    // ... 配置监听器
}

uni.onSocketClose(() => {
    retryCount = 0;
    handleClose();
});
`

**注意事项：**
- 重连前需检查网络状态，无网络时延长检测间隔
- 重连成功后需重新认证 token
- App 进入后台时可暂停重连，进入前台后恢复
- 用户主动断开连接时应清除重连状态

#### 15.5.4 消息未读状态同步

- 进入聊天窗口时，自动调用已读 API 标记消息为已读
- 消息列表页面显示每个会话的未读数红点
- 退出 App 时保留未读状态，下次登录后从服务端同步
- **离线消息同步策略**：
  - 同步范围：默认同步最近 **30天** 内各会话的离线消息
  - 条数上限：每个会话最多同步最近 **200条** 消息（防止单会话刷屏）
  - 首屏加载：先同步未读消息，再按时间倒序加载历史消息
  - 增量同步：同步完成后记录 last_sync_time，下次仅拉取增量消息
  - 清除策略：超出 retention_days（当前2天）的已读消息，客户端本地缓存可清理
- WebSocket 实时接收消息时更新本地未读数

---

### 15.6 UI 设计规范

#### 15.6.1 颜色主题（与 Web 端统一）

`css
--primary-color: #409eff;    /* 主色：蓝色 */
--success-color: #67c23a;   /* 成功：绿色 */
--warning-color: #e6a23c;   /* 警告：橙色 */
--danger-color: #f56c6c;    /* 危险：红色 */
--text-primary: #303133;    /* 主文字 */
--text-secondary: #909399;  /* 次要文字 */
--background-color: #f5f7fa; /* 背景色 */
`

#### 15.6.2 消息气泡样式

`
┌─────────────────┐
│ 对方发的消息     │  ← 灰色背景(#e9e9e9)，左侧对齐
└─────────────────┘

        ┌─────────────────┐
        │ 我发的消息       │  ← 蓝色背景(#409eff)，右侧对齐，白色文字
        └─────────────────┘
`

#### 15.6.3 布局规范

- 底部导航栏高度：50px
- 顶部导航栏高度：44px
- 列表项高度：60px
- 消息气泡最大宽度：屏幕宽度的 70%
- 消息气泡圆角：8px
- 消息气泡内边距：10px

---

### 15.7 iOS 打包部署

#### 15.7.1 打包方式

使用 uni-app 官方打包方案：
- 使用 HBuilderX 进行 iOS 打包
- 输出 .ipa 安装包

#### 15.7.2 部署方式

| 方式 | 说明 | 适用场景 |
|------|------|----------|
| 企业分发 | 使用企业证书打包 .ipa，通过内部网站或二维码分发 | 企业内部使用（推荐） |
| TestFlight | 上传至 TestFlight，邀请测试用户安装 | 正式发布前的测试 |
| Ad Hoc | 限制设备数量的测试分发 | 少量设备测试 |

#### 15.7.3 打包前检查清单

- [ ] 配置 App 图标（1024x1024）
- [ ] 配置启动页图片
- [ ] 设置 App 名称和 Bundle ID
- [ ] 配置 iOS 证书（企业证书或开发证书）
- [ ] 开启 WebSocket 域名白名单（若需要）
- [ ] 测试证书是否过期

---

### 15.8 开发计划

`
阶段一：基础框架（1周）
├── uni-app 项目初始化
├── 底部导航栏 + 页面框架
└── 登录/注册页

阶段二：核心功能（2周）
├── HTTP API 对接
├── WebSocket 连接
├── 消息列表 + 聊天窗口
└── 通讯录 + 用户列表

阶段三：完善功能（1周）
├── 创建聊天室
├── 个人信息页
├── 服务器地址配置
└── 文件/图片发送

阶段四：测试优化（1周）
├── 真机测试
├── 性能优化
└── iOS 打包测试
`

---

### 15.9 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-05 | 初始版本：新增手机端详细设计章节，包含 uni-app 技术选型、页面设计、API 接口、与后端通信设计、iOS 打包部署方案 |

---

## 16. 测试用例目录

> 本章节为项目测试用例的目录索引。详细用例内容按模块保存在 `tests/` 目录，文件索引见 `tests/README.md`。

测试用例按模块分为以下章节：

| 章节 | 模块名称 | 用例前缀 | 覆盖范围 |
|------|----------|----------|----------|
| 1 | 用户模块测试用例 | UT | 注册、登录、用户资料、用户登出 |
| 2 | 聊天室模块测试用例 | RT | 创建/解散聊天室、直接加入/邀请加入、群内角色、成员管理、消息发送 |
| 3 | 私聊模块测试用例 | PT | 发起私聊、私聊消息、私聊历史 |
| 4 | 文件模块测试用例 | FT | 文件上传、文件下载、文件安全、文件锁与并发 |
| 5 | WebSocket测试用例 | WT | 连接管理、聊天室/私聊消息、断线重连、消息管理 |
| 6 | 安全测试用例 | ST | 认证授权、输入校验、密码安全、多终端会话与终端信息权限 |
| 7 | 移动端测试用例 | MT | 登录注册、消息列表、聊天窗口、通讯录、个人中心、WebSocket重连、兼容性测试、离线消息同步 |
| 8 | 性能测试用例 | LT | 响应时间、并发测试、压力测试 |
| 9 | 错误码验证用例 | EC | 各场景错误码验证 |
| 10 | 搜索测试用例 | SRT | 搜索聊天室/私聊消息、全局搜索、搜索建议 |
| 11 | 清理测试用例 | CT | 清理策略基础功能、到期提醒、清理执行、导出与清理的关系、配置变更 |

### 用户模块（UT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 用户注册 | UT-001 ~ UT-009 | 正常注册、重复注册、格式校验、必填字段 |
| 用户登录 | UT-010 ~ UT-019 | 正常登录、错误密码、未注册、多点登录、终端识别 |
| 用户资料 | UT-020 ~ UT-028 | 获取/更新资料、昵称显示、邮箱显示 |
| 登录会话 | UT-029 ~ UT-034 | 活跃会话、终端去重、会话过期、单终端退出 |
| 用户登出 | UT-035 ~ UT-046 | 正常登出、未登录登出、Token失效、WebSocket断开、重复登出、Token刷新后旧Token失效、登出再登录 |

### 聊天室模块（RT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 创建聊天室 | RT-001 ~ RT-007 | 正常创建、重名、名称校验 |
| 解散聊天室 | RT-008 ~ RT-013 | 正常解散、非群主/非管理员解散、解散后操作 |
| 加入与邀请 | RT-014 ~ RT-020 | 公开房间直接加入、不公开房间邀请、重复邀请、接受/拒绝邀请、拒绝后重新邀请 |
| 群内角色 | RT-021 ~ RT-026 | 群主设置/取消管理员、管理员权限、普通成员越权、群主角色不可修改 |
| 成员管理 | RT-027 ~ RT-033 | 移除成员、管理员不能移除管理员、退出聊天室、群主不能退出 |
| 消息发送 | RT-034 ~ RT-038 | 普通消息、文件消息、消息历史 |

### 私聊模块（PT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 发起私聊 | PT-001 ~ PT-005 | 正常发起、与黑名单用户发起 |
| 私聊消息 | PT-006 ~ PT-012 | 发送、撤回、删除、文件消息 |
| 私聊历史 | PT-013 ~ PT-017 | 历史记录、2天限制、导出 |

### 文件模块（FT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 文件上传 | FT-001 ~ FT-010 | 正常上传、类型校验、大小限制 |
| 文件下载 | FT-011 ~ FT-015 | 正常下载、权限校验 |
| 文件安全 | FT-016 ~ FT-021 | 路径遍历、文件类型绕过 |
| 文件锁与并发 | FT-022 ~ FT-025 | 并发写入、锁重试成功/超时、跨平台兼容 |

### WebSocket（WT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 连接管理 | WT-001 ~ WT-007 | 正常连接、Token无效、重复连接 |
| 聊天室消息 | WT-008 ~ WT-013 | 发送、接收、撤回、删除 |
| 私聊消息 | WT-014 ~ WT-018 | 发送、接收、撤回、删除 |
| 断线重连 | WT-019 ~ WT-024 | 网络断开、重连恢复、消息续发 |
| 消息管理 | WT-025 ~ WT-037 | 消息已读、未读计数、通知通道、conn_id 隔离与伪造防护 |

测试文档按模块拆分维护，当前对应关系：

| 测试文档 | 覆盖范围 |
|----------|----------|
| `tests/websocket_notifications.md` | 通知通道、未读角标、心跳隔离 |
| `tests/multi_terminal_sessions.md` | 终端去重、会话在线状态、宽限期、单终端登出 |
| `tests/room_invite.md` | 聊天室公开性、邀请、同意/拒绝 |
| `tests/auth_and_room_display.md` | 邮箱登录、用户显示模式、房间列表计数与删除 |

### 安全（ST）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 认证授权 | ST-001 ~ ST-007 | 越权访问、未授权访问 |
| 输入校验 | ST-008 ~ ST-013 | SQL注入、XSS、参数校验 |
| 密码安全 | ST-014 ~ ST-018 | 弱密码、密码加密验证 |

### 移动端（MT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 登录注册 | MT-001 ~ MT-006 | 手机端登录流程 |
| 消息列表 | MT-007 ~ MT-012 | 列表展示、未读提示 |
| 聊天窗口 | MT-013 ~ MT-018 | 消息收发、文件预览 |
| 通讯录 | MT-019 ~ MT-023 | 在线状态、聊天室列表 |
| 个人中心 | MT-024 ~ MT-028 | 服务器配置、修改密码 |
| WebSocket重连 | MT-029 ~ MT-033 | 移动端重连场景 |
| 兼容性测试 | MT-034 ~ MT-039 | 屏幕适配、系统版本 |
| 离线消息同步 | MT-040 ~ MT-044 | 离线登录、消息同步 |

### 性能（LT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 响应时间 | LT-001 ~ LT-004 | API响应延迟 |
| 并发测试 | LT-005 ~ LT-008 | 多用户并发消息 |
| 压力测试 | LT-009 ~ LT-012 | 大文件上传、批量消息 |

### 错误码验证（EC）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 业务错误码 | EC-001 ~ EC-020 | 各模块错误码正确性验证 |

### 搜索（SRT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 搜索聊天室消息 | SRT-001 ~ SRT-005 | 关键词搜索、分页 |
| 搜索私聊消息 | SRT-006 ~ SRT-009 | 私聊内容搜索 |
| 全局搜索 | SRT-010 ~ SRT-014 | 跨模块搜索 |
| 搜索建议 | SRT-015 ~ SRT-018 | 自动补全、搜索历史 |

### 清理（CT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 清理策略基础功能 | CT-001 ~ CT-006 | 保留期配置、清理开关 |
| 到期提醒 | CT-007 ~ CT-011 | 到期前推送、已导出提醒 |
| 清理执行 | CT-012 ~ CT-017 | 定时清理、文件完整性 |
| 导出与清理的关系 | CT-018 ~ CT-022 | 导出后清理、清理前导出 |
| 配置变更 | CT-023 ~ CT-027 | 清理开关、保留期修改 |

---



---

## 17. 当前实现架构分析（2026-12-02 更新）

> 以下基于当前实际运行的代码仓库 `D:\chat_room\backend` 分析，反映代码评审后最新的后端实现状态。

### 17.1 后端项目总览

| 项目 | 内容 |
|------|------|
| **技术栈** | **Python 3.13 + FastAPI + SQLAlchemy 2.0 + SQLite + WebSocket** |
| **启动入口** | `backend\run.py` → `app/__init__.py::create_app()` |
| **数据库** | SQLite (`backend/data/chat.db`)，使用 SQLAlchemy ORM |
| **认证方式** | JWT (HS256, 默认 240 分钟过期) + bcrypt 密码哈希 |
| **配置** | Pydantic Settings（SECRET_KEY / DATABASE_URL / ALLOWED_ORIGINS 支持环境变量覆盖） |
| **运行端口** | 8000 |

### 17.2 实际目录结构

```
backend/app/
├── __init__.py          # create_app() 工厂 + lifespan
├── main.py              # 应用实例
├── database.py          # SQLAlchemy engine/session/Base
├── api/
│   ├── __init__.py      # 路由聚合
│   ├── auth.py          # 认证 API（register/login/me）
│   ├── room.py          # 聊天室 API（列表/创建/详情/更新/删除/加入/退出/成员/邀请/角色）
│   ├── message.py       # 消息 API（发送/列表/搜索/删除/置顶/上传/下载）
│   ├── private.py       # 私聊 API（会话信息/导出）
│   ├── sessions.py      # 登录会话 API（活跃会话/终端/登出）
│   └── ws.py            # WebSocket 路由（薄层：认证 + 连接管理）
├── core/
│   ├── __init__.py
│   ├── config.py        # Settings（支持环境变量覆盖）
│   ├── security.py      # JWT + bcrypt + get_current_user
│   ├── middleware.py    # RequestLog / RateLimit / GlobalException
│   └── websocket_manager.py  # 已废弃（委托给 websocket/manager.py）
├── crud/
│   ├── __init__.py
│   ├── user.py          # 用户 CRUD（含 keyword 搜索等）
│   ├── room.py          # 聊天室 CRUD（含成员角色、批量成员数）
│   ├── room_invite.py   # 房间邀请 CRUD
│   ├── message.py       # 消息 CRUD（含 create_message 支持 private_chat_id）
│   ├── private_chat.py  # 私聊 CRUD（含 UniqueConstraint、幂等创建）
│   └── login_session.py # 登录会话 CRUD（创建/查询/失效）
├── models/
│   ├── __init__.py
│   ├── user.py          # User（活跃状态/最后登录）
│   ├── room.py          # Room + room_members 关联表
│   ├── room_invite.py   # RoomInvite（房间邀请记录）
│   ├── message.py       # Message（聊天室+私聊统一存放）
│   ├── attachment.py    # Attachment（文件附件元数据）
│   ├── private_chat.py  # PrivateChat（含 UniqueConstraint）
│   └── login_session.py # LoginSession（会话记录，含 IP/终端类型/过期时间）
├── schemas/
│   ├── __init__.py
│   ├── common.py        # PageResponse 通用分页
│   ├── user.py          # UserCreate/UserLogin/UserResponse/UserUpdate/TokenResponse
│   ├── room.py          # RoomCreate/RoomUpdate/RoomResponse/RoomMemberResponse/RoomMemberRoleUpdate
│   ├── message.py       # MessageCreate/MessageResponse/AttachmentResponse
│   └── private_chat.py  # PrivateChatResponse 等
├── services/
│   ├── __init__.py
│   ├── auth_service.py  # AuthService（注册/登录/资料）
│   ├── room_service.py  # RoomService（创建/加入/退出/成员角色/邀请/批量响应）
│   ├── message_service.py # MessageService（发送/列表/搜索/删除/置顶，支持私聊）
│   ├── file_service.py  # FileService（流式上传/下载/权限）
│   ├── notification_service.py # NotificationService（全局未读通知）
│   ├── chat_record_service.py # ChatRecordService（JSONL 聊天记录文件存储）
│   └── cleanup_service.py # CleanupService（清理/到期提醒/清理通知）
├── utils/
│   ├── __init__.py
│   ├── file_lock.py     # 跨平台文件锁
│   ├── file_utils.py    # 文件工具
│   ├── response.py      # 统一响应工具
│   └── validators.py    # 输入验证
└── websocket/
    ├── __init__.py
    ├── manager.py       # ConnectionManager（连接管理/广播）
    ├── handlers.py      # WS 消息分发（委托 MessageService）
    └── heartbeat.py     # 心跳超时清理
```

### 17.3 已实现的路由与接口

| 路由前缀 | 文件 | 接口列表 |
|---------|------|---------|
| `/api/auth` | `api/auth.py` | POST `/register`, POST `/login`, GET `/me`, PUT `/me` |
| `/api/rooms` | `api/room.py` | GET 列表, POST 创建, GET `/invitable-users`, GET `/invites`, GET `/{id}`, PUT `/{id}`, DELETE `/{id}`, POST `/{id}/join`, POST `/{id}/leave`, GET `/{id}/members`, DELETE `/{id}/members/{user_id}`, PUT `/{id}/members/{user_id}/role`, POST `/{id}/invites`, POST `/invites/{invite_id}/accept`, POST `/invites/{invite_id}/reject`, GET `/{id}/export` |
| `/api/messages` | `api/message.py` | GET `/room/{room_id}`, POST ``（发送）, GET `/search`, DELETE `/{id}`, POST `/{id}/pin`, POST `/upload`, GET `/files/{attachment_id}/info`, GET `/files/{attachment_id}/download` |
| `/api/private` | `api/private.py` | GET `/{target_user_id}`, GET `/{target_user_id}/export` |
| `/api/sessions` | `api/sessions.py` | GET `/active`, GET `/active/{user_id}/terminals`, POST `/logout` |
| `/api/health` | `app/__init__.py` | GET ``（健康检查） |
| `/ws` | `api/ws.py` | WS `/room/{room_id}`, WS `/private/{private_chat_id}`, WS `/notifications`, WS `/{room_id}`（兼容旧版） |
| `/static` | `app/__init__.py` | 静态文件挂载（UPLOAD_DIR） |

> 当前不存在 `/api/admin/*` 系统管理员路由。

### 17.4 核心模块分析

| 模块 | 文件 | 功能 |
|------|------|------|
| **数据库** | `app/database.py` | SQLAlchemy 引擎、SessionLocal、Base、get_db 依赖注入 |
| **配置** | `app/core/config.py` | Pydantic Settings，SECRET_KEY/DATABASE_URL/ALLOWED_ORIGINS 支持环境变量覆盖 |
| **安全** | `app/core/security.py` | bcrypt 密码哈希、JWT 发放/验证、get_current_user 依赖注入 |
| **中间件** | `app/core/middleware.py` | 请求日志、速率限制（定期清理）、全局异常兜底 |
| **CRUD 层** | `app/crud/*.py` | 数据访问，不支持业务逻辑 |
| **Services 层** | `app/services/*.py` | 业务逻辑（认证/聊天室/消息/文件/通知），HTTP 与 WS 统一走此层 |
| **聊天记录服务** | `app/services/chat_record_service.py` | JSONL 文件存储：写入/读取/统计/清理 |
| **清理服务** | `app/services/cleanup_service.py` | 定时清理过期记录、到期提醒、清理通知 |
| **文件锁** | `app/utils/file_lock.py` | 跨平台文件锁（Windows msvcrt / POSIX fcntl） |
| **WebSocket** | `app/websocket/*.py` | 实时通信：连接管理、消息分发（委托 Services）、心跳 |

### 17.5 主要设计差异（设计 vs 实际实现）

| 设计文档 v1.x | 当前实际实现 | 状态 |
|-------------|------------|------|
| 消息 JSONL 文件存储 | ✅ JSONL 文件 + `messages` 表索引 | ✅ 已恢复（2026-11-24） |
| 消息 ID `{sender_id}_{timestamp_ms}` | 数据库自增整数 ID | ✅ 简化 |
| 双 Token 机制（2h + 7d） | 单 JWT Token（默认 4 小时） | ✅ 简化 |
| 邮箱验证码登录 | 用户名/邮箱+密码登录 | ✅ 简化 |
| 文件上传一次性读入 | 1MB 流式写入 | ✅ 已完成 |
| Excel 等脚本/文档类扩展可上传 | 扩展白名单已收紧（排除可执行/可渲染类型） | ✅ 已修复 |
| `core/file_storage.py` 双套文件实现 | 已删除，仅保留 `services/file_service.py` | ✅ 已修复 |
| HTTP API 直接调 CRUD | 全部路由走 Services | ✅ 已修复 |
| WS 消息直接操作 CRUD | WS 委托 `MessageService` | ✅ 已修复 |
| 速率限制内存无限增长 | 定期清理（5min/10000 条） | ✅ 已修复 |
| SECRET_KEY 硬编码 | 支持环境变量覆盖 | ✅ 已修复 |
| 下载无安全头 | 响应带 `X-Content-Type-Options: nosniff` | ✅ 已修复 |
| 系统级管理员（user/admin） | 已移除，改为群内 `founder/admin/member` 角色 | ✅ 已重构 |
| 入群申请与管理员审批 | 已移除；公开房间直接加入，不公开房间通过邀请加入 | ✅ 已简化 |
| 邀请需管理员二次审批 | 已移除；被邀请人接受/拒绝即为最终结果 | ✅ 已简化 |

### 17.6 数据库模型实现对照

| 模型 | 表名 | 关系/约束 | 说明 |
|------|------|----------|------|
| User | `users` | username 唯一、is_active | 无系统级角色 |
| Room | `rooms` | owner_id FK、max_members、is_active | 创建者自动成为群主 |
| room_members | `room_members` | 联合主键 (room_id, user_id)、role | 成员关联及群内角色 |
| RoomInvite | `room_invites` | unique(room_id, invitee_id)、status | 房间邀请记录 |
| Message | `messages` | 复合索引 (room_id, created_at) | 聊天室+私聊统一存放 |
| Attachment | `attachments` | message_id FK | 文件附件元数据 |
| PrivateChat | `private_chats` | UNIQUE(user1_id, user2_id) | 私聊会话 |
| LoginSession | `login_sessions` | session_id 唯一 | 登录会话记录（含 IP/终端类型/过期时间） |

> 当前不实现 `room_applications`：系统无入群申请与审批流程。
> `user_blocks`、`message_read_status` 仍为未实现模型。

### 17.7 当前已完成的代码评审修复项

| 编号 | 内容 | 级别 | 提交 |
|------|------|------|------|
| #25,#27-#29 | email-validator、PageResponse、删除 write_user.py、复合索引 | 低/中 | `a14f373` |
| #32 | auth_service 统一顶部导入 | 低 | `80bdb10` |
| #33-#34 | 移除消息文件写入、sender 兜底 | 中/低 | `24534d8` |
| #35-#37 | 流式上传、下载接口、配置统一 | 高/低 | `e545394` |
| #38-#39 | room 批量成员数、count 代替 len | 中/低 | `243e5f5` |
| #40-#41 | 系统统计按天过滤、搜索下沉 SQL | 中/低 | `7d898cf` |
| #42-#44,#46-#49 | 配置环境变量、速率限制清理、异常兜底、文件存储 deprecated | 高低 | `2a65a15` |
| #51-#53 | API 走 Services、WS 委托服务层、移除旧文件存储 | 高/中 | `23ce8c9` |
| 安全汇总 | 扩展白名单收紧、nosniff 头 | 高/中 | `96a9702` |
| F-01~F-16 | 前端 review 修复：API 路径对齐、DELETE /rooms、Nginx 部署参考、删除废弃文件、snake_case 统一、分页滚动、样式合并、vite ESM 兼容 | 高/中/低 | `47f42e3`~`edf56ec` |

### 17.8 WebSocket 实时通信（当前架构）

- **路由**：`/ws/room/{room_id}`, `/ws/private/{private_chat_id}`, `/ws/notifications`, `/ws/{room_id}`（兼容旧版）
- **认证层**：`api/ws.py` 校验 JWT Token（query parameter `token`），验证房间/私聊成员资格
- **消息处理**：`websocket/handlers.py` 委托 `MessageService` 处理消息业务（发送/删除/置顶）
- **消息类型**：
  - `ping` / `pong`：心跳
  - `new_message`：聊天室/私聊消息广播
  - `edit_message` / `delete_message` / `pin_message`：消息操作（委托 Service）
  - `typing` / `stop_typing` / `read`：状态通知
  - `join_room` / `leave_room`：加入/离开通知
- **心跳**：`websocket/heartbeat.py` HeartbeatMonitor 自动追踪

#### 数据流

```
客户端 -> WS /ws/room/5?token=xxx -> api/ws.py（验证JWT + 成员检查）
  -> websocket/handlers.handle_message(raw, user_id, scope, db)
    -> type == 'new_message'     -> MessageService.send_message() + broadcast
    -> type == 'delete_message'  -> MessageService.delete_message() + broadcast
    -> type == 'pin_message'     -> MessageService.pin_message() + broadcast
    -> type == 'ping'            -> 回复 pong

客户端 -> WS /ws/notifications?token=xxx -> api/ws.py（仅验证JWT，不检查成员）
  -> 常连接收 new_message_notification
  -> notification_service.send_message_notification()
       -> 房间消息: 推送给房间成员（除发送者）
       -> 私聊消息: 推送给另一位参与者
```

### 17.9 项目亮点

| 方面 | 说明 |
|------|------|
| **分层清晰** | API → Services → CRUD → Models，HTTP 路由 + WebSocket 均走 Services |
| **类型安全** | SQLAlchemy ORM + Pydantic schemas + 类型注解 |
| **实时通信** | WebSocket 双通道（消息 + 在线计数） |
| **文件上传** | 流式写入 + 扩展白名单 + nosniff 安全头 |
| **群内权限体系** | 以房间为边界的三级角色 `founder/admin/member`，不设系统级管理员 |
| **安全性** | bcrypt + JWT + 环境变量配置 + 速率限制 |
| **可维护性** | 统一配置（Pydantic Settings）、批量查询优化、代码评审已全部落实 |

### 17.10 多终端会话去重（2026-12-11 更新）

#### 17.10.1 终端身份定义

- 终端身份 = `(归一化 IP, terminal_type)`
- IP 归一化规则：`localhost` → `127.0.0.1`；IPv6 回环 `::1` → `127.0.0.1`；IPv4 映射 IPv6（如 `::ffff:127.0.0.1`）先转换为 IPv4；回环地址统一归一为 `127.0.0.1`；其余地址使用标准压缩格式
- `terminal_type` 统一转小写并去除首尾空白；空值按 `unknown` 处理
- 同一终端重复登录时，旧会话在创建新会话前被置为 `is_active = False`；查询侧仍保留“同终端取最新会话”的兜底去重

#### 17.10.2 API 行为

| API | 行为 |
|-----|------|
| `GET /api/sessions/active` | 按用户聚合返回；`terminal_count` 为去重终端数；每项内嵌去重后的 `terminals`，按登录时间倒序 |
| `GET /api/sessions/active/{user_id}/terminals` | 按终端去重并保留最新登录会话；按登录时间倒序返回 |
| `POST /api/sessions/logout` | 携带 `session_id` 时，仅失效该登录会话并仅关闭对应 WebSocket；无 `session_id` 时兼容旧逻辑退出全部终端；`session_id` 与 Token 不匹配或不属于当前用户时返回 401 |

- 查看本人终端返回完整 IP；查看他人终端返回脱敏 IP；终端列表均不返回 `session_id`
- `get_current_user` 校验 JWT 中的 `session_id` 是否属于当前用户且仍活跃；不带 `session_id` 的旧 Token 保持兼容

#### 17.10.3 前端展示

- 侧边栏用户项右侧显示 `N个终端`；点击展开，再次点击折叠
- 展开列表独占用户项下一行，不再覆盖用户名、在线状态或未读徽标
- 同一浏览器重复登录显示为 1 个终端；不同 IP 或不同终端类型仍分别展示

#### 17.10.4 测试说明

详细测试用例统一维护在 `tests/README.md` 索引的测试文档中；多终端会话用例见 `tests/multi_terminal_sessions.md`。本设计文档仅维护测试范围索引与设计变更，不重复展开逐步测试步骤。


### 17.11 登录会话在线状态同步（2026-12-11 更新）

#### 17.11.1 状态来源与同步策略

- 数据库 `login_sessions.is_active` 是终端列表与在线状态展示的唯一持久化来源。
- WebSocket 管理器中的 `active_connections` 是当前进程内的实时连接来源。
- 登录会话与实时连接的同步规则：
  1. 后端启动时清空内存连接状态并执行一次同步；仅清理超过宽限期仍未重连的历史活跃会话，宽限期内的会话保留重连窗口。
  2. 正常运行时每 70 秒执行一次同步。
  3. 同步粒度为 `session_id`，不是用户；同一用户 A 终端在线不能保住 B 终端的过期会话。
  4. 某终端最后一个 WebSocket 断开时写入 `last_disconnected_at`；距该时间不足 180 秒时保留，超过宽限期仍未重连才置为离线。
  5. 旧数据缺少 `last_disconnected_at` 时退化使用 `last_seen_at`；两者都为空时直接判定可离线。
  6. 过期会话优先按 `expires_at` 清理，与 Token 过期规则保持一致。
  7. 服务关闭时跳过宽限期，强制将全部活跃会话置为离线。
- 默认时序为：客户端心跳 25s < 服务端检查 45s < 心跳超时 60s < 离线宽限期 180s；同步间隔 70s 只决定状态落库的及时性。

#### 17.11.2 WebSocket 连接恢复与心跳

- 全局通知连接、房间连接与私聊连接建立时均从 JWT 提取 `session_id`，恢复对应记录为 `active` 并刷新 `last_seen_at`。
- 连接欢迎消息返回服务端生成的 `conn_id`；客户端收到 `pong` 应答时携带该 ID，服务端据此精确更新对应连接的 `last_pong`。
- 心跳超时连接统一走 `manager.disconnect()`，确保 `active_connections`、房间映射、私聊映射和 `notification_connections` 同步清理。
- 前端 `realtimeConfig.js` 与后端 Settings 使用同一组时序约束：`reconnect < heartbeat timeout < offline grace + sync interval`。

#### 17.11.3 关键测试点

- 后端重启后超过宽限期的历史假在线会话被清理，宽限期内的会话仍可重连。
- 创建已久但刚断开的会话，在 180 秒宽限期内不被误判离线。
- 超过 180 秒且未重新建立 WebSocket 的会话被置为离线。
- 同一用户一条连接持续心跳，另一条超时连接仍被精确清理。
- 过期 active 会话在查询或同步时被清理。
- 服务关闭会取消后台任务并关闭全部连接。
