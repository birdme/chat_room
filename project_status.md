# 📋 项目整体状态总结报告

> 生成日期：2026-11-20
> 最近更新：2026-12-11，全项目状态同步

---

## 一、项目结构现状

\chat_room/
├── backend/         ✅ 后端 (FastAPI)
│   └── app/
│       ├── core/        ✅ config, security, database
│       ├── models/      ✅ user, room, message, attachment, private_chat
│       ├── api/         ✅ auth, room, message, private, file, search, cleanup
│       ├── crud/        ✅ user, room, message, private_chat
│       ├── schemas/     ✅ user, room, message, private_chat
│       ├── services/    ✅ auth/room/message/file/notification 等服务
│       ├── websocket/   ✅ manager.py, handlers.py, heartbeat.py
│       └── api/ws.py    ✅ 认证+路由转发薄层
├── web/             ✅ 前端 (Vue.js) — 全部开发完成（24 个代码文件）
├── mobile/          🔶 手机端 (uni-app) — 目录结构存在，无代码文件
├── docs/            ✅ detailed_design.md, 任务书.md, requirements.md, 修改建议清单.md
└── tests/           ✅ backend/tests + web/tests

---

## 二、后端完成情况 ✅（全部完成）

| 模块             | 状态    | 说明                                              |
| --------------  | ------ | ------------------------------------------------ |
| 入口 main.py     | ✅ 已完成 | app/main.py（create_app() 工厂函数）, run.py 备用入口 |
| Config 配置      | ✅ 已完成 | settings, SECRET_KEY, DB 配置等                     |
| Security 安全    | ✅ 已完成 | JWT 生成/验证（RFC 7519 sub 修复），密码哈希，OAuth2    |
| Database        | ✅ 已完成 | SQLite + SQLAlchemy 初始化                          |
| Models          | ✅ 已完成 | User, Room, room_members, Message, Attachment, PrivateChat |
| API routes      | ✅ 已完成 | auth（注册/登录/个人信息）、room（CRUD+成员管理）、message（发送/获取/删除/历史/编辑）、private（私聊 CRUD）、file（上传/下载）、search（搜索）、cleanup（清理） |
| CRUD            | ✅ 已完成 | user, room, message, private_chat                   |
| Schemas         | ✅ 已完成 | user, room, message, private_chat                   |
| Services        | ✅ 已完成 | auth_service, room_service, message_service, file_service, notification_service |
| WebSocket       | ✅ 已完成 | manager.py（ConnectionManager）、handlers.py（房间/私聊/心跳分发）、heartbeat.py（自动超时清理）、api/ws.py（令牌认证+路由） |
| Utils           | ✅ 已完成 | file_lock.py, file_utils.py, response.py, time.py, validators.py |
| Tests           | ✅ 已完成 | pytest 覆盖认证、房间、消息、私聊、文件、登录会话与实时 WebSocket |

---

## 三、前端 Web 端完成情况 ✅（全部开发完成）

| 模块           | 状态    | 文件清单                                                         |
| -------------- | ------- | ---------------------------------------------------------------- |
| 入口           | ✅      | index.html, main.js, App.vue                                      |
| 路由配置       | ✅      | router/index.js（6 条路由：Login/Register/Channels/ChatRoom/Settings/404重定向） |
| 状态管理       | ✅      | stores/user.js, stores/chat.js, stores/friend.js                  |
| API 层         | ✅      | api/auth.js, api/channel.js, api/friend.js, api/message.js, api/request.js |
| 布局           | ✅      | layouts/MainLayout.vue（侧边栏菜单+顶栏搜索+路由视图）             |
| 页面           | ✅      | Login.vue, Register.vue, Channels.vue, ChatRoom.vue, Friends.vue, Settings.vue |
| WebSocket 通信 | ✅      | ChatRoom.vue 内完整实现：连接建立、自动重连(3s)、心跳(25s)、消息收发、私聊支持 |
| 认证页面       | ✅      | Login.vue（表单验证+JWT）+ Register.vue（注册后自动登录）          |
| 频道管理       | ✅      | Channels.vue（列表/创建/删除）+ ChatRoom.vue（历史/实时/消息操作）   |
| 私聊           | ✅      | Friends.vue（好友列表/搜索/添加/删除+私聊入口）+ ChatRoom.vue 支持 WS 私聊 |
| 文件上传       | ✅      | ChatRoom.vue 内嵌 Element Plus Upload 组件 + 文件预览             |
| 个人设置       | ✅      | Settings.vue（头像上传/昵称修改/密码修改）                        |
| 消息功能       | ✅      | 发送/删除/编辑/历史加载（无限滚动）/回复/提及(@)/消息状态（已读/未读） |
| 搜索           | ✅      | MainLayout.vue 顶部全局搜索框                                     |

### 前端文件清单（共 24 个代码文件）

- **api/**（5 个）: auth.js, channel.js, friend.js, message.js, request.js
- **layouts/**（1 个）: MainLayout.vue
- **stores/**（3 个）: user.js, chat.js, friend.js
- **views/**（6 个）: Login.vue, Register.vue, Channels.vue, ChatRoom.vue, Friends.vue, Settings.vue
- **入口/配置**（3 个）: App.vue, main.js, router/index.js
- **静态/配置**（6 个）: index.html, vite.config.js, package.json, .env, .env.development, .gitignore

---

## 四、手机端（uni-app）完成情况 🔶

| 模块     | 状态    | 说明                                   |
| -------- | ------- | -------------------------------------- |
| 项目结构 | ✅ 已创建 | manifest.json, pages.json, main.js 等   |
| 目录结构 | ✅ 已创建 | pages/, components/, static/ 空目录     |
| 代码文件 | ❌ 空    | 没有任何 .vue 文件                      |

---

## 五、文档状态 ✅

| 文档               | 状态   | 说明                          |
| ------------------ | ------ | ---------------------------- |
| 任务书.md          | ✅ 完整 | 详细功能划分、里程碑、API 清单    |
| detailed_design.md | ✅ 完整 | 详细设计、消息格式、API 定义     |
| requirements.md    | ✅ 完成 | 需求文档                       |
| 修改建议清单.md    | ✅ 完成 | 问题追踪                       |
| project_status.md  | ✅ 当前 | 全项目状态同步                  |

---

## 六、核心差距总表

| 待完成项                          | 优先级 | 工作量 | 说明                            |
| -------------------------------- | ------ | ------ | ------------------------------- |
| ~~后端 websocket/~~              | P0     | ✅ 已完成 |                                |
| ~~后端 private_chat CRUD~~        | P0     | ✅ 已完成 |                                |
| ~~后端 utils/**~~                | P0     | ✅ 已完成 |                                |
| ~~JWT sub 类型修复~~              | P0     | ✅ 已完成 | RFC 7519 标准兼容               |
| ~~Web 前端全部开发~~              | P0     | ✅ 已完成 | 24 个文件全部完成                |
| ~~后端测试（tests/）~~           | P1     | ✅ 已完成 | pytest API + 实时 WebSocket 集成测试 |
| **前后端联调测试**                | P1     | ⏳ 2-3天  | API 对接、WebSocket 通信验证     |
| **手机端 uni-app 开发**          | P0     | 🔥 待开始 | 预计 5-7 天                     |
| **生产部署配置**                  | P2     | ⏳ 1-2天  | Docker/Nginx 配置、生产环境部署   |

---

## 七、开发优先级建议

1. **第一阶段（后端 infrastructure）** → ✅ **全部完成**
2. **第二阶段（WebSocket + 前端 Web 核心界面）** → ✅ **全部完成**
3. **第三阶段（私聊 + 文件传输前端）** → ✅ **全部完成**
4. **🔥 当前重点（P0）：手机端 uni-app 开发** → 待开始
5. **✅ P1：后端测试已完成；⏳ 前后端联调测试** → 待继续
6. **⏳ P2：生产部署配置（Docker/Nginx）** → 待开始

---

## 八、修复记录

### 2026-11-19 — 前端消息 API 对齐
- message.js URL 参数修复（list/delete 缺少 roomId/messageId）
- chat.js import 修正 + fetchMessages 改为 roomId 参数

### 2026-11-20 — JWT sub 字段类型修复
- security.py create_access_token：sub 字段强制转为 str（RFC 7519 标准）
- security.py get_current_user：sub 读取时 str→int 兼容转换

### 2026-11-20 — 前端 Web 全部开发完成
- 全部 24 个代码文件创建完成
- 登录/注册/频道列表/聊天室/好友/设置 6 个页面
- WebSocket 完整实现（连接/心跳/自动重连/房间+私聊）
- 文件上传、回复、提及、消息编辑/删除等功能

### 2026-12-10 — 全局未读通知通道
- 新增 `/ws/notifications` 全局 WebSocket 通道（登录后常连）
- 新增 `notification_service.py`，向相关用户推送 `new_message_notification`
- 前端新增 `useGlobalNotifications()`，自动累加未读计数（房间/私聊）

### 2026-12-11 — 多终端会话与会话列表
- 登录会话不再按用户去重，侧边栏在线用户按用户聚合并支持展开终端详情
- 他人终端 IP 自动脱敏，本人可查看完整终端信息
- JWT 内保留终端 `session_id`；单终端退出只失效该终端，不再踢下同账号其他终端
- WebSocket 记录终端会话，只有该用户全部连接断开后才更新登录会话离线状态

### 2026-12-11 — R11 过期会话清理事务边界
- `_deactivate_expired_sessions()` 改为只收集主键并使用 bulk update（`synchronize_session=False`）
- 清理 commit 不再持有已修改 ORM 行，避免 API 后续读取 `created_at`/`username` 触发隐式刷新
- 新增回归测试：commit + close 后重新查询的活跃行可直接访问属性，不出现 DetachedInstanceError

### 2026-12-11 — R13 统一 naive UTC 时间函数
- 新增 `app/utils/time.py::utc_now()`，集中维护数据库 naive UTC 约定
- `login_session`、`user` 的 CRUD 与各模型默认/更新时间全部移除 `datetime.utcnow()`
- 全后端 Python 代码不再调用 Python 3.12 起弃用的 `datetime.utcnow()`

### 2026-12-11 — R15 统一 connected 消息协议
- 房间/私聊 WebSocket 的 `connected` 欢迎消息补充服务端 `conn_id`
- 通知通道、房间、私聊三类连接现在均返回相同的连接 ID 字段
- 前端现有 `data.conn_id ?? Date.now()` 消费逻辑将自然使用服务端值；后端心跳仍以 scope 连接 ID 为准

### 2026-12-11 — R16 实时时序配置集中化
- 后端新增 `WEBSOCKET_HEARTBEAT_*`、`WEBSOCKET_RECONNECT_*` 与前端对应配置字段
- `ConnectionManager` / `HeartbeatConfig` 和三个前端 WS 消费点均改用集中配置，移除散落的 25/45/60/3 秒字面量
- Settings 启动校验 `reconnect < heartbeat timeout < offline grace + sync interval`
- 前端新增 `realtimeConfig.js`，支持 `VITE_WS_*` 环境变量覆盖并做启动时序校验

### 2026-12-11 — 实时连接回归修复
- 通知通道/房间/私聊的 `connected` 欢迎消息改为只发当前连接，避免同用户多终端互相覆盖 `conn_id`
- 心跳超时与登出先精确移除连接，随后 handler `finally` 再断开同一 `conn_id` 时直接忽略，避免误删同用户另一终端
- 新增真实 WebSocket 集成测试，覆盖心跳隔离、会话级同步、单终端登出、过期会话拒绝、`close_all` 清理与宽限期内重连恢复
- 测试数据库改为文件型 SQLite 并为每个请求/WS 分配独立 Session，模拟生产事务边界

### 2026-12-11 — 前端构建与 lint 修复
- `web/.eslintrc.cjs`、`web/.eslintignore` 补齐 ESLint 配置，移除对不存在 `web/.gitignore` 的引用
- 修复 `ChatRoom.vue` 缺失的 `ElMessageBox` 导入
- Element Plus 改为 `unplugin-vue-components` 按需引入，移除全量组件、全量 CSS 和全量图标注册
- 主入口仅保留 `ElMessage` / `ElMessageBox` 函数式调用所需样式，`zh-cn` 语言包通过 `ElConfigProvider` 注入
- `npm run build` 不再出现 500 kB 大 chunk 警告，最大产物由约 1.28 MB 降至约 216 kB

### 2026-12-11 — 实时测试与文档同步
- 实时相关后端测试统一为 29 项：登录会话 17 项、真实 WebSocket 集成 7 项、心跳/生命周期 5 项
- 文档补齐 `last_seen_at`、`last_disconnected_at` 字段，宽限期改为从最后断开时间起算 180 秒
- 明确周期同步按 `session_id` 粒度执行，同一用户其他终端在线不会保住过期终端
- 补齐 `connected` 欢迎消息、`conn_id` 心跳隔离、WS 关闭码与前端按需引入说明
- 测试文档补充 ST-017~ST-023、WT-036~WT-037 及自动化测试映射

### 2026-12-11 — 群内角色、邀请机制与测试补齐
- 移除系统级管理员与 `/api/admin/*`，改为 `room_members.role` 的 `founder/admin/member` 三级角色
- 公开房间可直接加入；不公开房间由群主/管理员邀请，被邀请人接受或拒绝
- 新增移除成员、设置/取消管理员、可邀请用户与邀请处理接口
- 聊天室前端补充成员角色展示、管理员设置与邀请流程
- 新增后端 API/权限/实时连接测试与前端 Vitest 用例；后端 79 项、前端 62 项全部通过
- 修正 `test_api_final.py` 被 pytest 误收集的问题，手工联调脚本明确标记为非测试

### 2026-12-11 — 前端测试覆盖率补强
- 新增 AppLayout、App、MainLayout、Welcome、Register 视图测试
- 补齐 Channels、Settings、ChatRoom、PrivateChat 的创建/删除/邀请/导出/下载/上传/分页/重连与失败分支
- 前端 Vitest 由 62 项增至 144 项，全部通过
- `src/**` 覆盖率：语句 99.66%、分支 88.70%、函数 90.12%
- `npm run build` 与 `npx eslint . --ext .vue,.js,.jsx,.cjs,.mjs` 均通过

### 2026-12-12 — Windows 离线安装包
- `dist_offline/ChatRoom-Setup-1.0.0-windows-x64.exe`：7z 自解压 + 内置 Python 3.13，约 27 MB
- 验证安装/启动/重复启动/停止/卸载；卸载默认保留聊天数据到同级 `ChatRoom-data-<时间>`
- 安装脚本与批处理改为纯 ASCII，避免中文 Windows 代码页下批处理被截断

### 2026-12-12 — Windows 便携版
- `dist_portable/ChatRoom-Portable-1.0.0-windows-x64.zip`：解压后双击 `start.bat` 即用，无需安装
- 首次启动自动生成 `config/chatroom.env`（随机 SECRET_KEY、端口、绝对路径）并放行防火墙端口
- 启动器等待健康检查通过后打开浏览器，重复双击不会重复拉起进程
- 实测：解压 → 启动 → 注册接口 201 → 重复启动复用 → `stop.bat` 停止 → 再次启动
- 便携包与安装包共用同一套内置 Python 运行时，约 37 MB

### 2026-12-12 — 第三方许可证合规
- 新增 `tools/gen_third_party_notices.py`，从实际打包的 Python dist-info、npm `node_modules`
  与 7-Zip 许可文件中自动收集许可证正文，按正文去重生成 `THIRD-PARTY-NOTICES.md`
- 覆盖 Python 3.13/3.12 运行时、Microsoft VC++ 运行库、41 个 Python 依赖、79 个前端依赖
  与 7-Zip SFX 外壳；缺失许可证文件的 npm 包按 MIT 标准条文补齐
- Windows 安装包、Windows 便携包、Linux 便携包均内置 `LICENSE` 与
  `THIRD-PARTY-NOTICES.md`，安装/便携说明与 README 同步补充许可证指引
### 2026-12-12 — iPhone 打不开 HTTPS 页面（TLS 套件修复）
- 现象：iPhone Safari 访问 `https://192.168.1.228:8443` 报“打不开该网页”，
  同一地址 Android/桌面 Chrome 正常；8088 证书安装页可打开，说明网络与证书分发无问题
- 根因：uvicorn 0.24 的 `create_ssl_context` 默认 `ssl_ciphers="TLSv1"`，该别名在
  OpenSSL 3 下会**关掉 TLS 1.2 的 AES-GCM/ChaCha20**，只剩 CBC-SHA；iOS ATS 要求
  前向保密 + AEAD，握手被系统直接拒绝（服务端日志无任何请求记录）
- 修复：`--ssl-ciphers "ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:!aNULL:!eNULL:!MD5:!DSS"`
  写入 `tools\start_https.ps1`，并同步到 `docs\pwa_environment_checklist.md`
- 验证：TLS1.2 `ECDHE-RSA-AES128-GCM-SHA256` / `AES256-GCM` / `CHACHA20-POLY1305`
  全部握手成功；CA 校验下 `/api/health` 200；注册 201；WSS `/ws/notifications` 连接成功；
  Chrome headless（iPhone UA、390×844）打开 `/#/login` 无 JS 报错
- 附带修复：`start_https.ps1` 原为无 BOM 的 UTF-8，PowerShell 5.1 按 GBK 解析导致中文
  注释破坏换行、`$env:SSL_CIPHERS` 变空；注释已改为纯 ASCII
- 8443 服务以新参数重启（PID 56660），端口 8000/8088/8443 均在监听

### 2026-12-13 — PWA-07 移动端布局收口
- `Channels.vue` 在 ≤768px 改用卡片列表，320/375/390/768 四档宽度均无横向滚动
- `Settings.vue` 窄屏取消表单 400px 限宽并收窄页面内边距，表单按钮全宽
- `ChatRoom.vue` / `PrivateChat.vue` 头部按钮收进“更多”下拉；点外部、Esc 自动关闭，
  点“更多”自身不会误关；菜单在 320px 下右缘 308px，不溢出
- 两处输入框新增 `@click="scrollToBottom"`，焦点/点击都会滚到最新消息；
  消息区与输入区补 `env(safe-area-inset-bottom)`
- 验证：Chrome headless 移动视口（320/375/390/768 + 844×390 横屏 + standalone +
  高度 420 模拟键盘），`scrollWidth == clientWidth`；前端 Vitest 170 项全通过
  （新增 `mobileViewport` 单测 3 项），ESLint 无告警，`npm run build` 通过；
  真机 iOS/Android 仍待手动复跑

### 2026-12-13 — PWA-08 网络状态、后台恢复与实时重连
- 新增统一生命周期 `useRealtimeLifecycle` / `pageLifecycle`：聊天页、私聊页、全局通知
  共用；回前台按隐藏时长判定长后台，bfcache 恢复同样视为长后台
- 长后台（>30s）直接重建 WebSocket，短后台立即 `ping` 探活；`offline` 关闭连接并禁用发送，
  `online` 重建并补拉；`onclose` 重连定时器统一清理，离开页面不再重连
- 补拉按消息 `id` 合并去重（`merge_messages_by_id`），房间 50 条 / 私聊 100 条，
  `history_loaded` 同步维护，避免把历史消息当新消息插入
- 聊天页头部展示“已连接 / 连接中 / 已断开 / 离线”文字状态，通知通道恢复后未读继续递增
- 验证：Chrome headless 断网→恢复补拉 1 条、重复 0 条，390px 无横向滚动，
  离开聊天页后 WS 不重建；前端 Vitest 25 个文件 / 189 项全部通过，ESLint 无告警，
  `npm run build` 通过；iOS 真机锁屏 1 分钟待复跑

### 2026-12-13 — PWA-09 更新提示、缓存版本与发布安全
- 新增底部更新条 `PwaUpdateBadge.vue`：关闭即“稍后”，不清 `need_refresh`；
  设置页待更新时提供“发现新版本，去更新”重新展示
- `registerServiceWorker.js` 采用 prompt 模式，`skipWaiting: false`；重开页面时从
  `registration.waiting` 恢复提示，每 60 分钟 `registration.update()`；激活前清旧运行时缓存，
  `controllerchange` 兜底重载
- 更新前若聊天/私聊输入框有草稿，先 `ElMessageBox.confirm`；取消后保持待更新状态
- 版本号由 `vite.config.js` 注入 `__APP_VERSION__`，设置页显示“当前版本 v1.0.0”
- 验证：Chrome 158 headless + CDP 发布新构建 → 出现“有新版本 / 立即更新” → 点击后由新 SW
  接管；`/sw.js`、manifest、`/` 均 `no-cache`，`/assets/*` immutable；前端 28 个文件 / 200 项
  全通过，ESLint 无告警，`npm run build` + `npm run check:pwa` 通过；真机更新流程待复跑
