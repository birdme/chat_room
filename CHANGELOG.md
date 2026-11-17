## [2026-11-17] - 修复: 添加缺失的 TokenResponse Pydantic 模型

### 修复内容

修复 app/schemas/user.py 中缺少 TokenResponse 类定义的问题

### 变更详情

#### app/schemas/user.py
| 字段 | 说明 |
|------|------|
| **新增** TokenResponse 类 | 令牌响应模型, 包含 access_token, token_type(默认 bearer), user: UserResponse |

### 问题排查过程
1. 发现 app/api/auth.py 中导入 TokenResponse 但该 class 未在 user.py 中定义
2. 通过 ast.parse 检查所有 app/ 下 .py 文件的语法(全部通过)
3. 定位到 TokenResponse 在重构或行尾编辑中被遗漏
4. 在 UserResponse 与 MessageCreate 之间添加缺失的 TokenResponse 定义
5. 验证所有 schema 和路由导入恢复正常

## [2026-11-17] - 修复: 添加缺失的 TokenResponse Pydantic 模型

### 修复内容

修复 app/schemas/user.py 中缺少 TokenResponse 类定义的问题

### 变更详情

#### app/schemas/user.py
| 字段 | 说明 |
|------|------|
| **新增** TokenResponse 类 | 令牌响应模型, 包含 access_token, token_type(默认 bearer), user: UserResponse |

### 问题排查过程
1. 发现 app/api/auth.py 中导入 TokenResponse 但该 class 未在 user.py 中定义
2. 通过 ast.parse 检查所有 app/ 下 .py 文件的语法(全部通过)
3. 定位到 TokenResponse 在重构或行尾编辑中被遗漏
4. 在 UserResponse 与 MessageCreate 之间添加缺失的 TokenResponse 定义
5. 验证所有 schema 和路由导入恢复正常

# 变更日志 (CHANGELOG)

## [2026-11-17] - Models层重构与新增字段 - User/Room/Message/Attachment模型全面重构

### 变更内容

新增 **Room DB Model** 模型 - 替代旧的 "ChaRoom / ChatRoomMember / MessageIndex / RoomApplication / LoginSession" 的分散模型

移除非必需字段（如 role、is_muted、is_banned），精简 User 模型

新增 **Message** 模型 - 数据库表替代 JSONL 文件存储方案，含完整消息字段

新增 **Attachment** 模型 - 文件附件独立模型

统一导出 - __init__.py 统一导出 User/Room/Message/Attachment

### 字段变更

#### 用户表 (User)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| username | VARCHAR(50) | 用户名, UNIQUE, NOT NULL |
| nickname | VARCHAR(50) | 昵称 |
| email | VARCHAR(100) | UNIQUE, NOT NULL |
| password_hash | VARCHAR(255) | 密码哈希 |
| avatar_url | VARCHAR(500) | 头像URL |
| created_at | DateTime | 创建时间 |
| updated_at | DateTime | 更新时间 |
| ~~role~~ | ~~VARCHAR~~ | **已移除** -> 移至Room成员角色管理 |
| ~~is_muted~~ | ~~Boolean~~ | **已移除** |
| ~~is_banned~~ | ~~Boolean~~ | **已移除** |

#### 聊天室表 (Room)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 自增主键 |
| name | VARCHAR(100) | 聊天室名称 |
| description | TEXT | 描述 |
| creator_id | INTEGER | 创建者, FK |
| member_ids | TEXT | 成员ID JSON数组 |
| is_private | Boolean | 是否私密 |
| created_at | DateTime |  |
| updated_at | DateTime |  |

#### 消息表 (Message)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 自增主键 |
| room_id | INTEGER | FK -> room.id |
| sender_id | INTEGER | FK -> user.id |
| content | TEXT | 消息内容 |
| msg_type | VARCHAR(20) | text/image/file/system |
| status | VARCHAR(20) | active/recalled/deleted |
| mentions | TEXT | @提及 JSON数组 |
| edit_history | TEXT | 编辑历史 JSON数组 |
| reply_to | INTEGER | 回复目标, nullable |
| created_at | DateTime | 创建时间 |
| updated_at | DateTime | 更新时间 |

#### 附件表 (Attachment)
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 自增主键 |
| message_id | INTEGER | FK -> message.id |
| filename | VARCHAR(255) | 存储文件名 |
| original_filename | VARCHAR(255) | 原始文件名 |
| file_size | INTEGER | 文件大小 |
| file_type | VARCHAR(100) | MIME类型 |
| file_url | VARCHAR(500) | 访问URL |
| created_at | DateTime | 创建时间 |

### 设计说明
- 消息改为**数据库存储**，不再采用JSONL文件存储方案
- mentions/edit_history/reply_to为消息增强字段，采用JSON序列化存储
- member_ids采用JSON数组简化多对多关系
- Attachment关联Message，支持一条消息多个附件
