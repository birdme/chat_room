# 内网聊天室系统详细设计说明书

## 文档信息
- 版本：v1.5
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

> **说明**：所有聊天消息均使用文件存储，不存数据库。数据库仅存储用户、会话等基础数据。

### 3.2 详细表结构

#### 3.2.1 users - 用户表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 用户ID |
| email | TEXT | UNIQUE NOT NULL | 邮箱 |
| password_hash | TEXT | NOT NULL | 密码哈希 |
| username | TEXT | | 用户名 |
| created_at | DATETIME | NOT NULL | 创建时间 |
| updated_at | DATETIME | NOT NULL | 更新时间 |

#### 3.2.2 login_sessions - 登录会话表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 会话ID |
| user_id | INTEGER | NOT NULL, FK | 用户ID |
| token | TEXT | UNIQUE NOT NULL | Token |
| user_agent | TEXT | | 终端类型 |
| ip_address | TEXT | | IP地址 |
| created_at | DATETIME | NOT NULL | 创建时间 |
| expires_at | DATETIME | NOT NULL | 过期时间 |

#### 3.2.3 chat_rooms - 聊天室表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 聊天室ID |
| name | TEXT | NOT NULL | 聊天室名称 |
| creator_id | INTEGER | NOT NULL, FK | 创始人ID |
| created_at | DATETIME | NOT NULL | 创建时间 |
| updated_at | DATETIME | NOT NULL | 更新时间 |

#### 3.2.4 chat_room_members - 聊天室成员表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 成员ID |
| room_id | INTEGER | NOT NULL, FK | 聊天室ID |
| user_id | INTEGER | NOT NULL, FK | 用户ID |
| role | TEXT | NOT NULL | 角色(founder/admin/member) |
| joined_at | DATETIME | NOT NULL | 加入时间 |

#### 3.2.5 chat_room_applications - 聊天室申请表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 申请ID |
| room_id | INTEGER | NOT NULL, FK | 聊天室ID |
| user_id | INTEGER | NOT NULL, FK | 申请人ID |
| status | TEXT | NOT NULL | 状态(pending/approved/rejected) |
| created_at | DATETIME | NOT NULL | 申请时间 |
| processed_at | DATETIME | | 处理时间 |


#### 3.2.6 user_blocks - 用户黑名单表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 记录ID |
| blocker_id | INTEGER | NOT NULL, FK | 拉黑者用户ID |
| blocked_id | INTEGER | NOT NULL, FK | 被拉黑用户ID |
| created_at | DATETIME | NOT NULL | 拉黑时间 |

**说明**：
- (blocker_id, blocked_id) 联合唯一约束，防止重复拉黑
- 拉黑后，blocker 将不再收到 blocked 的任何私聊消息
- 拉黑不影响聊天室中的消息（双方仍在同一聊天室时，仍可看到对方消息）
- 取消拉黑即删除对应记录

### 3.2.10 message_read_status - 未读消息状态表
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

#### 5.2.5 获取成员列表
- URL: GET /api/rooms/{room_id}/members
- 请求头: Authorization: Bearer {token}
- 响应: { members: [...] }

#### 5.2.6 获取聊天室历史消息
- URL: GET /api/rooms/{room_id}/messages
- 请求头: Authorization: Bearer {token}
- 参数（三选一，互斥）:
  - `days`: 按天数查询，默认2天，可传任意正整数；最大范围为 retention_days（当前2天）
  - `start_time&end_time`: 按精确时间范围查询，格式为 `YYYY-MM-DD HH:mm:ss` 或 Unix 时间戳（秒）
  - 不传：默认返回最近2天的消息
- 约束: start_time 和 end_time 必须同时传入；时间范围不得超出 retention_days 设置的保留期
- 响应: { messages: [...] }
- 说明: 前端UI默认展示2天。支持按天数或精确时间范围查询保留期内的历史记录。

#### 5.2.7 导出聊天室聊天记录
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

## 12. 前端功能增强

### 12.1 聊天室成员列表弹窗

#### 12.1.1 功能描述
在聊天室聊天窗口中，提供成员列表查看功能，方便用户了解当前聊天室有哪些成员。

#### 12.1.2 触发方式
- 点击聊天窗口右上角的"👥 成员"按钮
- 弹出成员列表模态框

#### 12.1.3 界面设计
- 模态框标题："成员列表"
- 成员展示内容：
  - 成员头像（可使用默认头像）
  - 成员用户名
  - 成员角色标识（创始人/管理员/成员）
  - 加入时间
- 分页或滚动加载（成员数量较多时）
- 关闭按钮 + 点击弹窗外部关闭

#### 12.1.4 API调用
- 调用 GET /api/rooms/{room_id}/members 获取成员列表
- 需要携带有效的 JWT Token

#### 12.1.5 数据展示示例
`
👤 张三 (创始人) - 加入于 2026-11-01
👤 李四 (管理员) - 加入于 2026-11-02
👤 王五 (成员) - 加入于 2026-11-03
`

#### 12.1.6 错误处理
- 网络错误：显示"获取成员列表失败，请重试"
- 无权限：提示"只有聊天室成员才能查看成员列表"
- 成员列表为空：显示"暂无成员"

---

## 13. 版本历史（续）

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.5 | 2026-11-05 | 新增前端成员列表弹窗功能，方便用户查看聊天室成员 |

| v1.5 | 2026-11-06 | 新增系统消息(system_notice)，清理策略改为默认保留2天并自动清理，新增到期提醒流程，导出流程增加提醒通知 |









## 14. 手机端详细设计

### 14.1 技术选型

#### 14.1.1 框架选择：uni-app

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

#### 14.1.2 服务器地址配置

- 支持用户在**设置页面**手动配置服务器地址
- 配置项包括：
  - API_BASE：HTTP 接口地址（如 http://192.168.1.100:3000）
  - WS_URL：WebSocket 地址（如 ws://192.168.1.100:3001）
- 配置信息存储在本地（uni.getStorageSync）
- 首次启动引导用户配置服务器地址

---

### 14.2 功能模块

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

### 14.3 页面流程图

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

### 14.4 页面详细设计

#### 14.4.1 登录/注册页

- 邮箱 + 密码登录（与 Web 端一致）
- 注册页：邮箱 + 用户名 + 密码 + 确认密码
- 记住密码选项
- 背景使用渐变色（同 Web 端风格：蓝色主题）

#### 14.4.2 首页（消息列表）

- 顶部标题：\"消息\"
- 列表项：头像 + 名称 + 最后一条消息 + 时间 + 未读数红点
- 右滑删除会话
- 下拉刷新
- 右上角\"+\"：发起私聊 / 创建群聊

#### 14.4.3 通讯录页

- 顶部标题：\"通讯录\"
- 分段一：\"在线用户\"（带在线状态绿点）
- 分段二：\"聊天室\"（带人数）
- 点击用户 → 进入私聊
- 点击聊天室 → 进入群聊
- 右上角\"创建群聊\"按钮

#### 14.4.4 聊天窗口

- 顶部：对方头像/名称 + 在线状态
- 中间：消息列表（气泡样式，左侧对方/右侧自己）
- 底部：输入框 + 发送按钮 + 附件按钮（图片/文件）
- 键盘弹出时界面自动上推

#### 14.4.5 我的（个人中心）

- 头像 + 用户名 + 邮箱
- 功能项：服务器地址设置、修改密码、清理缓存、关于、退出登录

---

### 14.5 与后端通信设计

#### 14.5.1 接口地址配置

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

#### 14.5.2 API 接口清单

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

#### 14.5.3 WebSocket 消息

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

#### 14.5.4 消息未读状态同步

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

### 14.6 UI 设计规范

#### 14.6.1 颜色主题（与 Web 端统一）

`css
--primary-color: #409eff;    /* 主色：蓝色 */
--success-color: #67c23a;   /* 成功：绿色 */
--warning-color: #e6a23c;   /* 警告：橙色 */
--danger-color: #f56c6c;    /* 危险：红色 */
--text-primary: #303133;    /* 主文字 */
--text-secondary: #909399;  /* 次要文字 */
--background-color: #f5f7fa; /* 背景色 */
`

#### 14.6.2 消息气泡样式

`
┌─────────────────┐
│ 对方发的消息     │  ← 灰色背景(#e9e9e9)，左侧对齐
└─────────────────┘

        ┌─────────────────┐
        │ 我发的消息       │  ← 蓝色背景(#409eff)，右侧对齐，白色文字
        └─────────────────┘
`

#### 14.6.3 布局规范

- 底部导航栏高度：50px
- 顶部导航栏高度：44px
- 列表项高度：60px
- 消息气泡最大宽度：屏幕宽度的 70%
- 消息气泡圆角：8px
- 消息气泡内边距：10px

---

### 14.7 iOS 打包部署

#### 14.7.1 打包方式

使用 uni-app 官方打包方案：
- 使用 HBuilderX 进行 iOS 打包
- 输出 .ipa 安装包

#### 14.7.2 部署方式

| 方式 | 说明 | 适用场景 |
|------|------|----------|
| 企业分发 | 使用企业证书打包 .ipa，通过内部网站或二维码分发 | 企业内部使用（推荐） |
| TestFlight | 上传至 TestFlight，邀请测试用户安装 | 正式发布前的测试 |
| Ad Hoc | 限制设备数量的测试分发 | 少量设备测试 |

#### 14.7.3 打包前检查清单

- [ ] 配置 App 图标（1024x1024）
- [ ] 配置启动页图片
- [ ] 设置 App 名称和 Bundle ID
- [ ] 配置 iOS 证书（企业证书或开发证书）
- [ ] 开启 WebSocket 域名白名单（若需要）
- [ ] 测试证书是否过期

---

### 14.8 开发计划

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

### 14.9 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-05 | 初始版本：新增手机端详细设计章节，包含 uni-app 技术选型、页面设计、API 接口、与后端通信设计、iOS 打包部署方案 |