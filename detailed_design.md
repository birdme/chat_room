# 内网聊天室系统详细设计说明书

## 文档信息
- 版本：v1.2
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
- 发送消息

### 2.3 私聊模块
- 发送私聊消息
- 接收私聊消息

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
| room_messages | 聊天室消息表 |
| private_messages | 私聊消息表 |
| room_files | 聊天室文件表 |
| files | 私聊文件表 |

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

#### 3.2.7 private_messages - 私聊消息表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 消息ID |
| sender_id | INTEGER | NOT NULL, FK | 发送者ID |
| receiver_id | INTEGER | NOT NULL, FK | 接收者ID |
| content | TEXT | NOT NULL | 消息内容 |
| message_type | TEXT | NOT NULL | 消息类型(text/file) |
| file_id | INTEGER | FK | 文件ID(可选) |
| created_at | DATETIME | NOT NULL | 发送时间 |

#### 3.2.8 room_files - 聊天室文件表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 文件ID |
| room_id | INTEGER | NOT NULL, FK | 聊天室ID |
| uploader_id | INTEGER | NOT NULL, FK | 上传者ID |
| file_name | TEXT | NOT NULL | 原始文件名 |
| file_path | TEXT | NOT NULL | 存储路径 |
| file_size | INTEGER | NOT NULL | 文件大小(字节) |
| mime_type | TEXT | NOT NULL | MIME类型 |
| created_at | DATETIME | NOT NULL | 上传时间 |

#### 3.2.9 files - 私聊文件表
| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | INTEGER | PRIMARY KEY | 文件ID |
| sender_id | INTEGER | NOT NULL, FK | 发送者ID |
| receiver_id | INTEGER | NOT NULL, FK | 接收者ID |
| file_name | TEXT | NOT NULL | 原始文件名 |
| file_path | TEXT | NOT NULL | 存储路径 |
| file_size | INTEGER | NOT NULL | 文件大小(字节) |
| mime_type | TEXT | NOT NULL | MIME类型 |
| created_at | DATETIME | NOT NULL | 上传时间 |

---

## 4. API接口设计

### 4.1 用户模块

#### 4.1.1 注册
- URL: POST /api/auth/register
- 请求体: { email, password, username? }
- 响应: { user_id, email }

#### 4.1.2 登录
- URL: POST /api/auth/login
- 请求体: { email, password }
- 响应: { token, user_id, email, username }

#### 4.1.3 发送验证码
- URL: POST /api/auth/send_code
- 请求体: { email }
- 响应: { message }

#### 4.1.4 验证码登录
- URL: POST /api/auth/login_code
- 请求体: { email, code }
- 响应: { token, user_id, email, username }

#### 4.1.5 刷新Token
- URL: POST /api/auth/refresh
- 请求头: Authorization: Bearer {token}
- 响应: { token }

#### 4.1.6 登出
- URL: POST /api/auth/logout
- 请求头: Authorization: Bearer {token}
- 响应: { message }

### 4.2 聊天室模块

#### 4.2.1 创建聊天室
- URL: POST /api/rooms
- 请求头: Authorization: Bearer {token}
- 请求体: { name }
- 响应: { room_id, name, created_at }

#### 4.2.2 解散聊天室
- URL: DELETE /api/rooms/{room_id}
- 请求头: Authorization: Bearer {token}
- 响应: { message }

#### 4.2.3 申请加入
- URL: POST /api/rooms/{room_id}/apply
- 请求头: Authorization: Bearer {token}
- 响应: { application_id, status }

#### 4.2.4 审批加入
- URL: POST /api/rooms/{room_id}/applications/{application_id}
- 请求头: Authorization: Bearer {token}
- 请求体: { action } (approve/reject)
- 响应: { message }

#### 4.2.5 获取成员列表
- URL: GET /api/rooms/{room_id}/members
- 请求头: Authorization: Bearer {token}
- 响应: { members: [...] }

### 4.3 消息模块

#### 4.3.1 发送聊天室消息
- URL: POST /api/rooms/{room_id}/messages
- 请求头: Authorization: Bearer {token}
- 请求体: { content, message_type?, file_id? }
- 响应: { message_id, created_at }

#### 4.3.2 发送私聊消息
- URL: POST /api/messages/private
- 请求头: Authorization: Bearer {token}
- 请求体: { receiver_id, content, message_type?, file_id? }
- 响应: { message_id, created_at }

### 4.4 文件模块

#### 4.4.1 上传聊天室文件
- URL: POST /api/rooms/{room_id}/files
- 请求头: Authorization: Bearer {token}
- 请求体: multipart/form-data (file)
- 响应: { file_id, file_name, file_size, mime_type }

#### 4.4.2 下载文件
- URL: GET /api/files/{file_id}
- 请求头: Authorization: Bearer {token}
- 响应: 文件二进制数据

#### 4.4.3 上传私聊文件
- URL: POST /api/files/private
- 请求头: Authorization: Bearer {token}
- 请求体: multipart/form-data (file, receiver_id)
- 响应: { file_id, file_name, file_size, mime_type }

### 4.5 WebSocket

#### 4.5.1 WebSocket连接
- URL: WS /ws
- 参数: token
- 事件: message, notification

---

## 5. 错误码设计

### 5.1 HTTP状态码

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

## 7. 聊天交互过程

### 7.1 整体流程

`
用户A                                    用户B
  |                                        |
  |-------- WebSocket 连接 -------------->|
  |<------ WebSocket 连接确认 ------------|
  |                                        |
  |-------- 登录认证 -------------------->|
  |<------ 认证成功/失败 -----------------|
  |                                        |
  |  (聊天室消息流程)                       |
  |-------- 发送消息 --------------------->|
  |     (保存到数据库)                      |
  |<------ 消息发送成功 -------------------|
  |         (WebSocket广播)               |
  |<------ 收到新消息通知 ----------------|
  |                                        |
  |  (私聊消息流程)                         |
  |-------- 发送私聊 --------------------->|
  |     (保存到数据库)                      |
  |<------ 消息发送成功 -------------------|
  |    (WebSocket推送给目标用户)           |
  |<------ 收到私聊消息 -------------------|
  |                                        |
`

### 7.2 聊天室消息流程

`
1. 用户在聊天室输入消息，点击发送
2. 客户端通过WebSocket发送消息：
   - 聊天室ID
   - 消息内容
   - 消息类型（text/file）
   - 文件ID（如果是文件消息）
3. 服务端接收消息，验证：
   - 用户Token有效性
   - 用户是否为聊天室成员
   - 消息内容合规性
4. 验证通过后：
   - 保存消息到数据库（room_messages表）
   - 通过WebSocket广播给聊天室所有成员
   - 返回发送成功响应给发送者
5. 其他成员收到WebSocket消息通知：
   - 显示新消息提示
   - 更新消息列表
`

### 7.3 私聊消息流程

`
1. 用户选择私聊对象，输入消息，点击发送
2. 客户端通过WebSocket发送消息：
   - 接收者ID
   - 消息内容
   - 消息类型（text/file）
   - 文件ID（如果是文件消息）
3. 服务端接收消息，验证：
   - 用户Token有效性
   - 接收者是否存在
4. 验证通过后：
   - 保存消息到数据库（private_messages表）
   - 通过WebSocket推送给接收者
   - 返回发送成功响应给发送者
5. 接收者收到WebSocket消息：
   - 显示新消息通知
   - 更新消息列表
`

### 7.4 文件消息流程

`
1. 用户选择文件上传
2. 客户端上传文件到服务器：
   - 聊天室文件：POST /api/rooms/{room_id}/files
   - 私聊文件：POST /api/files/private
3. 服务端处理：
   - 验证文件类型（白名单）
   - 验证文件大小（最大50MB）
   - 生成UUID文件名
   - 保存文件到存储目录
   - 创建文件记录（room_files或files表）
4. 返回文件信息：
   - file_id
   - file_name
   - file_size
   - mime_type
5. 客户端发送消息时带上file_id
6. 接收者收到消息后：
   - 显示文件名和大小
   - 点击可以下载文件
`

### 7.5 WebSocket消息格式

#### 7.5.1 聊天室消息
`json
{
   type: room_message,
  data: {
    message_id: 123,
    room_id: 1,
    sender_id: 10,
    sender_username: 张三,
    content: 你好,
    message_type: text,
    created_at: 2026-11-04T10:00:00
  }
}
`

#### 7.5.2 私聊消息
`json
{
  type: private_message,
  data: {
    message_id: 456,
    sender_id: 10,
    sender_username: 张三,
    content: 在吗,
    message_type: text,
    created_at: 2026-11-04T10:01:00
  }
}
`

#### 7.5.3 文件消息
`json
{
  type: room_message,
  data: {
    message_id: 789,
    room_id: 1,
    sender_id: 10,
    sender_username: 张三,
    content: ",
    message_type: file,
    file: {
      file_id: 100,
      file_name: 报告.pdf,
      file_size: 1024000,
      mime_type: application/pdf
    },
    created_at: 2026-11-04T10:02:00
  }
}
`

---

## 8. 性能与可靠性

### 8.1 性能优化
- WebSocket长连接复用
- 数据库索引优化

### 8.2 容错机制
- WebSocket断线自动重连
- 心跳保活检测(30秒间隔)
- 数据库连接池

### 8.3 监控与日志
- 请求日志记录
- 错误日志记录
- WebSocket连接状态监控
- 登录日志记录（时间、IP、终端）

---

## 9. 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| v1.0 | 2026-11-04 | 初始版本 |
| v1.1 | 2026-11-04 | 新增数据库设计章节，更新用户模块（邮箱绑定、验证码、多点登录），更新聊天室模块（加入审批、成员时间记录） |
| v1.2 | 2026-11-04 | 新增文件存储表(room_files, files)，新增聊天交互过程章节，补充WebSocket消息格式 |
