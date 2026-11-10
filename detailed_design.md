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
import os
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
- 参数: days? (默认2天)
- 响应: { messages: [...] }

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
- 参数: days? (默认2天)
- 响应: { messages: [...] }

#### 5.3.3 导出私聊聊天记录
- URL: GET /api/private/{target_user_id}/export
- 请求头: Authorization: Bearer {token}
- 响应: 文件下载（.txt格式）

### 5.4 消息模块（WebSocket）

#### 5.4.1 WebSocket连接
- URL: WS /ws?token={token}

#### 5.4.2 发送聊天室消息
- 请求: { type: \ room_message\, room_id, content }
- 响应: { type: \message_sent\, message_id }

#### 5.4.3 发送私聊消息
- 请求: { type: \private_message\, target_user_id, content }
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
| 4001 | 文件类型不支持 |
| 4002 | 文件大小超过限制 |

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
读取对应的聊天文件
        │
        ▼
按时间过滤（默认最近2天）
        │
        ▼
返回消息列表给客户端
`

### 8.4 导出聊天记录

`
用户点击\导出聊天记录\
        │
        ▼
读取对应的聊天文件（全部内容）
        │
        ▼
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
| auto_cleanup_enabled | false | 是否启用自动清理 |
| cleanup_interval_days | 30 | 清理间隔（天） |
| retention_days | 90 | 保留天数（超过此天数的内容会被删除或归档） |
| archive_before_delete | true | 删除前是否先归档 |

### 9.2 清理流程

`
定时任务触发
        │
        ▼
扫描聊天文件目录
        │
        ▼
检查文件修改时间
        │
        ▼
超过保留期的文件：
- 如果 archive_before_delete=true → 移动到归档目录
- 否则 → 直接删除
        │
        ▼
记录清理日志
`

---

## 10. 性能与可靠性

### 10.1 性能优化
- WebSocket长连接复用
- 聊天文件读写缓冲

### 10.2 容错机制
- WebSocket断线自动重连
- 心跳保活检测(30秒间隔)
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




