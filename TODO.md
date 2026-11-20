# 📝 项目 TODO 清单

> 更新日期：2026-11-20
> 说明：按优先级从高到低排列，P0 = 必须做，P1 = 重要，P2 = 可以排后

---

## 🔥 P0 — 当前紧急任务

### 1. 手机端 uni-app 开发（预计 5-7 天）

**依赖**：后端 API 和 WebSocket 全部就绪，前端 Vue.js 已完成（作为参考实现）

| 模块 | 文件 | 说明 | 预估工时 |
|------|------|------|----------|
| 项目脚手架 | pages.json / main.js / manifest.json | HBuilderX 项目配置 | 0.5天 |
| API 层 | api/ 目录 | request.js / auth.js / channel.js / message.js / friend.js | 0.5天 |
| 登录注册 | pages/login/ + pages/register/ | 表单+JWT token 持久化 | 0.5天 |
| 首页频道列表 | pages/channels/ | 频道列表、创建、删除 | 0.5天 |
| 聊天室 | pages/chat/ | WebSocket 连接、消息收发、历史加载、文件上传 | 2天 |
| 好友与私聊 | pages/friends/ + 聊天室私聊 | 好友 CRUD、私聊 WebSocket | 1天 |
| 个人设置 | pages/settings/ | 头像/昵称/密码 | 0.5天 |
| 联调测试 | — | 与后端全流程联调 | 0.5天 |

### 2. 项目启动与运行验证

- [ ] 确认 Web 前端能正常启动（npm run dev 无报错）
- [ ] 确认后端正常启动（uvicorn app.main:app 无报错）
- [ ] 登录 → 频道列表 → 聊天室 → 发消息 → 私聊 全流程跑通
- [ ] WebSocket 心跳/重连机制验证
- [ ] 修复任何启动或运行错误

---

## ⏳ P1 — 重要任务

### 3. 后端测试（预计 3-5 天）

| 模块 | 测试内容 | 说明 |
|------|----------|------|
| 单元测试 | 创建 tests/ 目录 + conftest.py | pytest + SQLite 内存数据库 |
| API 测试 | auth / room / message / private / file / search | 每个路由 2-3 个用例 |
| WebSocket 测试 | 连接/认证/消息收发/心跳/断线重连 | WebSocket 生命周期全覆盖 |
| 模型关系测试 | User/Room/Message/PrivateChat 关系验证 | SQLAlchemy 关系正确性 |

### 4. 前后端联调测试（预计 2-3 天）

- [ ] 所有 API 端点逐一验证
- [ ] WebSocket 连接/消息/心跳/重连全流程
- [ ] 文件上传下载流程
- [ ] 搜索功能验证
- [ ] 边界情况测试（并发/大数据/权限）

---

## 🗓️ P2 — 可排后

### 5. 生产部署配置（预计 1-2 天）

- [ ] Dockerfile（后端 + 前端）
- [ ] docker-compose.yml（后端/前端/数据库）
- [ ] Nginx 反向代理配置
- [ ] 环境变量文档
- [ ] 部署指南

### 6. 增强功能（可选）

- [ ] 表情/Emoji 选择器（前端）
- [ ] 消息转发
- [ ] 消息引用预览优化
- [ ] 深色模式（前端）
- [ ] 国际化（i18n）

---

## ✅ 已完成的工作

### 后端（全部完成）
- [x] FastAPI 项目结构与配置
- [x] 认证模块（注册/登录/JWT/OAuth2）
- [x] 用户模型与 CRUD
- [x] 频道/房间模型与 CRUD + 成员管理
- [x] 消息模型与 CRUD（发送/获取/删除/编辑/历史）
- [x] 私聊模型与 CRUD
- [x] 文件上传/下载
- [x] 搜索功能
- [x] WebSocket 完整实现（心跳/重连/房间/私聊）
- [x] Utils 工具模块
- [x] Cleanup 清理路由

### 前端 Vue.js（全部完成）
- [x] 项目脚手架（Vite + Element Plus + Pinia + Vue Router）
- [x] API 层封装 + JWT 拦截器
- [x] 登录/注册页面
- [x] 频道列表页（创建/删除）
- [x] 聊天室页面（WebSocket 消息/文件/回复/提及/编辑/删除/历史加载）
- [x] 好友管理页面（添加/删除/搜索/私聊入口）
- [x] 个人设置页面（头像/昵称/密码）
- [x] MainLayout 布局（侧边栏菜单 + 搜索框）
- [x] 状态管理（UserStore / ChatStore / FriendStore）
- [x] JWT sub 字段类型修复（RFC 7519）
