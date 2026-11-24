# Web 前端代码 Review 报告

> 日期：2026-11-24
> 范围：`web/src/` 下所有 Vue 组件、Pinia stores、API 封装、路由
> 对照：后端已实现的 REST API（见 OpenAPI schema）

---

## 一、严重问题（影响功能/数据正确性）

### F-01【高】API 路径与后端不匹配
- **位置**：`web/src/api/user.js`
- **问题**：`userApi.changePassword()` 调 `PUT /user/password`，`getProfile()` 调 `GET /user/profile`。
  但后端实际没有 `/api/user/*` 路由（只有 `/api/auth/me` 的 GET/PUT）。
  导致**修改密码功能完全不可用**（Settings.vue 点击保存会 404）。
- **后端应有接口**：
  - `PUT /api/auth/me`（body 可含 password）
  - `GET /api/auth/me`
- **建议**：`userApi` 改为对齐 `/api/auth/me`；或在后端补 `/api/user/password` 端点。

### F-02【高】频道删除接口不存在
- **位置**：`web/src/api/channel.js` → `delete(id) { return request.delete('/rooms/' + id) }`
- **问题**：后端 OpenAPI 中没有 `DELETE /api/rooms/{room_id}` 路由（只有 PUT）。
  Channels.vue 的「删除」按钮点击后必然 404。
- **建议**：后端补 `DELETE /api/rooms/{room_id}`；或前端改为调用已有的禁用接口。

### F-03【高】聊天室路由与后端 WebSocket 路径冲突
- **位置**：`web/src/views/ChatRoom.vue` → `getWebSocketUrl()`
- **问题**：前端 WS URL 为 `/ws/room/${roomId}?token=...`，但 dev 代理（vite.config.js）只代理了 `/ws`。
  生产环境 Nginx 如果直接托管 `/ws/room/...`，会与前端 Vite 开发端口（5173）不匹配。
- **建议**：确认生产 Nginx 对 `/ws` 的代理配置；开发代理中 `/ws` 的 proxy 目标正确（`ws://localhost:8000`）。

### F-04【高】`utils/axios.js` 已被废弃但仍被引用
- **位置**：`web/src/stores/chat.js` 引用了 `@/utils/axios`
- **问题**：`utils/axios.js` 的 baseURL 写死为 `http://localhost:8765`（DeepSeek 桥接端口，不是后端）。
  一旦该 store 被使用会连接错误服务器。
  同时该 store 中调用的接口路径为 `/api/channels`、`/api/messages/{channelName}`，
  与后端实际 REST 路径（`/api/rooms`、`/api/messages/room/{room_id}`）不匹配。
- **建议**：chat store 不再使用，或应改用 `@/api/request.js` 并修正 API 路径。

---

## 二、中等问题（体验/可维护性）

### F-05【中】`Settings.vue` 修改密码接口不可用（见 F-01）
- 已合并到 F-01，前端页面存在但无法工作。

### F-06【中】WebSocket 发送消息缺少 `room_id`
- **位置**：`web/src/views/ChatRoom.vue` → `sendMessage()`
- **问题**：发送 WS 消息时 `ws.send(JSON.stringify({ type: "new_message", content: text }))`，
  没有带 `room_id`。后端 `websocket/handlers.py` 的 `_handle_new_message` 会从 `scope` 中取 `room_id`，
  scope 在连接时注入，所以功能正常。
  但如果用户切换到其他房间，`channelId` 变化后 scope 未变，可能发错房间。
- **建议**：始终显式携带 `room_id`，并在收到 `onclose` 后防止重复重连（加 isUnmounted 标志）。

### F-07【中】聊天历史分页与无限滚动缺失
- **位置**：`web/src/views/ChatRoom.vue` → `fetchHistory()`
- **问题**：`messageApi.list()` 未传 `skip` / `limit` 参数，后端默认取前 100 条。
  没有「加载更多」或无限滚动，聊天消息超过 100 条后无法查看更早记录。
- **建议**：增加分页逻辑（`skip` / `limit`），滚动到顶部时加载更多。

### F-08【中】`Router` 守卫引用 store 时机问题
- **位置**：`web/src/router/index.js` → `router.beforeEach`
- **问题**：在 `beforeEach` 中调用 `useUserStore()`。如果路由守卫在 Pinia 实例化之前触发可能报错（虽然 Pinia 通常在 `app.use(pinia)` 前已可用）。
  更关键的是使用了 `store.isLoggedIn`（camelCase），但 store 暴露的是 `is_logged_in`（snake_case）。
- **建议**：改为 `store.is_logged_in`；或将 store 的 getter 也暴露为 `isLoggedIn`。

### F-09【中】`Friends.vue` 与 `api/friend.js` 为空文件
- **位置**：`web/src/views/Friends.vue`（0 字节）、`web/src/api/friend.js`（0 字节）
- **问题**：好友/私聊功能完全没有实现（后端有 private_chat 支持）。
  而且路由配置中根本没有 `/friends` 路由，页面无法访问。
- **建议**：补齐朋友/私聊列表页面，或从路由中移除该入口（当前路由无 `/friends`，只是文件残留）。

---

## 三、低问题（代码质量/一致性）

### F-10【低】`api/message.js` 的 `delete(channelId, messageId)` 中 `channelId` 未使用
- **位置**：`web/src/api/message.js`
- **问题**：参数 `channelId` 在函数体内没有用到（直接调用 DELETE `/messages/{messageId}`）。
- **建议**：删除该参数或加 `_` 前缀。

### F-11【低】字段命名不一致
- **位置**：`web/src/stores/user.js`、`web/src/router/index.js`
- **问题**：store 中暴露 `is_logged_in`（snake_case），但其他地方用 `isLoggedIn`（camelCase）。
  `AGENTS.md` 要求全项目统一 snake_case。
- **建议**：统一为 `is_logged_in`。

### F-12【低】全局 CSS 重复/冗余
- **位置**：`web/src/styles/app.scss` 与 `web/src/styles/global.css`
- **问题**：两个文件都有全局 reset 样式（`* { margin: 0; padding: 0; }`），内容重复。
  且 `main.js` 只引入了 `app.scss`，`global.css` 未被引用。
- **建议**：合并为一个文件，删除未引用文件。

### F-13【低】`ChatRoom.vue` 中的 `msg.sender_name || msg.sender_nickname` 冗余
- **位置**：`web/src/views/ChatRoom.vue` 模板
- **问题**：后端 `MessageResponse` 只有 `sender_name`，没有 `sender_nickname` 字段，`||` 右分支永远为空。
- **建议**：直接使用 `msg.sender_name`。

### F-14【低】`chat.js` store 未被任何视图使用
- **位置**：`web/src/stores/chat.js`
- **问题**：定义的 `useChatStore` 没有被任何 `.vue` 文件 import。属于废弃代码。
- **建议**：删除或在现有页面中使用。

### F-15【低】`utils/axios.js` 与 `api/request.js` 重复封装
- **位置**：`web/src/utils/axios.js` 与 `web/src/api/request.js`
- **问题**：两个 axios 实例重复，功能类似但 baseURL 不同（一个写死 8765，一个用环境变量）。
- **建议**：仅保留 `api/request.js`，删除 `utils/axios.js`。

### F-16【低】`vite.config.js` 缺少 `@` alias 配置的 `__dirname` 兼容
- **位置**：`web/vite.config.js`
- **问题**：`path.resolve(__dirname, 'src')` 在 ESM 模式（Vite 默认）下可能无法使用 `__dirname`（Node ESM 没有 `__dirname`）。
- **建议**：使用 `fileURLToPath(new URL('./src', import.meta.url))` 替代。

---

## 四、汇总

### 按严重程度

| 级别 | 数量 | 编号 |
|------|------|------|
| 高 | 4 | F-01, F-02, F-03, F-04 |
| 中 | 5 | F-05, F-06, F-07, F-08, F-09 |
| 低 | 7 | F-10, F-11, F-12, F-13, F-14, F-15, F-16 |

### 优先建议

1. **修复 F-01/F-02**（API 路径不匹配）——导致 Settings 修改密码、Channel 删除功能直接不可用。
2. **修复 F-04**（`utils/axios.js` 指向错误服务器）——一旦 chat store 被使用会连错后端。
3. **补齐 F-09**（Friends 页面为空）——或从路由中明确移除。
4. **后续优化**：分页、WebSocket 显式 room_id、store 命名一致性等。

---
