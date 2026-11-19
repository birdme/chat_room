# 内网聊天室系统详细设计说明书

## 文档信息
- 版本：v1.7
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
         |  | (用户/会话) |   │ (聊天记录)  |     |
         |  +----------+   +----------+     |
         +---------------------------------+
`

### 1.2 技术栈
- 后端：Python 3.10 + FastAPI
- 数据库：SQLite
- WebSocket：FastAPI WebSocket
- 认证：JWT Token
- 文件存储：本地文件系统

---

## 2. 功能模块设计

### 2.1 用户模块 (Auth)
- 用户注册（邮箱+密码）
- 用户登录
- 邮箱验证码
- Token刷新
- 多点登录支持

### 2.2 聊天室模块
- 创建聊天室
- 解散聊天室
- 申请加入
- 审批加入
- 成员管理
- 发送消息（文件存储）

### 2.3 私聊模块
- 发起私聊
- 发送消息（文件存储）
- 查看历史（默认2天）
- 导出聊天记录

### 2.4 文件模块
- 文件上传
- 文件下载
- 文件类型校验
- 文件大小限制

---

## 3. 数据库设计

### 3.1 表总览

| 表名 | 说明 |
|------|------|
| users | 用户表 |
| login_sessions | 登录会话表 |
| chat_rooms | 聊天室表 |
| chat_room_members | 聊天室成员表 |
| chat_room_applications | 聊天室申请表 |
| user_blocks | 用户黑名单表 |
| active_sessions | 实时在线会话视图 |
| message_read_status | 未读消息状态表 |

> **说明**：所有聊天消息均使用文件存储，不存数据库。数据库仅存储用户、会话、黑名单、未读状态等辅助数据。

### 3.2 详细表结构

#### 3.2.1 users - 用户表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 用户ID |
| email | TEXT | UNIQUE NOT NULL | 邮箱，用于注册和登录 |
| password_hash | TEXT | NOT NULL | 密码哈希 |
| username | TEXT | UNIQUE NOT NULL | 用户名，登录后可设置 |
| status | TEXT | NOT NULL DEFAULT 'offline' | 在线状态（online/offline） |
| avatar_color | TEXT | DEFAULT 'blue' | 头像颜色 |
| created_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 更新时间 |

**关联关系**：
- 一对多 → messages（sender_id）
- 一对多 → login_sessions（user_id）
- 多对多 → rooms（通过 room_members 中间表）
- 一对多 → room_applications（user_id）
- 一对多 → private_chats（user_id, target_user_id）
- 一对多 → email_codes（user_id）

#### 3.2.2 login_sessions - 登录会话表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 会话ID |
| user_id | INTEGER | NOT NULL, FK = users.id | 用户ID |
| token | TEXT | UNIQUE NOT NULL | Token |
| user_agent | TEXT | | 终端类型（如 Chrome / 微信内置浏览器） |
| ip_address | TEXT | | 客户端IP地址 |
| client_name | TEXT | | 客户端自定义名称（如"我的办公PC"），可选 |
| avatar_color | TEXT | DEFAULT blue | 会话头像颜色 |
| created_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| expires_at | DATETIME | NOT NULL | 过期时间 |

**说明**：
- 同一用户可在多个终端同时在线，每个会话显示为独立的一行
- 通过 user_agent 可判断终端类型（pc/mobile）
- 私聊时按 login_session_id 投递，确保消息推送到对应的终端会话

#### 3.2.3 chat_rooms - 聊天室表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 聊天室ID |
| name | TEXT | NOT NULL | 聊天室名称 |
| description | TEXT | | 聊天室描述 |
| avatar | TEXT | | 聊天室头像URL |
| creator_id | INTEGER | NOT NULL, FK = users.id | 创始人ID |
| max_members | INTEGER | DEFAULT 200 | 最大成员数 |
| join_type | TEXT | DEFAULT invite | 加入方式: invite(邀请制)/approval(审批制)/open(开放加入) |
| status | TEXT | DEFAULT active | 状态: active(活跃)/archived(归档)/dismissed(解散) |
| last_message_at | DATETIME | | 最后一条消息的时间（列表排序用） |
| created_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 更新时间 |

**说明**：
- last_message_at 用于聊天室列表按最近活跃排序
- 成员超出 max_members 后不可再加入
- dismissed 状态的聊天室对所有成员只读

#### 3.2.4 chat_room_members - 聊天室成员表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 成员ID |
| room_id | INTEGER | NOT NULL, FK = chat_rooms.id | 聊天室ID |
| user_id | INTEGER | NOT NULL, FK = users.id | 用户ID |
| role | TEXT | NOT NULL DEFAULT member | 角色(founder/admin/member) |
| joined_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 加入时间 |
| invited_by | INTEGER | FK = users.id | 邀请人ID |
| nickname | TEXT | | 群昵称 |
| last_read_time | DATETIME | DEFAULT CURRENT_TIMESTAMP | 最后阅读时间，用于未读数计算 |

**约束**：UNIQUE(room_id, user_id) — 同一用户在聊天室中只能有一条成员记录

**说明**：
- member 角色不能邀请其他人加入审批制的聊天室
- last_read_time 用于计算消息未读数

#### 3.2.5 chat_room_applications - 聊天室申请表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 申请ID |
| room_id | INTEGER | NOT NULL, FK = chat_rooms.id | 聊天室ID |
| user_id | INTEGER | NOT NULL, FK = users.id | 申请人ID |
| status | TEXT | NOT NULL DEFAULT pending | 状态: pending(待审批)/approved(通过)/rejected(拒绝) |
| created_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 申请时间 |
| processed_at | DATETIME | | 处理时间 |
| handled_by | INTEGER | FK = users.id | 处理人ID |
| reason | TEXT | | 申请理由或拒绝原因 |

**约束**：UNIQUE(room_id, user_id) — 同一用户对同一聊天室只能有一条未完成的申请

**说明**：
- 只有 join_type = approval 的聊天室需要审批
- pending 状态的申请允许用户自行撤销
- 审批时系统检查是否已达 max_members 上限


#### 3.2.6 user_blocks - 用户黑名单表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 记录ID |
| blocker_id | INTEGER | NOT NULL, FK = users.id | 拉黑者用户ID |
| blocked_id | INTEGER | NOT NULL, FK = users.id | 被拉黑用户ID |
| created_at | DATETIME | NOT NULL DEFAULT CURRENT_TIMESTAMP | 拉黑时间 |

**约束**：UNIQUE(blocker_id, blocked_id) — 不允许重复拉黑

**说明**：
- 黑名单是单向的：A 拉黑 B 后，B 不能给 A 发私聊
- 拉黑后双方在聊天室中均可见对方消息
- 解除拉黑即删除对应记录，恢复私聊能力

#### 3.2.7 active_sessions - 实时在线会话视图
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| session_id | INTEGER | PRIMARY KEY | 会话ID（关联login_sessions.id） |
| user_id | INTEGER | NOT NULL | 用户ID |
| username | TEXT | NOT NULL | 用户名 |
| avatar_color | TEXT | | 头像颜色 |
| terminal_type | TEXT | | 终端类型（pc / mobile），由user_agent判定 |
| ip_address | TEXT | | 客户端IP地址 |
| client_name | TEXT | | 客户端自定义名称 |
| last_active_at | DATETIME | NOT NULL | 最后活跃时间 |

**说明**：
- 该视图并非物理表，而是由后端实时聚合 `login_sessions` 中 `expires_at > NOW()` 的未过期会话生成
- 同一用户可在多个终端同时在线，每个会话显示为独立的一行
- 通过 `ip_address` 区分同一终端类型下的不同设备（如两台PC）
- `terminal_type` 根据 `user_agent` 判断：包含 "Mobile" 等移动端标识视为 `mobile`，其余视为 `pc`
- 用户私聊时按 `session_id` 投递，确保消息推送到对应的终端会话

### 3.2.8 message_read_status - 未读消息状态表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| user_id | INTEGER | NOT NULL, FK, (user_id, room_id) 联合主键 | 用户ID |
| room_id | INTEGER | NOT NULL, FK, (user_id, room_id) 联合主键 | 聊天室ID |
| last_read_time | DATETIME | NOT NULL | 最后阅读时间 |
| updated_at | DATETIME | NOT NULL | 更新时间 |

**说明**：
- 采用 (user_id, room_id) 联合主键，每用户每聊天室一条记录
- 通过 last_read_time 与消息的时间戳比对，计算未读消息数
- 不依赖任何自增ID，避免引用索引表ID的问题

---

## 4. 聊天文件存储规则

### 4.1 文件命名规则

#### 私聊
- 格式：`private_{小用户ID}-{大用户ID}.json`
- 例如用户A（ID=3）与用户B（ID=8）的私聊记录 → `private_3-8.json`

#### 聊天室
- 格式：`room_{room_id}.json`
- 例如ID为5的聊天室记录 → `room_5.json`

#### 文件存储示例
```
chat_records/
├── private_1-2.json
├── private_4-9.json
└── room_5.json
```

### 4.2 文件格式
- 每行一条JSON记录（JSONL格式）
- 每条记录的字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| msg_id | string | 消息唯一ID，格式 `{sender_id}_{timestamp_ms}` |
| sender_id | number | 发送者用户ID |
| sender_name | string | 发送者用户名 |
| content | string | 消息内容（文本消息） |
| timestamp | string | ISO 8601格式时间戳 |
| msg_type | string | 消息类型：text / file / image |
| file_name | string | 文件名（当msg_type为file或image时） |
| file_size | number | 文件大小（字节，当msg_type为file或image时） |

#### 示例记录
`{`"msg_id"`: `"3_1743782400123"`, `"sender_id"`: 3, `"sender_name"`: `"userA"`, `"content"`: `"你好！"`, `"timestamp"`: `"2025-04-04T12:00:00.123Z"`, `"msg_type"`: `"text"`}`
`{`"msg_id"`: `"5_1743782500456"`, `"sender_id"`: 5, `"sender_name"`: `"userB"`, `"content"`: `"收到"`, `"timestamp"`: `"2025-04-04T12:01:40.456Z"`, `"msg_type"`: `"text"`}`

### 4.3 核心设计理念

1. **文件化存储**：不使用数据库存储消息，完全依赖文件系统
2. **简化架构**：避免消息数据库的高并发写入压力，适合内网低并发场景
3. **易于维护**：可直接查看和备份文件，运维简单
4. **单文件设计**：每个聊天会话一个文件，写入时追加，读取时按行解析
5. **消息ID策略**：`{sender_id}_{timestamp_ms}` 复合结构，天然记录发送者身份与时间戳，排序依赖文件中行的物理追加顺序，兼顾发送者可追溯性

> 注意：同一毫秒内同一用户发送多条消息的概率极低，可忽略冲突风险。消息的全局排序依据文件中行的物理追加顺序（后追加的行即较新的消息）。

### 4.4 并发写入保护

#### 4.4.1 文件锁实现示例（Python）

> **说明**：以下实现同时兼容 Linux（fcntl）和 Windows（portalocker），
> 使用非阻塞模式+重试机制（最多3次，间隔100ms），与失败处理策略保持一致。

`python
import logging
import os

logging.basicConfig(level=logging.INFO)
import time

def write_message(file_path, message, max_retries=3, retry_interval=0.1):
    """向聊天文件追加消息，使用文件锁防止并发写入冲突。
    
    参数:
        file_path: 聊天文件路径
        message: 待写入的消息文本
        max_retries: 最大重试次数（默认3次）
        retry_interval: 重试间隔秒数（默认100ms）
        
    返回:
        True 写入成功，False 超过重试次数后仍无法获取锁
        
    异常:
        非锁相关的 IO 异常会直接向上抛出
    """
    # Linux / macOS 使用 fcntl.flock
    if os.name == 'posix':
        import fcntl
        for attempt in range(max_retries):
            try:
                with open(file_path, 'a') as f:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    try:
                        f.write(message + '\\n')
                        f.flush()
                        return True
                    finally:
                        fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except BlockingIOError:
                if attempt == max_retries - 1:
                    logging.error('写入文件 %s 失败：超过最大重试次数（%d 次）仍无法获取文件锁', file_path, max_retries)
                    return False
                time.sleep(retry_interval)
    # Windows 使用 portalocker 库（需先安装：pip install portalocker）
    else:
        import portalocker
        for attempt in range(max_retries):
            try:
                with open(file_path, 'a') as f:
                    portalocker.lock(f, portalocker.LOCK_EX | portalocker.LOCK_NB)
                    try:
                        f.write(message + '\\n')
                        f.flush()
                        return True
                    finally:
                        portalocker.unlock(f)
            except portalocker.LockException:
                if attempt == max_retries - 1:
                    logging.error('写入文件 %s 失败：超过最大重试次数（%d 次）仍无法获取文件锁', file_path, max_retries)
                    return False
                time.sleep(retry_interval)
`

> **注意**：Windows 环境下需要先安装 portalocker：pip install portalocker

## 5. API接口设计

### 5.1 用户模块

#### 5.1.1 注册
- URL: POST /api/auth/register
- 请求体: { email, password, username? }
- 响应: { user_id, email, username }

#### 5.1.2 登录
- URL: POST /api/auth/login
- 请求体: { email, password }
- 响应: { token, user_id, email, username }

#### 5.1.3 发送验证码
- URL: POST /api/auth/send_code
- 请求体: { email }
- 响应: { message }

#### 5.1.4 验证码登录
- URL: POST /api/auth/login_code
- 请求体: { email, code }
- 响应: { token, user_id, email, username }

#### 5.1.5 刷新Token
- URL: POST /api/auth/refresh
- 请求头: Authorization: Bearer {token}
- 响应: { token }

#### 5.1.6 登出
- URL: POST /api/auth/logout
- 请求头: Authorization: Bearer {token}
- 响应: { message }


#### 5.1.7 拉黑用户
- URL: POST /api/users/{target_user_id}/block
- 请求头: Authorization: Bearer {token}
- 响应: { message, blocked_id, created_at }
- 说明: 将指定用户加入黑名单，拉黑后不再接收对方的私聊消息

#### 5.1.8 取消拉黑
- URL: DELETE /api/users/{target_user_id}/block
- 请求头: Authorization: Bearer {token}
- 响应: { message }
- 说明: 将指定用户从黑名单中移除

#### 5.1.9 获取黑名单列表
- URL: GET /api/users/me/blocks
- 请求头: Authorization: Bearer {token}
- 响应: { total, blocks: [{ blocked_id, username, blocked_at }] }
- 说明: 分页返回当前用户的黑名单列表，按拉黑时间倒序
### 5.2 聊天室模块

#### 5.2.1 创建聊天室
- URL: POST /api/rooms
- 请求头: Authorization: Bearer {token}
- 请求体: { name }
- 响应: { room_id, name, created_at }

#### 5.2.2 解散聊天室
- URL: DELETE /api/rooms/{room_id}
- 请求头: Authorization: Bearer {token}
- 响应: { message }

#### 5.2.3 申请加入
- URL: POST /api/rooms/{room_id}/apply
- 请求头: Authorization: Bearer {token}
- 响应: { application_id, status }

#### 5.2.4 审批加入
- URL: POST /api/rooms/{room_id}/applications/{application_id}
- 请求头: Authorization: Bearer {token}
- 请求体: { action } (approve/reject)
- 响应: { message }

#### 5.2.5 获取我的入群申请
- URL: GET /api/applications/mine
- 请求头: Authorization: Bearer {token}
- 参数: status? (pending/approved/rejected)
- 响应: { total, applications: [...] }
- 说明: 查看当前用户发送的所有入群申请，支持按状态过滤

#### 5.2.6 获取房间待审核申请数量
- URL: GET /api/rooms/{room_id}/applications/pending-count
- 请求头: Authorization: Bearer {token}
- 响应: { room_id, pending_count }
- 说明: 房间主人或管理员查看该房间的待审核申请数量

#### 5.2.7 获取成员列表
- URL: GET /api/rooms/{room_id}/members
- 请求头: Authorization: Bearer {token}
- 响应: { members: [...] }

#### 5.2.8 获取聊天室历史消息
- URL: GET /api/rooms/{room_id}/messages
- 请求头: Authorization: Bearer {token}
- 参数（三选一，互斥）:
  - `days`: 按天数查询，默认2天，可传任意正整数；最大范围为 retention_days（当前2天）
  - `start_time&end_time`: 按精确时间范围查询，格式为 `YYYY-MM-DD HH:mm:ss` 或 Unix 时间戳（秒）
  - 不传：默认返回最近2天的消息
- 约束: start_time 和 end_time 必须同时传入；时间范围不得超出 retention_days 设置的保留期
- 响应: { messages: [...] }
- 说明: 前端UI默认展示2天。支持按天数或精确时间范围查询保留期内的历史记录。

#### 5.2.9 导出聊天室聊天记录
- URL: GET /api/rooms/{room_id}/export
- 请求头: Authorization: Bearer {token}
- 响应: 文件下载（.txt格式）

### 5.3 私聊模块

#### 5.3.1 发起/获取私聊
- URL: GET /api/private/{target_user_id}
- 请求头: Authorization: Bearer {token}
- 响应: { chat_file_path, messages? }

#### 5.3.2 获取私聊历史消息
- URL: GET /api/private/{target_user_id}/messages
- 请求头: Authorization: Bearer {token}
- 参数: days? (默认2天，可传任意正整数；最大范围为 retention_days 保留天数)
- 响应: { messages: [...] }

#### 5.3.3 导出私聊聊天记录
- URL: GET /api/private/{target_user_id}/export
- 请求头: Authorization: Bearer {token}
- 响应: 文件下载（.txt格式）

#### 5.3.4 私聊实时通信（WebSocket）
- **连接入口**: 统一使用 WS /ws?token={token} 建立连接，认证后分配私聊通道
- **私聊通道隔离**: 服务端根据用户ID维护独立的私聊会话列表，仅向会话双方推送消息
- **私聊专用事件类型**:
  - private_message — 发送/接收私聊消息（参考 5.4.3 节）
  - private_typing — 输入状态通知: { type: "private_typing", target_user_id, status: "typing"|"idle" }
  - private_read — 已读回执: { type: "private_read", sender_id, last_read_message_id }
  - private_online — 在线状态推送: { type: "private_online", target_user_id, online: true|false }
- **消息同步机制**:
  - 用户上线后自动拉取离线期间未读私聊消息
  - 消息送达确认（ACK）机制：客户端收到消息后响应 { type: "message_ack", message_id }
  - 消息队列：服务端暂存离线消息，用户上线后按时间顺序推送
- **连接管理**:
  - 心跳: 客户端每30秒发送 { type: "ping" }，服务端回复 { type: "pong" }
  - 重连: 客户端断线后自动重连，携带 last_message_id 参数恢复消息同步

### 5.4 消息模块（WebSocket）

#### 5.4.1 WebSocket连接
- URL: WS /ws?token={token}

#### 5.4.2 发送聊天室消息
- **请求**:
  ```json
  {
    "type": "room_message",
    "room_id": "房间ID",
    "content": "消息内容",
    "msg_type": "text",
    "file_id": "文件ID",
    "file_name": "文件名",
    "file_size": 1024,
    "file_url": "文件访问URL"
  }
  ```
  - 说明: msg_type 取值为 text | file | image，默认为 text；msg_type 为 file/image 时需附带文件相关字段
- **响应**: { type: "message_sent", message_id }

#### 5.4.3 发送私聊消息
- **请求**:
  ```json
  {
    "type": "private_message",
    "target_user_id": "目标用户ID",
    "content": "消息内容",
    "msg_type": "text",
    "file_id": "文件ID",
    "file_name": "文件名",
    "file_size": 1024,
    "file_url": "文件访问URL"
  }
  ```
  - 说明: msg_type 取值为 text | file | image，默认为 text；msg_type 为 file/image 时需附带文件相关字段
- 黑名单拦截: 若目标用户已将当前用户拉黑，发送私聊消息时将返回错误码 3003
- **响应**: { type: "message_sent", message_id }


#### 5.4.4 撤回聊天室消息
- 请求: { type: recall_room_message, room_id, message_id }
- 响应: { type: message_recalled, room_id, message_id, recalled_by, original_sender }
- 说明: 消息发送后 2 分钟内可撤回，撤回后在聊天室显示为"消息已被撤回"

#### 5.4.5 删除聊天室消息（管理员）
- 请求: { type: delete_room_message, room_id, message_id }
- 响应: { type: message_deleted, room_id, message_id, deleted_by }
- 说明: 仅聊天室管理员或系统管理员可删除消息，删除后对所有人不可见

#### 5.4.6 撤回私聊消息
- 请求: { type: recall_private_message, target_user_id, message_id }
- 响应: { type: private_message_recalled, target_user_id, message_id, recalled_by }
- 说明: 同聊天室撤回规则（2分钟内）

#### 5.4.7 删除私聊消息（单侧删除）
- 请求: { type: delete_private_message, target_user_id, message_id, side }
- 响应: { type: private_message_deleted, target_user_id, message_id, deleted_by }
- 说明: side = own 仅删除自己的视图（对方仍可见）；side = both 双侧删除（需双方同意）

### 5.5 文件模块

#### 5.5.1 上传聊天室文件
- URL: POST /api/rooms/{room_id}/files
- 请求头: Authorization: Bearer {token}
- 请求体: multipart/form-data (file)
- 响应: { file_id, file_name, file_size, mime_type }

#### 5.5.2 下载文件
- URL: GET /api/files/{file_id}
- 请求头: Authorization: Bearer {token}
- 响应: 文件二进制数据
#### 5.5.3 上传私聊文件
- URL: POST /api/private/files
- 请求头: Authorization: Bearer {token}
- 请求体: multipart/form-data
  - file: 文件数据
  - target_user_id: 目标用户ID
- 响应: { file_url, file_name, file_size, uploaded_at }
- 说明: 私聊文件上传后返回文件URL，发送私聊消息时引用该URL即可


---



#### 5.4.8 系统消息（System Notice）
系统消息由服务端主动推送，用于通知用户聊天记录的保留/清理策略，不属于用户发送的聊天消息。

- **系统消息格式**：
  ```json
  {
    "type": "system_notice",
    "sub_type": "retention_warning" | "cleanup_notification",
    "chat_type": "private" | "room",
    "chat_id": "会话ID（对方用户ID或房间ID）",
    "chat_name": "会话名称",
    "content": "消息正文",
    "retention_days": 2,
    "expires_at": "过期时间ISO格式时间戳"
  }
  ```

- **消息类型说明**：
  - `retention_warning` — 聊天记录即将过期提醒（过期前提醒）
  - `cleanup_notification` — 聊天记录已清理通知（过期后自动发送）

- **触发时机**：
  - 用户打开聊天窗口时，若距离过期不足1天，自动推送 `retention_warning`
  - 聊天记录被清理后，用户再次打开该会话时，自动推送 `cleanup_notification`
  - 每日定时任务扫描即将过期的会话，向活跃用户推送到期提醒

- **客户端处理**：
  - 系统消息在聊天窗口中显示，不写入聊天记录文件
  - 使用特殊样式（如灰色底色+图标 🕐/🗑️）与普通消息区分
  - 不参与消息计数/未读标记
  - **无需用户手动确认**：不设确认/关闭按钮，用户看完后自动标记为已读即可
  - **已读标记机制（方案A）**：
    - 用户打开聊天窗口时，前端自动获取该会话的最新系统消息列表
    - 服务端检测到用户进入会话（通过调用 GET /api/rooms/{room_id}/messages 或 GET /api/private/{target_user_id}/messages 接口），自动将当前会话中所有未读的系统消息标记为已读
    - 实现方式：更新 message_read_status 表的 last_read_time，系统消息的时间戳早于 last_read_time 即为已读
    - 前端无需额外请求，已读状态随聊天记录拉取一同更新
    - 不显示单独的已读/未读状态图标（系统消息本身不参与未读计数）

### 5.6 消息搜索模块

#### 5.6.1 搜索聊天室消息
- URL: GET /api/rooms/{room_id}/messages/search?q={keyword}&page={page}&size={size}
- 请求头: Authorization: Bearer {token}
- 响应: { total, page, size, results: [{ message_id, sender_id, sender_name, content, timestamp }] }
- 说明: 支持按关键词搜索聊天室历史消息，分页返回

#### 5.6.2 搜索私聊消息
- URL: GET /api/private/{target_user_id}/messages/search?q={keyword}&page={page}&size={size}
- 请求头: Authorization: Bearer {token}
- 响应: { total, page, size, results: [{ message_id, sender_id, sender_name, content, timestamp }] }
- 说明: 支持按关键词搜索与指定用户的私聊历史消息

#### 5.6.3 全局搜索（用户自己的所有消息）
- URL: GET /api/messages/search?q={keyword}&scope={scope}&page={page}&size={size}
- 请求头: Authorization: Bearer {token}
- 响应: { total, page, size, results: [{ message_id, room_id?, target_user_id?, sender_id, content, timestamp, source_type }] }
- 请求参数:
  - scope: "all"（全部）| "room"（仅聊天室）| "private"（仅私聊）
  - source_type: 返回结果中标识该消息来自聊天室还是私聊
- 说明: 在当前用户参与的所有聊天室和私聊中搜索匹配的消息

#### 5.6.4 搜索建议（自动补全）
- URL: GET /api/messages/search/suggest?q={prefix}
- 请求头: Authorization: Bearer {token}
- 响应: { suggestions: [{ text, count }] }
- 说明: 根据输入前缀返回热门搜索建议，帮助用户快速补全搜索词

## 6. 错误码设计

### 6.1 HTTP状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 201 | 创建成功 |
| 400 | 请求参数错误 |
| 401 | 未认证 |
| 403 | 无权限 |
| 404 | 资源不存在 |
| 422 | 数据验证失败 |
| 500 | 服务器内部错误 |

### 6.2 业务错误码

| 错误码 | 说明 |
|--------|------|
| 1001 | 邮箱格式错误 |
| 1002 | 邮箱已注册 |
| 1003 | 邮箱未注册 |
| 1004 | 邮箱或密码错误 |
| 1005 | 验证码错误或已过期 |
| 1006 | 验证码已使用 |
| 1007 | Token已过期 |
| 1008 | 无效的Token |
| 1009 | 非企业邮箱 |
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
| 2008 | 聊天室名称已存在（创建重名） |
| 2009 | 聊天室申请已被处理（重复审批） |
| 3002 | 私聊目标用户不存在 |
| 5001 | 消息发送失败（文件I/O错误） |
| 3003 | 消息发送失败（已被对方拉黑） |

---

## 7. 安全设计

### 7.1 认证与授权
- 密码使用bcrypt加密存储
- JWT Token认证，采用 Access Token + Refresh Token 双Token机制
  - Access Token：有效期2小时，用于API请求认证
  - Refresh Token：有效期7天，用于获取新的 Access Token
- 无感刷新流程：
  1. 客户端在检测到 Access Token 即将过期（剩余5分钟）时，自动调用 POST /api/auth/refresh 获取新 Token
  2. 后端验证 Refresh Token 有效性后，返回新的 Access Token
  3. 若 Refresh Token 过期（7天未活跃），用户需重新登录
- WebSocket连接验证Token

### 7.2 输入校验
- 邮箱：必须以 @chinaunicom.cn 结尾
- 密码：6-20字符
- 用户名：可选，1-50字符
- 聊天室名称：1-50字符
- 消息内容：最大5000字符

### 7.3 文件安全
- 文件类型白名单校验
- 文件大小限制50MB
- 文件名UUID化防路径遍历
- 上传目录与聊天记录目录隔离
- 聊天文件目录与上传目录隔离

### 7.4 终端识别
- 通过 User-Agent 识别终端类型（web/android/ios）
- 存入登录会话表用于审计

---

## 8. 聊天交互过程

### 8.1 聊天室消息流程

`
用户A                                    聊天室成员
  |                                           |
  |-------- 发送消息 ----------------------->|
  |     (验证成员资格)                         |
  |     (写入 room_{room_id}.json)            |
  |<------ 消息发送成功 --------------------|
  |         (WebSocket广播)                  |
  |<------ 收到新消息通知 -------------------|
`

### 8.2 私聊消息流程

`
用户A                                      用户B
  |                                           |
  |-------- 发送私聊消息 -------------------->|
  |     (写入 {min}_{max}.json)               |
  |<------ 消息发送成功 --------------------|
  |         (WebSocket推送)                  |
  |<------ 收到新消息通知 -------------------|
`

### 8.3 查看历史消息

`
用户打开聊天室/私聊
        │
        ▼
定位对应的聊天文件
        │
        ▼
从文件尾部倒序读取（优先读取最新消息）
        │
        ▼
按时间过滤（默认最近2天），满足后停止读取
        │
        ▼
返回消息列表给客户端
`

#### 性能说明

> 文件采用追加写入设计，**最新消息始终位于文件尾部**。读取时从文件末尾向前逐行解析，
> 按 msg_id 中的时间戳过滤出最近2天的消息即停止，不需要扫描整个文件。
> 对于内网低并发场景，此方案可在不引入额外索引结构的前提下，
> 将每次查询的读取量控制在"最近2天产生的消息行数"级别，性能可接受。
> 
> 若未来单聊天室消息量极大（如超10万行/日），可考虑按月分文件存储以进一步提升效率。

### 8.4 导出聊天记录

#### 8.4.1 导出格式定义
导出的 .txt 文件采用以下格式：
- 每条消息占一行
- 格式：[时间] 发送者: 消息内容
- 文件消息显示为：[时间] 发送者: [文件] 文件名 (大小)
- 时间格式：YYYY-MM-DD HH:MM:SS
- 编码：UTF-8
- 换行符：CRLF

导出文件头部声明：
[code]
此文件由用户于YYYY-MM-DD HH:MM:SS导出，服务器不保留历史记录
[/code]

导出示例：
[code]
[2026-11-10 14:30:00] 张三: 大家好！
[2026-11-10 14:31:20] 李四: 你好！
[2026-11-10 14:32:15] 张三: [文件] 报告.pdf (204800 bytes)
[/code]

#### 8.4.2 导出流程

`
用户点击\导出聊天记录\
        │
        ▼
读取对应的聊天文件（全部内容）
        │
        ▼
在导出的 .txt 文件首行写入声明："此文件由用户于{导出时间}导出，服务器不保留历史记录"
生成 .txt 文件下载
        │
        ▼
客户端保存到本地
`

---

## 9. 定期清理机制

### 9.1 清理策略（可配置）

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| auto_cleanup_enabled | true | 是否启用自动清理 |
| cleanup_cron | "0 3 * * *" | 定时清理（默认凌晨3点） |
| retention_days | 2 | 保留天数（超过此天数的新消息会被清理） |
| warn_before_expire_minutes | 60 | 过期前多久发送到期提醒（分钟） |
| archive_before_delete | false | 删除前是否先归档（设为false直接删除，不留任何历史） |

### 9.2 到期提醒流程

> 目的是在聊天记录被清理前，主动通知用户，让用户自行决定是否导出。

`
服务端定时任务（每小时）
        │
        ▼
扫描所有聊天文件中最新消息的时间戳
        │
        ▼
计算每条消息距离过期的剩余时间
        │
        ▼
剩余时间 <= 60分钟 && 用户未收到过提醒？
        │
        ▼
是 ──────────────► 向该会话的参与方推送系统消息
        │                    type: system_notice
        │                    sub_type: retention_warning
        │                    内容："当前聊天记录将在X分钟后过期，
        │                          请及时导出需要保存的内容 > 导出聊天记录"
        │
        ▼
标记该会话已发送提醒（避免重复推送）
`

#### 关键实现说明
- **何时推送**：当某条聊天消息距过期不足 60 分钟时，推送到期提醒
- **推送给谁**：私聊推送给双方，聊天室推送给所有活跃成员（最近2天内有消息的成员）
- **推送频率**：每个会话每个提醒周期（2天）只推送一次，避免骚扰
- **提醒内容**：包含 `导出聊天记录` 的链接/按钮，点击后直接触发导出
- **用户交互方式**：无需手动确认（不设确认/关闭按钮），用户看完后自动标记为已读即可
- **已读标记同步说明**：
  - 与 5.4.8 节"已读标记机制（方案A）"一致
  - 用户打开聊天窗口时，服务端自动将该会话的到期提醒系统消息标记为已读
  - 不要求用户点击任何按钮或执行任何操作
  - 已读标记不影响提醒功能本身：用户关闭聊天窗口后再次打开同一会话，不会重复推送已标记已读的提醒消息
- **导出门槛**：用户在导出时读取当前聊天文件的全部内容；如果超过2天，清理任务可能已经删除了文件，此时导出提示"该聊天记录已过期，无法导出"

### 9.3 清理流程

`
定时任务触发（每日凌晨3点）
        │
        ▼
扫描聊天文件目录
        │
        ▼
读取每个聊天文件的最新消息时间戳
        │
        ▼
最新消息时间戳超过保留期（2天）？
        │
        ▼
是 ──────────────► 向该会话活跃成员推送清理通知
        │                    type: system_notice
        │                    sub_type: cleanup_notification
        │                    content: "当前聊天记录因已超过保留期限
        │                             （2天）已被自动清理"
        │
        ▼
直接删除聊天文件
        │
        ▼
记录清理日志
`

### 9.4 导出与清理的关系

| 场景 | 行为 | 结果 |
|------|------|------|
| 用户在2天内导出 | 读取聊天文件全部内容 → 生成TXT下载 | ✅ 正常导出 |
| 未导出且未到期 | 文件完整，可随时导出 | ✅ 无影响 |
| 到期提醒后导出 | 读取聊天文件全部内容 → 生成TXT下载 | ✅ 在过期前完成导出 |
| 超过2天未导出 | 文件被自动删除 | ❌ 消息不可恢复 |
| 导出后再清理 | 文件被删除，但用户本地已有TXT | ✅ 用户本地保留 |

> **设计原则**：服务器不做历史存档，仅保留2天。用户如需要保存记录，需自行在本机导出。
> 这是隐私保护（不保留长时间聊天记录）和用户体验（用户可以自主保留）之间的平衡方案。

### 9.5 配置说明
- 上述配置项可在 `config.yaml` 中修改
- 若需完全关闭自动清理，设置 `auto_cleanup_enabled: false`
- 若需调整保留天数，修改 `retention_days` 即可
## 10. 性能与可靠性

### 10.1 性能优化
- WebSocket长连接复用
- 聊天文件读写缓冲

### 10.2 容错机制
- WebSocket断线自动重连
- 心跳保活检测(30秒间隔)
- **超时断开机制**：服务端连续 3 次（90秒）未收到客户端 Pong 则主动断开连接，并将该用户置为离线状态；客户端连续 3 次未收到服务端 Pong 则触发重连
- 聊天文件操作异常捕获
- 文件锁防止并发写入冲突

### 10.3 监控与日志
- 请求日志记录
- 错误日志记录
- WebSocket连接状态监控
- 登录日志记录（时间、IP、终端）
- 聊天消息发送日志

---

## 11. 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-04 | 初始版本 |
| v1.1 | 2026-11-04 | 新增数据库设计章节，更新用户模块（邮箱绑定、验证码、多点登录），更新聊天室模块（加入审批、成员时间记录） |
| v1.2 | 2026-11-04 | 新增文件存储表(room_files, files)，新增聊天交互过程章节，补充WebSocket消息格式 |
| v1.3 | 2026-11-04 | 私聊消息改为文件存储，新增私聊会话表，新增关闭时提示保存、导出聊天记录、恢复聊天内容等功能 |
| v1.4 | 2026-11-04 | 统一聊天记录存储方案：私聊按双方ID固定文件，聊天室按房间ID固定文件，默认显示2天，可导出，可定期清理 |



---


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
| 邮箱 | `input[type=email]` | 必填，`@chinaunicom.cn` 后缀 | `POST /api/auth/register` |
| 用户名 | `input[type=text]` | 必填 | `POST /api/auth/register` |
| 密码 | `input[type=password]` | 必填，6-20位 | `POST /api/auth/register` |
| 确认密码 | `input[type=password]` | 必填，与密码一致 | `POST /api/auth/register` |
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
| `POST /api/auth/logout` | 退出登录，失效会话 |

####12.4.4 依赖的数据表

- `users` — 读取用户信息
- `login_sessions` — 登出时删除/失效会话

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

- **列表标题**: "在线会话" + 当前活跃会话总数（右上角），按终端会话粒度展示
- **用户项**: 头像（首字母，颜色随机）+ 用户名 + 在线/离线状态点 + `[终端类型 IP地址]`
- **状态点**: `●` 绿色为在线，`○` 灰色为离线，右侧 `[终端类型 IP地址]` 标注终端和IP，同一用户不同IP即为不同物理设备
- **头像颜色**: 不同用户不同颜色（demo 中预设颜色序列：#409eff, #67c23a, #e6a23c, #909399）

####12.5.2 交互流程

1. 页面加载时默认显示"在线会话"标签
2. 点击在线会话中的某个终端 → 右侧切换为私聊窗口（`#private-chat-panel`），消息将投递到该用户的**所有在线会话**
3. 点击离线会话 → 可发起私聊，但对方离线时消息暂存，上线后推送

####12.5.3 依赖的 API

| API | 用途 |
|-----|------|
| `GET /api/sessions/active` | 获取所有活跃会话列表（按会话粒度返回，含终端类型和IP） |
| `GET /api/users/:id` | 获取指定用户信息 |
| `GET /api/messages/private?user_id=:id` | 获取与该用户的私聊历史 |

####12.5.4 依赖的数据表

- `users` — 用户基本信息
- `active_sessions`（实时在线会话视图）— 基于 `login_sessions` 聚合，按会话粒度展示
- `login_sessions` — 所有登录会话记录（含IP、终端类型、过期时间）
- `messages` / `message_recipients` — 私聊历史消息

---

###12.6 聊天室列表

####12.6.1 布局

```
┌──────────────────────────┐
│  聊天室              [+]  │
├──────────────────────────┤
│  💬 技术交流          5人 │
│  💬 休闲娱乐          3人 │
│  💬 项目讨论          8人 │
└──────────────────────────┘
```

- **列表标题**: "聊天室" + 创建按钮（`+`）
- **聊天室项**: 图标（💬）+ 聊天室名 + 成员数
- **激活态**: 当前选中的聊天室有高亮背景

####12.6.2 交互流程

1. 点击「聊天室」标签，切换到聊天室列表
2. 点击聊天室 → 右侧切换为聊天室窗口（`#room-chat-panel`）
3. 点击 `+` 按钮 → 弹出"创建聊天室"弹窗

####12.6.3 依赖的 API

| API | 用途 |
|-----|------|
| `GET /api/rooms` | 获取用户可用的聊天室列表 |
| `GET /api/rooms/:id/members` | 获取聊天室成员列表 |
| `POST /api/rooms` | 创建聊天室 |
| `POST /api/rooms/:id/join` | 申请加入聊天室 |
| `GET /api/rooms/:id/messages` | 获取聊天室历史消息 |

####12.6.4 依赖的数据表

- `chat_rooms` — 聊天室基本信息
- `chat_room_members` — 聊天室成员关联
- `chat_room_applications` — 加入申请记录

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
| `GET /api/messages/private?user_id=:id` | 获取私聊历史消息 |
| `POST /api/messages/private/export` | 导出私聊记录 |
| WebSocket `private_message` | 实时发送/接收私聊消息 |
| WebSocket `private_message_recall` | 撤回私聊消息 |
| WebSocket `private_message_delete` | 删除私聊消息（单侧） |

####12.7.6 依赖的数据表

- `messages` — 消息内容
- `message_recipients` — 消息接收者映射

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
| `POST /api/rooms/:id/export` | 导出聊天室聊天记录 |
| WebSocket `room_message` | 实时发送/接收聊天室消息 |
| WebSocket `room_message_recall` | 撤回聊天室消息 |
| WebSocket `room_message_delete` | 删除聊天室消息（管理员） |

####12.8.6 依赖的数据表

- `chat_rooms` — 聊天室信息
- `chat_room_members` — 成员关联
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
├──────────────────────────┤
│  [取消]          [创建]  │
└──────────────────────────┘
```

####12.9.2 交互流程

1. 点击侧边栏「聊天室」标签页中的 `+` 按钮 → 弹出模态弹窗
2. 输入聊天室名称（1-50字）
3. 点击「创建」→ 调用 API 创建聊天室
4. 创建成功后，弹窗关闭，聊天室列表刷新，自动选中新聊天室
5. 点击「取消」或 `✕` → 关闭弹窗

####12.9.3 依赖的 API

| API | 用途 |
|-----|------|
| `POST /api/rooms` | 创建聊天室 |

####12.9.4 依赖的数据表

- `chat_rooms` — 新增聊天室记录
- `chat_room_members` — 创建者自动成为成员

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
| 注册表单提交 | 注册 | `POST /api/auth/register` | `users` |
| 退出按钮点击 | 登出 | `POST /api/auth/logout` | `login_sessions` |
| 在线会话列表加载 | 展示活跃会话（按终端粒度） | `GET /api/sessions/active` | `users`, `active_sessions`, `login_sessions` |
| 点击用户项 | 打开私聊 | `GET /api/messages/private?user_id=:id` | `messages`, `message_recipients` |
| 聊天室列表加载 | 展示聊天室 | `GET /api/rooms` | `chat_rooms`, `chat_room_members` |
| 点击聊天室项 | 打开聊天室 | `GET /api/rooms/:id/messages` | `messages`, `chat_rooms` |
| 创建聊天室提交 | 创建聊天室 | `POST /api/rooms` | `chat_rooms`, `chat_room_members` |
| 点击 👥 成员按钮 | 查看成员 | `GET /api/rooms/:id/members` | `chat_room_members`, `users` |
| 发送消息（私聊） | 发送私聊 | WebSocket `private_message` | `messages`, `message_recipients` |
| 发送消息（聊天室） | 发送群消息 | WebSocket `room_message` | `messages` |
| 撤回消息 | 撤回 | WebSocket `*_recall` | `messages` |
| 删除消息 | 删除 | WebSocket `*_delete` | `messages` |
| 上传文件 | 发送文件 | `POST /api/files/upload` | 文件系统 |
| 导出聊天记录 | 下载记录 | `POST /api/*/export` | — |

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
  - 成员用户名
  - 成员角色标识（创始人/管理员/成员）
  - 加入时间
- 分页或滚动加载（成员数量较多时）
- 关闭按钮 + 点击弹窗外部关闭

#### 13.1.4 API调用
- 调用 GET /api/rooms/{room_id}/members 获取成员列表
- 需要携带有效的 JWT Token

#### 13.1.5 数据展示示例
`
👤 张三 (创始人) - 加入于 2026-11-01
👤 李四 (管理员) - 加入于 2026-11-02
👤 王五 (成员) - 加入于 2026-11-03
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
- 注册页：邮箱 + 用户名 + 密码 + 确认密码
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
| /api/auth/logout                                   | POST | 退出登录           |
| /api/auth/send_code                                | POST | 发送邮箱验证码       |
| /api/auth/login_code                               | POST | 验证码登录          |
| /api/auth/refresh                                  | POST | 刷新Token        |
| /api/users/online                                     | GET  | 在线用户列表        |
| /api/rooms                                     | GET  | 聊天室列表          |
| /api/rooms                                   | POST | 创建聊天室          |
| /api/rooms/{room_id}/apply                                 | POST | 加入聊天室          |
| /api/rooms/{room_id}/members                          | GET  | 获取聊天室成员        |
| /api/rooms/{room_id}/messages                         | GET  | 获取聊天室历史消息      |
| /api/rooms/{room_id}/applications                    | GET  | 获取聊天室入群申请列表   |
| /api/rooms/{room_id}/apply                            | POST | 申请加入聊天室       |
| /api/rooms/{room_id}/applications/{application_id}     | POST | 处理入群申请         |
| /api/rooms/{room_id}/export                           | GET  | 导出聊天室聊天记录     |
| /api/rooms/{room_id}/leave                         | POST | 用户主动退群         |
| /api/private/{user_id}                               | GET  | 获取私聊会话信息       |
| /api/private/{user_id}/messages                      | GET  | 获取私聊历史消息       |
| /api/messages/room/{room_id}/index                    | GET  | 获取群聊消息索引列表    |
| /api/messages/private/{user_id}/index                 | GET  | 获取私聊消息索引列表    |
| /api/messages/room/{room_id}/read                     | POST | 已读群聊消息         |
| /api/messages/private/{user_id}/read                  | POST | 已读私聊消息         |
| /api/rooms/{room_id}/files                                  | POST | 上传文件           |
| /api/files/{file_id}                                 | GET  | 下载文件            |
| /api/private/{user_id}                        | DELETE | 删除私聊会话        |

#### 15.5.3 WebSocket 消息

| 事件                  | 方向 | 说明             |
| ------------------- | -- | -------------- |
| connect             | →  | 建立连接           |
| auth                | →  | 认证 token        |
| online_users        | ←  | 在线用户列表更新      |
| private_message     | ↔  | 私聊消息           |
| room_message        | ↔  | 群聊消息           |
| room_application    | ←  | 入群申请通知        |
| application_result  | ←  | 入群申请审批结果      |
| user_join_room      | ←  | 用户加入聊天室       |
| user_leave_room     | ←  | 用户离开聊天室       |
| message_read        | ←  | 消息已读通知        |
| disconnect          | ←  | 断开连接           |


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

> 本章节为项目测试用例的目录索引，详细测试用例内容见 测试相关/测试用例.md。

测试用例按模块分为以下章节：

| 章节 | 模块名称 | 用例前缀 | 覆盖范围 |
|------|----------|----------|----------|
| 1 | 用户模块测试用例 | UT | 注册、登录、邮箱验证码、Token刷新、用户登出 |
| 2 | 聊天室模块测试用例 | RT | 创建/解散聊天室、申请/审批加入、成员管理、消息发送 |
| 3 | 私聊模块测试用例 | PT | 发起私聊、私聊消息、私聊历史 |
| 4 | 文件模块测试用例 | FT | 文件上传、文件下载、文件安全、文件锁与并发 |
| 5 | WebSocket测试用例 | WT | 连接管理、聊天室/私聊消息、断线重连、消息管理 |
| 6 | 安全测试用例 | ST | 认证授权、输入校验、密码安全 |
| 7 | 移动端测试用例 | MT | 登录注册、消息列表、聊天窗口、通讯录、个人中心、WebSocket重连、兼容性测试、离线消息同步 |
| 8 | 性能测试用例 | CT | 响应时间、并发测试、压力测试 |
| 9 | 错误码验证用例 | EC | 各场景错误码验证 |
| 10 | 搜索测试用例 | SRT | 搜索聊天室/私聊消息、全局搜索、搜索建议 |
| 11 | 清理测试用例 | CT | 清理策略基础功能、到期提醒、清理执行、导出与清理的关系、配置变更 |

### 用户模块（UT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 用户注册 | UT-001 ~ UT-009 | 正常注册、重复注册、格式校验、必填字段 |
| 用户登录 | UT-010 ~ UT-019 | 正常登录、错误密码、未注册、多点登录、终端识别 |
| 邮箱验证码 | UT-020 ~ UT-028 | 发送验证码、验证、过期、频率限制 |
| Token刷新 | UT-029 ~ UT-034 | 正常刷新、过期Token刷新、无效Token |
| 用户登出 | UT-035 ~ UT-046 | 正常登出、未登录登出、Token失效、WebSocket断开、重复登出、Token刷新后旧Token失效、登出再登录 |

### 聊天室模块（RT）

| 测试点 | 用例ID范围 | 主要场景 |
|--------|-----------|---------|
| 创建聊天室 | RT-001 ~ RT-007 | 正常创建、重名、名称校验 |
| 解散聊天室 | RT-008 ~ RT-013 | 正常解散、非创建人解散、解散后操作 |
| 申请加入 | RT-014 ~ RT-020 | 正常申请、重复申请、拒绝后重申请 |
| 审批加入 | RT-021 ~ RT-026 | 审批通过/拒绝、非管理员审批 |
| 成员管理 | RT-027 ~ RT-033 | 移除成员、退出聊天室、转让创建人 |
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
| 消息管理 | WT-025 ~ WT-030 | 消息已读、未读计数 |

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

## 17. 当前实现架构分析

> 以下基于 2026-11-16 实际运行的代码仓库 `D:\chat_room\backend` 分析，反映当前已实现的后端架构与设计文档的对比。

### 17.1 后端项目总览

| 项目 | 内容 |
|------|------|
| **技术栈** | **FastAPI + SQLAlchemy + SQLite + WebSocket** |
| **启动入口** | `run.py` -> `app/__init__.py::create_app()` |
| **数据库** | SQLite (`./data/chat.db`)，使用 SQLAlchemy ORM |
| **认证方式** | JWT (HS256, 30 分钟过期) + bcrypt 密码哈希 |
| **运行端口** | 8000 |

### 17.2 实际目录结构 vs 设计文档

| 设计文档预期的路径/模块 | 实际实现的路径/模块 | 差异说明 |
|------------------------|--------------------|---------|
| `app/main.py` | -- | 实际使用 `run.py` 作为入口，`app/__init__.py` 包含 `create_app()` |
| `app/models/chat_room.py` | `app/models/room.py` | 文件名简化 |
| `app/models/application.py` | -- | 未实现入群申请模型 |
| `app/models/message.py` (含消息索引) | `app/models/message.py` (仅为 Message 模型 + MessageStatus 枚举) | 实际未实现消息索引表，消息直接存库 |
| `app/websocket/` 目录 (独立模块) | `app/websocket/manager.py` + `handlers.py` + `heartbeat.py` + `app/api/ws.py`(薄层) + `app/core/websocket_manager.py` (兼容转发) | ✅ 已重构为独立目录 |
| `app/services/` (含多个服务) | `app/services/auth_service.py`, `room_service.py`, `message_service.py`, `file_service.py`, `admin_service.py` | 5 个服务文件（+ `__init__.py`），缺少 `search_service`, `cleanup_service` |
| `app/utils/` 目录 | -- | 未实现独立的 utils 目录，工具函数分散在各模块中 |
| `data/messages/` 消息文件存储 | -- | 实际消息存储在数据库而非文件系统 |
| `tests/` 目录 | 仅有 `test_api_final.py` | 无独立 tests 目录 |
| `frontend/` + `mobile/` | -- | 未实现 |

### 17.3 已实现的路由与接口

| 路由前缀 | 文件 | 接口列表 |
|---------|------|---------|
| **auth** | `app/api/auth.py` | POST `/register`, POST `/login`, GET `/me`, PUT `/me` |
| **room** | `app/api/room.py` | CRUD + POST `/join`, POST `/leave` |
| **message** | `app/api/message.py` | POST `/rooms/{room_id}/messages`, GET 列表, DELETE `/messages/{id}` |
| **private** | `app/api/private.py` | GET `/private/{target_user_id}`, GET `/private/{target_user_id}/messages`, GET `/private/{target_user_id}/export` |
| **file** | `app/api/file.py` | POST `/upload`, GET `/files/{file_id}` |
| **search** | `app/api/search.py` | GET `/search/messages`, GET `/search/rooms`, GET `/search/users` |
| **cleanup** | `app/api/cleanup.py` | POST `/cleanup/rooms`, POST `/cleanup/private`, GET `/cleanup/status` |
| **admin** | `app/api/admin.py` | GET 用户列表, PUT 管理用户, DELETE 聊天室, GET 统计 |
| **WebSocket** | `app/api/ws.py` → `app/websocket/handlers.py` | WS `/ws?token={token}` (统一入口, 认证后按消息类型分发) |
| **health** | `app/__init__.py` | GET `/api/health` |

### 17.4 核心模块分析

| 模块 | 文件 | 功能 |
|------|------|------|
| **数据库** | `app/database.py` | SQLAlchemy 引擎、SessionLocal、Base、get_db 依赖注入 |
| **配置** | `app/core/config.py` | Pydantic Settings，从 `.env` 读取 |
| **安全** | `app/core/security.py` | 密码哈希 (bcrypt)、JWT 发放/验证、get_current_user / get_current_admin 依赖注入 |
| **文件存储** | `app/core/file_storage.py` | 本地文件上传、获取 URL、删除、UUID 化文件名 |
| **WebSocket 管理器** | `app/core/websocket_manager.py` | ConnectionManager：连接管理、房间广播、私信、在线人数 |
| **CRUD 层** | `app/crud/user.py`, `room.py`, `message.py` | 数据库 CRUD 操作 |
| **Schemas** | `app/schemas/user.py`, `room.py`, `message.py`, `common.py` | Pydantic 请求/响应模型 |

### 17.5 主要设计差异

| 设计文档 | 实际实现 | 影响 |
|---------|---------|------|
| **消息文件化存储**（JSONL 文件） | **消息存 SQLite 数据库**（Message 表） | 重大差异。实际实现用数据库代替了文件存储，简化了并发控制但可能影响大规模消息的性能 |
| **消息 ID 格式** `{sender_id}_{timestamp_ms}` | 自增整数 ID | 实际使用数据库自增 ID |
| **双 Token 机制**（Access 2h + Refresh 7d） | **单 JWT Token**（30 分钟过期） | 过期时间更短，无刷新机制，安全性高但用户体验可能受影响 |
| **文件锁实现**（portalocker/fcntl） | 无文件锁（因消息存库） | 无需实现，由数据库事务保证 |
| **WS /ws?token={token}** 统一连接 | **WS /ws/{room_id}** 带 token query | 路由设计不同，实际为按房间分路径 |
| **在线用户列表 API** | 通过 WebSocket `/ws/online/{room_id}` 实现 | 非 REST API，走 WebSocket |
| **邮箱验证码登录** | 未实现 | 设计有但未实现 |
| **入群申请/审批** | 已实现 | models/application.py + crud/application.py + services/application_service.py + api/application.py |
| **清理机制**（APScheduler） | 未实现 | 设计有但未实现 |
| **消息搜索** | 未实现 | 设计有但未实现 |
| **消息撤回/删除** | 仅 DELETE 消息 | 缺少撤回功能 |
| **私聊模块** | 未独立实现 | 设计有但未实现 |

### 17.6 数据库模型实现对照

| 设计文档模型 | 实际模型 | 状态 |
|-------------|---------|------|
| users | ✅ User (id, username, email, password_hash, avatar_color, role, is_muted, is_banned, created_at, updated_at) | 已实现，字段比设计更丰富 |
| login_sessions | — | 未实现 |
| chat_rooms | ✅ Room (id, name, creator_id, created_at, updated_at) | 已实现 |
| chat_room_members | ✅ room_members (关联表, user_id, room_id) | 已实现（简化版，无 role 字段） |
| room_message_index | — | 未实现（消息直接存 Message 表） |
| private_message_index | — | 未实现 |
| message_read_status | — | 未实现 |
| room_applications | — | 未实现 |
| email_codes | — | 未实现 |
| user_blocks | — | 未实现 |
| — | ✅ Attachment (id, message_id, filename, original_filename, file_size, file_type, file_url, created_at) | 文档未定义，实际有 |
| — | ✅ PrivateChat (id, user1_id, user2_id, created_at, updated_at) | 新增私聊会话模型 |
| — | ✅ MessageStatus 枚举 (active, recalled, deleted) | 文档未定义 |
| — | ✅ User 模型含 role (user/admin), is_muted, is_banned | 管理员体系 |

### 17.7 当前待完成事项

| 任务 | 状态 | 说明 |
|------|------|------|
| ~~私聊模块~~ | ✅ **已完成** | 含 `api/private.py`(3路由) + `crud/private_chat.py`(6函数) + `schemas/private_chat.py`(3 schema) |
| ~~WebSocket 独立模块~~ | ✅ **已完成** | `app/websocket/` 目录 (manager/handlers/heartbeat)，api/ws.py 精简为认证薄层 |
| ~~Service 层补齐~~ | ✅ **已完成** | 5 个 service 文件 + admin_service.py + __init__.py |
| ~~消息搜索~~ | ✅ **已完成** | `app/api/search.py` 实现 |
| ~~消息清理~~ | ✅ **已完成** | `app/api/cleanup.py` 实现 |
| Register 500 错误 | 🔴 待修复 | `create_user()` 缺少 `email` 参数传递，或数据库 Schema 未重建 |
| Login 支持邮箱 | 🔴 待实现 | `authenticate_user()` 仍只按 username 查 |
| 邮箱验证码登录 | 🔴 未实现 | 设计文档有但代码未实现 |
| ~~入群申请/审批~~ | ✅ **已完成** | models/application.py + crud/application.py + services/application_service.py + api/application.py，含 WebSocket 实时通知 |
| 消息撤回功能 | 🔴 未实现 | 仅有删除，无撤回 |
| ~~后端 utils/ 目录~~ | ✅ **已补全** | 4 个文件全部实现（file_lock.py, file_utils.py, response.py, validators.py） |
| 测试用例补充 | ⚠️ 待补充 | 邮箱登录测试、WebSocket 测试等 |
| Web 前端 | 🔴 未开始 | 所有 Vue 组件、页面 |
| 手机端 | 🔴 未开始 | 所有 uni-app 页面 |

### 17.8 WebSocket 实时通信（当前架构）

- **统一入口**：WS `/ws?token={token}`（`app/api/ws.py`）
- **认证层**：API 层校验 JWT Token，通过后注入用户身份
- **消息分发**：`app/websocket/handlers.py` 根据 `type` 字段分发：
  - `room_message` → 房间消息（存库 + 广播）
  - `private_message` → 私聊消息（存库 + 推送给对方）
  - `ping` → 心跳回复 `pong`
- **心跳管理**：`app/websocket/heartbeat.py` HeartbeatMonitor 自动追踪最后活跃时间，超时清理
- **ConnectionManager**：保留在 `core/websocket_manager.py`，通过 `app/websocket/manager.py` 兼容导出

#### 数据流

```
客户端 -> WS /ws?token=xxx -> api/ws.py（验证JWT）
  -> handle_message(ws, data, user_id, db)
    -> type == 'room_message'     -> 存 Message 表 + 广播到房间
    -> type == 'private_message'  -> 存 Message 表 + 推送给对方
    -> type == 'ping'             -> 回复 pong
```

### 17.9 项目亮点

| 方面 | 说明 |
|------|------|
| **分层清晰** | API -> Services -> CRUD -> Models，职责分离 |
| **类型安全** | SQLAlchemy ORM + Pydantic schemas + 类型注解 |
| **实时通信** | WebSocket 双通道（消息 + 在线计数） |
| **文件上传** | 本地存储 + 静态文件挂载 |
| **管理员体系** | 角色分离 (user/admin)，独立 admin 路由 |
| **安全性** | bcrypt 密码哈希、JWT 令牌、依赖注入守卫 |
