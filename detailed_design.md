# 内网聊天室系统详细设计说明书

## 文档信息
- 版本：v1.3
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
         |  | (数据)    |   │ (聊天记录) |     |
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
- 发送消息（消息存数据库）

### 2.3 私聊模块
- 发起私聊（基于文本文件存储）
- 接收私聊消息
- 关闭时提示保存
- 导出聊天记录
- 恢复聊天内容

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
| room_messages | 聊天室消息表（存数据库） |
| private_sessions | 私聊会话表（记录谁在和谁聊） |

> **说明**：聊天室消息存数据库（适合多人共享查看），私聊消息存文本文件（轻量级，本地化管理）。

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

#### 3.2.6 room_messages - 聊天室消息表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 消息ID |
| room_id | INTEGER | NOT NULL, FK | 聊天室ID |
| sender_id | INTEGER | NOT NULL, FK | 发送者ID |
| content | TEXT | NOT NULL | 消息内容 |
| message_type | TEXT | NOT NULL | 消息类型(text/file) |
| file_id | INTEGER | FK | 文件ID(可选) |
| created_at | DATETIME | NOT NULL | 发送时间 |

#### 3.2.7 private_sessions - 私聊会话表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 会话ID |
| user_a_id | INTEGER | NOT NULL, FK | 用户A ID |
| user_b_id | INTEGER | NOT NULL, FK | 用户B ID |
| chat_file_path | TEXT | NOT NULL | 聊天记录文件路径 |
| user_a_online | INTEGER | NOT NULL | 用户A是否在线(0/1) |
| user_b_online | INTEGER | NOT NULL | 用户B是否在线(0/1) |
| created_at | DATETIME | NOT NULL | 会话创建时间 |
| updated_at | DATETIME | NOT NULL | 更新时间 |

---

## 4. 私聊聊天文件存储规则

### 4.1 文件命名规则
`
/data/private_chats/{user_a_id}_{user_b_id}_{session_id}.txt
`
例如：/data/private_chats/1_2_abc123.txt

### 4.2 文件格式
`
[2026-11-04 10:00:00] 用户A: 你好
[2026-11-04 10:00:05] 用户B: 在的，有什么事？
[2026-11-04 10:01:00] 用户A: 看看这个文件
[2026-11-04 10:01:10] 用户B: 好的，我下载看看
`

### 4.3 会话状态管理
- 当任一方发起私聊时，创建会话记录（private_sessions表）
- 双方都在线时，聊天内容实时写入文件
- 一方关闭聊天窗口时，标记为离线（user_a_online=0 或 user_b_online=0）
- 另一方未关闭，重新打开时从文件恢复聊天内容
- 双方都离线时，提示保存或自动删除

---

## 5. API接口设计

### 5.1 用户模块

#### 5.1.1 注册
- URL: POST /api/auth/register
- 请求体: { email, password, username? }
- 响应: { user_id, email }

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

### 5.3 私聊模块

#### 5.3.1 发起私聊
- URL: POST /api/private/start
- 请求头: Authorization: Bearer {token}
- 请求体: { target_user_id }
- 响应: { session_id, chat_file_path, existing_messages? }

#### 5.3.2 关闭私聊
- URL: POST /api/private/{session_id}/close
- 请求头: Authorization: Bearer {token}
- 请求体: { save? } (是否保存聊天记录)
- 响应: { message }

#### 5.3.3 导出聊天记录
- URL: GET /api/private/{session_id}/export
- 请求头: Authorization: Bearer {token}
- 响应: 文件下载（.txt格式）

#### 5.3.4 获取历史消息
- URL: GET /api/private/{session_id}/messages
- 请求头: Authorization: Bearer {token}
- 响应: { messages: [...] }

### 5.4 消息模块

#### 5.4.1 发送聊天室消息
- URL: POST /api/rooms/{room_id}/messages
- 请求头: Authorization: Bearer {token}
- 请求体: { content, message_type?, file_id? }
- 响应: { message_id, created_at }

#### 5.4.2 发送私聊消息（WebSocket）
- URL: WS /ws
- 参数: token
- 请求: { type: \ private_message\, session_id, content }
- 响应: { type: \message_sent\, message_id }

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

### 5.6 WebSocket

#### 5.6.1 WebSocket连接
- URL: WS /ws
- 参数: token
- 事件: room_message, private_message, notification

---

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
| 3002 | 私聊会话不存在 |
| 3003 | 非私聊参与者 |
| 4001 | 文件类型不支持 |
| 4002 | 文件大小超过限制 |

---

## 7. 安全设计

### 7.1 认证与授权
- 密码使用bcrypt加密存储
- JWT Token认证，有效期24小时
- Token刷新机制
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
- 上传目录与应用目录隔离
- 私聊聊天文件目录与上传目录隔离

### 7.4 终端识别
- 通过 User-Agent 识别终端类型（web/android/ios）
- 存入登录会话表用于审计

---

## 8. 聊天交互过程

### 8.1 聊天室消息流程（数据库存储）

`
1. 用户在聊天室输入消息，点击发送
2. 客户端通过WebSocket发送消息
3. 服务端验证Token和成员资格
4. 验证通过后：
   - 保存消息到数据库（room_messages表）
   - 通过WebSocket广播给聊天室所有成员
5. 其他成员收到WebSocket消息通知
`

### 8.2 私聊消息流程（文件存储）

`
用户A                                      用户B
  |                                           |
  |-------- 发起私聊 ----------------------->|
  |     (创建private_sessions记录)            |
  |<------ 会话创建成功 ---------------------|
  |     (返回session_id, chat_file_path)     |
  |                                           |
  |-------- WebSocket消息 ----------------->|
  |     (实时写入聊天文件)                    |
  |<------ 消息发送成功 --------------------|
  |                                           |
  |  (用户A关闭聊天窗口)                       |
  |-------- 关闭私聊 ----------------------->|
  |     (标记user_a_online=0)                |
  |                                           |
  |            (用户B仍在聊天)                |
  |                                           |
  |-------- 重新打开/恢复 ------------------>|
  |     (从聊天文件读取历史消息)              |
  |<------ 历史消息恢复 --------------------|
  |                                           |
  |            (用户B也关闭聊天窗口)           |
  |     (双方都离线，提示保存/删除)           |
`

### 8.3 私聊文件生命周期

`
┌─────────────────────────────────────────────────────────────┐
│  发起私聊                                                        │
  └─────────────────┬─────────────────────────────────────────┘
                    ▼
         ┌─────────────────────┐
         │  创建会话记录        │
         │  (private_sessions) │
         └─────────┬───────────┘
                   ▼
    ┌────────────────────────────────┐
    │  双方在线                       │
    │  消息实时写入聊天文件            │
    └──────────────┬─────────────────┘
                   ▼
    ┌────────────────────────────────┐
    │  一方关闭聊天窗口               │
    │  标记该用户离线                 │
    │  另一方打开可恢复聊天记录       │
    └──────────────┬─────────────────┘
                   ▼
    ┌────────────────────────────────┐
    │  双方都关闭聊天窗口             │
    │  提示用户选择：                 │
    │  - 保存并导出聊天记录           │
    │  - 直接删除聊天文件             │
    └────────────────────────────────┘
`

### 8.4 WebSocket私聊消息格式
`json
{
  type: private_message,
  data: {
    session_id: abc123,
    sender_id: 10,
    sender_username: 张三,
    content: 你好,
    timestamp: 2026-11-04T10:00:00
  }
}
`

---

## 9. 性能与可靠性

### 9.1 性能优化
- WebSocket长连接复用
- 数据库索引优化
- 聊天文件读写缓冲

### 9.2 容错机制
- WebSocket断线自动重连
- 心跳保活检测(30秒间隔)
- 数据库连接池
- 聊天文件操作异常捕获

### 9.3 监控与日志
- 请求日志记录
- 错误日志记录
- WebSocket连接状态监控
- 登录日志记录（时间、IP、终端）
- 私聊会话创建/关闭日志

---

## 10. 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-04 | 初始版本 |
| v1.1 | 2026-11-04 | 新增数据库设计章节，更新用户模块（邮箱绑定、验证码、多点登录），更新聊天室模块（加入审批、成员时间记录） |
| v1.2 | 2026-11-04 | 新增文件存储表(room_files, files)，新增聊天交互过程章节，补充WebSocket消息格式 |
| v1.3 | 2026-11-04 | 私聊消息改为文件存储（不存数据库），新增私聊会话表(private_sessions)，新增关闭时提示保存、导出聊天记录、恢复聊天内容等功能 |
