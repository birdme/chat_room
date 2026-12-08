# 内网聊天室项目交接文档

## 项目概况

| 项目 | 内容 |
|------|------|
| 项目路径 | `D:\chat_room` |
| 技术栈 | Python 3.13 + FastAPI + SQLAlchemy 2.0 + SQLite + Vue 3 + Vite + Element Plus + Pinia |
| 数据库 | SQLite（`backend/data/chat.db`） |
| 后端启动 | `cd backend; python -m uvicorn app:create_app --factory --host 127.0.0.1 --port 8000` |
| 前端启动 | `cd web; npm run dev`（默认 5173） |
| 最后更新 | 2026-12-03 |

## 当前已完成的功能

### 后端（`backend/`）

```
backend/
├── run.py                    # 启动脚本
├── app/
│   ├── __init__.py           # create_app() 工厂 + lifespan
│   ├── api/
│   │   ├── auth.py           # 认证 API（register/login/me）
│   │   ├── room.py           # 聊天室 API（列表/创建/详情/更新/删除/加入/退出/成员/导出）
│   │   ├── message.py        # 消息 API（发送/列表/搜索/删除/置顶/上传/下载）
│   │   ├── admin.py          # 管理 API（用户/聊天室管理）
│   │   ├── private.py        # 私聊 API（创建/获取会话、导出）
│   │   ├── sessions.py       # 会话 API（活跃会话列表）
│   │   └── ws.py             # WebSocket 路由（认证 + 连接管理）
│   ├── core/                 # 安全/配置/中间件
│   ├── crud/                 # 数据访问层
│   ├── models/               # ORM 模型（user/room/message/attachment/private_chat/login_session）
│   ├── schemas/              # Pydantic 模型
│   ├── services/             # 业务逻辑层
│   ├── websocket/            # WebSocket 连接管理器/处理器/心跳
│   └── utils/                # 工具函数（file_lock/file_utils 等）
```

已实现的路由：

| 路由前缀 | 文件 | 接口列表 |
|---------|------|---------|
| `/api/auth` | `api/auth.py` | POST `/register`, POST `/login`, GET `/me`, PUT `/me` |
| `/api/rooms` | `api/room.py` | GET 列表, POST 创建, GET `/{id}`, PUT `/{id}`, DELETE `/{id}`, POST `/{id}/join`, POST `/{id}/leave`, GET `/{id}/members`, GET `/{id}/export` |
| `/api/messages` | `api/message.py` | GET `/room/{room_id}`, POST 发送, GET `/search`, DELETE `/{id}`, POST `/{id}/pin`, POST `/upload`, GET `/files/{id}/info`, GET `/files/{id}/download` |
| `/api/admin` | `api/admin.py` | GET `/users`, PUT `/users/{id}/status`, GET `/rooms`, PUT `/rooms/{id}/status` |
| `/api/private` | `api/private.py` | GET `/{target_user_id}`（创建/获取私聊会话）, GET `/{target_user_id}/export`（导出） |
| `/api/sessions` | `api/sessions.py` | GET `/active`（活跃会话列表）, POST `/logout`（退出登录） |
| `/ws` | `api/ws.py` | WS `/room/{room_id}`, WS `/private/{private_chat_id}`, WS `/{room_id}`（兼容旧版） |
| `/api/health` | `app/__init__.py` | GET 健康检查 |
| `/static` | `app/__init__.py` | 静态文件挂载（UPLOAD_DIR） |### 前端（`web/`）

```
web/
├── src/
│   ├── api/                  # API 封装（auth/user/channel/message/request）
│   ├── components/           # AppLayout.vue（侧边栏 + Tab 切换）
│   ├── layouts/              # MainLayout.vue
│   ├── router/               # Vue Router 路由
│   ├── stores/               # Pinia（user store）
│   ├── styles/               # 全局样式（app.css）
│   ├── views/                # 页面（Login/Register/Channels/ChatRoom/PrivateChat/Settings）
│   └── main.js               # 入口
```

## 本次前端 review 已完成修复（F-01~F-16）

| 编号 | 问题 | 状态 |
|------|------|------|
| F-01 | API 路径不匹配（`/user/password` 不对） | ✅ 已修复（已改为 `/auth/me`） |
| F-02 | `DELETE /api/rooms/{room_id}` 路由不存在 | ✅ 已修复（后端已补） |
| F-03 | `/ws` 代理路径与 Nginx 冲突 | ✅ 已修复（补充 Nginx 参考配置 `deploy/nginx.conf.example`） |
| F-04 | `utils/axios.js` 废弃且指向错误端口 | ✅ 已修复（已删除） |
| F-05 | `Settings.vue` 修改密码不可用 | ✅ 已修复（F-01 一并修复） |
| F-06 | WebSocket 发送消息缺少 `room_id` | ✅ 已修复（已显式携带 `room_id`） |
| F-07 | 聊天历史没有分页 | ✅ 已修复（无限滚动已实现） |
| F-08 | Router 守卫使用 camelCase `isLoggedIn` | ✅ 已修复（改为 `is_logged_in`） |
| F-09 | `Friends.vue`/`friend.js` 空文件 | ✅ 已修复（已删除） |
| F-10 | `message.js` 中 camelCase 参数 | ✅ 已修复（统一 snake_case） |
| F-11 | 字段命名 snake_case 不一致 | ✅ 已修复（`current_user`、`is_logged_in` 等） |
| F-12 | `global.css`/`app.scss` 重复 | ✅ 已修复（合并为 app.css） |
| F-13 | `sender_nickname` 冗余 | ✅ 已修复（移除） |
| F-14 | `chat.js` 死代码 | ✅ 已修复（已删除） |
| F-15 | `utils/axios.js` 重复封装 | ✅ 已修复（已删除） |
| F-16 | `__dirname` 在 ESM 不可用 | ✅ 已修复（vite.config.js 用 fileURLToPath） |## 2026-12-03 新增已完成

### ✅ 多终端登录支持
- ✅ 新增 `login_sessions` 表（含 IP、终端类型 pc/mobile、过期时间）
- ✅ 实现 `GET /api/sessions/active` 返回在线会话列表（按终端粒度）
- ✅ 修改 `websocket/manager.py` 支持同用户多终端连接
- ✅ 登录/注册时自动创建登录会话
- ✅ 前端侧边栏"用户列表"可显示在线用户（含 `[PC IP]`/`[手机 IP]`）

### ✅ 私聊功能
- ✅ 后端新增 `GET /api/private/{target_user_id}` 创建/获取私聊会话
- ✅ 前端新增 `PrivateChat.vue` 私聊页面
- ✅ 路由新增 `/private/:userId`
- ✅ 点击侧边栏在线用户进入私聊页面
- ✅ 基于 WebSocket `/ws/private/{private_chat_id}` 实现消息实时收发

### ✅ 侧边栏改造（参照 demo）
- ✅ 侧边栏顶部显示用户头像/昵称/在线状态/退出登录/系统设置
- ✅ 侧边栏 Tab 切换（用户列表/聊天室）
- ✅ 聊天室页面添加导出/成员/文件上传按钮

### ✅ 其他后端改进
- ✅ `api/sessions.py` 新增（活跃会话列表/退出登录）
- ✅ `models/login_session.py` 新增（LoginSession 模型）
- ✅ `crud/login_session.py` 新增（登录会话 CRUD）## 当前未完成/待办事项

### 🔴 后端待实现

1. **文件消息展示**（demo 中有 📎 按钮）
   - 前端 `ChatRoom.vue` 已加了文件上传按钮，但上传后消息列表未显示
   - 需要支持在消息列表中显示文件消息

2. **欢迎页**（demo 中有欢迎页）
   - 当前 `/` 重定向到 `/channels`，需改为欢迎页

### 🟡 前端待完善

1. **欢迎页** — demo 中有欢迎页，当前直接展示频道列表
2. **私聊历史消息** — 私聊页面目前通过 WebSocket 接收新消息，但历史消息未加载
3. **文件消息显示** — 文件上传后只在数据库记录，不在消息列表显示
4. **私聊导出** — 私聊页面未接入 `GET /api/private/{id}/export` 按钮

## 启动方式

### 后端
```
cd D:\chat_room\backend
python -m uvicorn app:create_app --factory --host 127.0.0.1 --port 8000
```

### 前端
```
cd D:\chat_room\web
npm run dev
```

## 测试验收

- 登录 → 注册 → 进入聊天室 → 发消息 → 发送文件 → 导出聊天记录 → 成员列表 → 删除聊天室
- 多终端登录：PC + 手机同时登录同一账号，不互相踢出
- 在线会话列表：显示不同终端 IP
- 点击在线用户 → 进入私聊 → 发送私聊消息

## 项目规则

- 字段命名：全项目 snake_case（后端 + 前端统一）
- Git 分支：master
- 提交格式：`type: 描述`（feat/fix/docs/style/refactor/perf/test）
- 不维护 CHANGELOG.md，只更新 `project_status.md`

---
*交接文档更新时间：2026-12-03*