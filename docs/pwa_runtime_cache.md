# 运行时缓存清单与发布检查（PWA-05）

## 1. 规则总览

| 匹配 | 策略 | 缓存名 | 上限 | 说明 |
|---|---|---|---|---|
| `GET /api/*` | `NetworkOnly` | 无 | — | 聊天/会话接口一律不落盘，避免跨账号串消息 |
| 同源 `/static/*` | `CacheFirst` | `chat-runtime-assets-v1` | 80 条 / 30 天 / 配额不足优先清理 | 上传图片、附件；按路径匹配，不依赖扩展名 |
| 同源 `destination === 'font'` 且非 `/static/` | `StaleWhileRevalidate` | `chat-runtime-fonts-v1` | 20 条 / 30 天 | 图标字体等静态字体 |
| `/ws/*` | 不注册路由 | 无 | — | WebSocket 不经过 Service Worker |

构建产物仍由预缓存（`workbox-precache-v2-*`）管理，`cleanupOutdatedCaches: true` 会自动删除旧预缓存。

## 2. 可缓存 / 不可缓存

**可缓存**

- 上传的图片、附件缩略图等 `/static/` 下的公开资源（响应码 200 或 opaque）。
- 同源字体文件。

**永不缓存**

- 任何 `/api/` 响应（消息、房间列表、会话、用户资料、导出记录）。
- WebSocket 帧。
- 带鉴权头的下载接口 `/api/messages/files/{id}/download`（走 NetworkOnly，离线时明确失败）。

## 3. 上传 URL 说明

- 后端 `StaticFiles` 挂载在 `/static`，实际路径形如
  `/static/files/{room_id}/{YYYY}/{MMDD}/{uuid}.{ext}` 或
  `/static/files/private_{chat_id}/...`。
- 文件名是 UUID + 原始扩展名；规则按 `/static/` 前缀匹配，**不依赖扩展名**，
  即使将来改成无扩展名路径也仍然命中。
- 这些 URL 不含 token/签名，可以安全进入 Cache Storage。
- 注意：`/static` 由 FastAPI 直接静态托管，链接本身可访问；隐私边界仍依赖 UUID 不可枚举。

## 4. 账号切换与退出

- 退出登录：`userStore.logout()` 调用 `clear_user_runtime_caches()` 删除
  `chat-runtime-assets-v1`、`chat-runtime-fonts-v1`；预缓存保留。
- 401 失效：`request.js` 清 token、`currentUser`、`unread` 并异步清理运行时缓存，然后回登录页。
- 图片附件（`mime_type` 以 `image/` 开头）在气泡内用 `<img loading="lazy">`
  内联预览，`src` 直接取 `/static/...`，因此会走上面的 CacheFirst 规则；
  加载失败（如断网且未缓存）时前端捕获 `error`，退回“📎 文件名”链接，
  不会出现破图或白屏。
- 非图片附件仍只在点击时走鉴权下载接口，不进入缓存。

## 5. 版本与清理

- 缓存名带 `-v1` 前缀 `chat-runtime-`。
- 新版本部署后，若页面没有 waiting SW，`registerServiceWorker` 启动时调用
  `purge_outdated_runtime_caches()` 删除旧前缀缓存（如 `chat-runtime-assets-v0`）。
- 若存在 waiting SW，则等用户点击“立即更新”，在 `applyServiceWorkerUpdate()`
  中先清理旧缓存再激活，避免旧 SW 使用已删除的缓存。
- **升级缓存策略时必须递增 `-v1` 并同步更新** `src/composables/useRuntimeCache.js`
  与 `vite.config.js` 中的 `cacheName`。

## 6. 发布检查项

- [ ] DevTools → Application → Cache Storage 只出现 `workbox-precache-v2-*`
      与 `chat-runtime-assets-v1` / `chat-runtime-fonts-v1`。
- [ ] 打开任意聊天页后，`/api/messages/room/*`、`/api/sessions/active` 不出现在任何缓存。
- [ ] 同一张上传图片第二次打开命中缓存（Network 面板 `(ServiceWorker)` 或 `from cache`）。
- [ ] 断网后已缓存图片可显示；未缓存图片显示 alt/占位，不白屏、不报错。
- [ ] 部署新版本后旧 `chat-runtime-*-v0` 被删除。
- [ ] 若上传目录含隐私图片：确认退出登录会清空 `chat-runtime-assets-v1`。
- [ ] 若后续给 `/static` 加鉴权签名：先确认 URL 不含长期 token，再允许缓存。

## 7. 验收记录（2026-12-13，headless Chrome + CDP）

| 项 | 结果 |
|---|---|
| 首访后 Cache Storage | 仅 `workbox-precache-v2-https://localhost:8443/` |
| 访问两次上传图片 | 新增 `chat-runtime-assets-v1`，条目为该 `/static/files/...` 路径 |
| `/api/` 是否进入缓存 | 所有缓存中 `/api/` 条目数为 0 |
| 断网请求已缓存图片 | `Image.onload` 成功（200，naturalWidth=1） |
| 断网请求未缓存图片 | `onerror` 触发，占位/alt 生效，页面不崩 |
| 部署新版本 + 刷新 | 旧 `chat-runtime-assets-v0` 被删除，仅保留 `-v1` |
| 聊天页图片附件 | 渲染 1 个 `.image-preview`，`naturalWidth > 0`，缓存条目为该 `/static/files/...` |
| 断网重载聊天页 | 已缓存图片仍显示（`.image-preview` 存在且 `complete && naturalWidth > 0`），无破图 |
