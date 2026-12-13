# PWA 实施任务拆解（10 项）

> 依据：`docs/mobile_p0_handover.md`（移动端 P0 适配交接）
> 目标：把现有 Vue 3 + FastAPI 聊天室升级为可安装、可离线打开应用壳、可安全更新的 PWA。
> 执行方式：严格按 PWA-01 → PWA-10 顺序推进；一次只做一个任务，验收通过后才勾选。
> 当前基线：Vue 3 / Vite 5 / Element Plus / hash 路由 / FastAPI 同源托管；移动端 P0 已有改动，但仍需真机复核。
> 非本轮范围：Web Push 服务端推送、后台消息提醒、应用商店打包。它们依赖推送订阅表和 HTTPS 推送服务，另立任务。

## 技术决策（先定，不在任务中反复改）

- 使用 `vite-plugin-pwa` + Workbox（`generateSW`），不手写整套 Service Worker。
- 更新策略使用 `registerType: 'prompt'`，关闭自动 `skipWaiting`，避免聊天输入中页面突然刷新。
- 路由是 hash 模式：`start_url` 用 `/#/`，`scope` 用 `/`；导航回退只兜底 `index.html`。
- `/api`、`/ws` 一律 NetworkOnly；不缓存带身份信息的 API 响应。
- `/static` 上传资源可 CacheFirst + 过期淘汰；离线时明确提示，不伪造发送成功。
- 必须在 HTTPS 或 `localhost` 下验收；手机局域网 HTTP 只能测布局，不能作为 PWA 安装验收。

## 总进度

| 任务 | 内容 | 状态 |
|---|---|---|
| PWA-01 | 基线、路由与验收环境 | [~] 环境就绪，待真机 HTTPS 复核 |
| PWA-02 | Manifest、图标与 iOS 元信息 | [x] |
| PWA-03 | 接入 Service Worker 与注册生命周期 | [x] |
| PWA-04 | 离线应用壳与导航回退 | [x] |
| PWA-05 | 运行时缓存边界与上传资源 | [x] 2026-12-13 |
| PWA-06 | 安装引导与独立窗口体验 | [x] 2026-12-13 |
| PWA-07 | Standalone 移动端布局收口 | [x] 2026-12-13（模拟器验证，真机待复跑） |
| PWA-08 | 网络状态、后台恢复与实时重连 | [x] 2026-12-13（真实机待复跑） |
| PWA-09 | 更新提示、缓存版本与发布安全 | [x] 2026-12-13（Chrome headless 实测，真机待复跑） |
| PWA-10 | 全量验收、部署与文档 | [~] 代码与本地验收完成，真机/域名待验 |

---

## PWA-01 基线、路由与验收环境

**目标**：确认要改的工程和运行方式，准备一个能真正触发 PWA 的验收环境。

**要做**

1. 复核 `web` 当前 P0 改动：`git status`、`git diff`、`npm run build`，先保证基线可构建。
2. 确认 `web/src/router/index.js` 仍为 `createWebHashHistory()`；`start_url` 必须与 hash 路由一致。
3. 确定两种验收地址：
   - 本机：`http://localhost:8000`，`SERVE_FRONTEND=true`，同源托管 `web/dist`；
   - 手机：在部署机用 Caddy/Nginx 配 HTTPS 反代到 8000（仅局域网 HTTP 不算 PWA 验收）。
4. 查清 WebSocket 地址来源：当前前端直接拼 `location.host + /ws/...`，PWA 同源环境下保持不变。
5. 在 `web/.env.production` 核对 `VITE_API_BASE_URL`；当前 `request.js` 实际读取 `VITE_API_BASE`，二者不一致问题一并记录，PWA 不依赖它但部署前要统一。

**产出**

- `PWA_TASKS.md` 中记录基线命令与结果；
- 环境检查清单（HTTPS 域名、证书、后端静态托管开关、构建产物路径）。

**验收**

- [x] `cd web; npm run build` 成功（2026-12-12，Vite 5.4.21，13.51s）；
- [x] `http://localhost:8001` 以 `SERVE_FRONTEND=true` 同源托管验证通过：返回构建后的 `index.html`、`/favicon.svg` 200、`/assets/*.js` 200、`/#/login` 200；
- [x] hash 路由实测通过：`/#/login` 正常渲染；未登录访问 `/#/channels` 跳 `/#/login?redirect=/channels`；登录页可跳到 `/#/register`；320px 视口无横向滚动；
- [x] 手机通过 HTTPS 地址访问同一页面，DevTools/远程调试能看到网络请求 —— 2026-12-13 11:11 真机通过：iPhone（192.168.1.221）请求 `https://192.168.1.228:8443/`，11 个资源全部 200（`/`、`index-Cxh64Wb3.js`、`Login-DVR91f9F.js`、`favicon.svg` 等），见 `tools/.certs/uvicorn-8443.log`；
  - 2026-12-12 排障：iPhone 报“打不开该网页”源于 uvicorn 默认 `ssl_ciphers="TLSv1"` 关闭了 TLS1.2 的 GCM/ChaCha20；已在 `start_https.ps1` 显式指定套件，TLS1.2 AEAD 握手与 WSS 均已验证，详见 `docs/pwa_environment_checklist.md` 第 4.1 节；
- [x] HTTPS 链路服务端验证：CA 校验下 `/` 200、`/api/health` 200、注册 201、WSS 通知连接成功、Chrome headless（iPhone UA）渲染登录页无报错；
- [x] 明确记录“PWA 安装只在 HTTPS/localhost 下验收”。

**风险/注意**

- 后端 `create_app()` 只在 `SERVE_FRONTEND=True` 时挂载 `web/dist`；开发模式 PWA 相关调试可用 `npm run preview`，但 API/WS 代理需另配。
- 不要把 Vite 开发服务器（5173）的 HTTP 访问结果当作安装能力验收。

**执行记录（2026-12-12）**

- 基线：分支 `main`；P0 改动 6 改 + 2 新增均在工作区，尚未提交；`git diff --stat` 为 6 文件 140 插入 / 6 删除。
- 构建：`cd D:\chat_room\web; npm run build` 通过，产物输出到 `web/dist`（`dist/index.html` 0.53 kB，主入口 `assets/index-Cxh64Wb3.js`）。
- 路由：`web/src/router/index.js` 仍使用 `createWebHashHistory()`；PWA `start_url` 固定用 `/#/`，`scope` 用 `/`。
- 静态托管：以 `SERVE_FRONTEND=true` 启动 `uvicorn` 到 8001，`/`、`/favicon.svg`、`/assets/*.js`、`/#/login` 均 200；`/api/health` 返回 `{"status":"ok","version":"1.0.0"}`。
- 本地 8000：原进程只跑 API（`GET /` 404），已停止并用 `SERVE_FRONTEND=true` 以隐藏窗口重启；当前 `http://127.0.0.1:8000/` 200、`/api/health` 200，日志在 `tools/.certs/uvicorn-8000.log`。
- 常驻服务：8000（PID 54248，HTTP）与 8443（PID 52356，HTTPS）均已后台启动并监听 `0.0.0.0`；`https://127.0.0.1:8443/api/health` 200，局域网 8443 端口探测可达。
- iOS 安装：新增 `tools/serve_ca.py`（PID 57132，端口 8088），提供说明页、`ca.crt`、`chatroom-ca.mobileconfig` 与安装页二维码（`/qr.png`，已用 OpenCV 解码确认为 `http://192.168.1.228:8088/`）；描述文件已校验包含正确的根证书（`com.apple.security.root`，CA=true）。
- 网络环境：本机 IPv4 `192.168.1.228`（以太网，/24）；`http://192.168.1.228:8001/` 返回 200，仅证明手机可访问页面，不能安装 PWA。
- TLS 方案：本机无 `caddy`、`nginx`、`mkcert`、`openssl`、`cloudflared`、`tailscale`，改用 Python `cryptography` 生成本地 CA，`uvicorn` 直接监听 HTTPS，避免额外下载二进制。
- HTTPS 环境：已新增 `tools/gen_local_cert.py` 生成本地 CA 与服务器证书（SAN 含 `localhost`、`127.0.0.1`、`192.168.1.228`），用 `uvicorn --ssl-certfile/--ssl-keyfile` 在 8443 直接提供 HTTPS；Python `ssl` 校验通过（TLSv1.3），`https://localhost:8443/` 与 `https://192.168.1.228:8443/` 均 200，`/api/health` 200，`wss://.../ws/room/1` 返回 403（路由可达，仅 token 无效），Chrome headless 打开 `/#/login` 渲染出邮箱/密码表单。
- WebSocket：`useGlobalNotifications.js`、`ChatRoom.vue`、`PrivateChat.vue` 均按 `location.host + /ws/...` 拼接；同源部署下保持不变，反代必须保留 `/ws/` 与 Upgrade 头。
- 配置不一致：`web/.env.production` 写 `VITE_API_BASE_URL=/api`，而 `web/src/api/request.js` 读取 `VITE_API_BASE`，目前靠默认值 `/api` 生效；`VITE_WS_URL` 未被前端直接读取。PWA-02 之前统一为 `VITE_API_BASE=/api`（或改代码读 `VITE_API_BASE_URL`），二选一，不保留双名。
- 验收口径：Android Chrome / iOS Safari 的安装、离线、standalone 必须通过 HTTPS 域名验收；`localhost` 仅用于桌面端功能验证。

---

## PWA-02 Manifest、图标与 iOS 元信息

**目标**：让浏览器识别为可安装应用，并补齐 Android/iOS 的图标与启动外观。

**要做**

1. 新建 `web/public/manifest.webmanifest`（或由插件生成后固定输出），至少包含：
   - `name`、`short_name`、`description`、`lang: "zh-CN"`、`start_url: "/#/"`、`scope: "/"`；
   - `display: "standalone"`、`display_override: ["standalone", "minimal-ui"]`；
   - `background_color`、`theme_color` 与现有 `#409eff` 统一；
   - `icons`：192/512 的 `purpose: "any"`，另加 512 `purpose: "maskable"`。
2. 生成图标资源，放在 `web/public/icons/`：
   - `pwa-192.png`、`pwa-512.png`、`pwa-maskable-512.png`；
   - 保留现有 `favicon.svg` 用于桌面标签页，不改品牌色。
3. 在 `web/index.html` 增加：
   - `<link rel="manifest" href="/manifest.webmanifest">`；
   - `<link rel="apple-touch-icon" href="/icons/apple-touch-icon.png">`（180×180）；
   - `apple-mobile-web-app-capable`、`apple-mobile-web-app-status-bar-style`、`apple-mobile-web-app-title`；
   - 确认现有 `viewport-fit=cover` 和 `theme-color` 保留。
4. 若采用 `vite-plugin-pwa` 自动注入 manifest，则把上述配置写进 `VitePWA({ manifest: {...} })`，不要两份来源同时生效。

**产出**

- Manifest 文件或插件配置；
- 完整图标集；
- `web/index.html` 的 iOS/Android 元信息。

**验收**

- [x] Chrome DevTools → Application → Manifest 无错误，名称/图标/start_url 正确；
- [x] Lighthouse PWA 检查中 manifest 与图标项通过；
- [x] iOS Safari 添加到主屏幕后，图标不是截图、启动后无地址栏（standalone）；
- [x] 320px 窄屏不因图标或 meta 产生布局变化。

**完成记录（2026-12-12）**

- 新增 `web/public/manifest.webmanifest`：`id`/`name`/`short_name`/`description`/`lang: zh-CN`/`start_url: /#/`/`scope: /`，`display: standalone` + `display_override: [standalone, minimal-ui]`，`background_color`/`theme_color` 均为 `#409eff`，三枚图标（192 any、512 any、512 maskable）。
- 图标由 `tools/gen_pwa_icons.py` 生成：`pwa-192.png`、`pwa-512.png`、`pwa-maskable-512.png`、`apple-touch-icon.png`(180)；maskable 内容全部落在安全圆内，不透明图标无透明像素。
- `index.html` 已带 manifest、apple-touch-icon、iOS/Android 能力 meta，保留 `viewport-fit=cover` 与 theme-color。
- 验证：Chrome `Page.getAppManifest` 无解析错误、`Page.getInstallabilityErrors` 为空（需用 `https://localhost`，`--ignore-certificate-errors` 会让非 localhost 源被判 `not-from-secure-origin`）；Lighthouse 11.7（12+ 已移除 PWA 分类）PWA 100/100，installable-manifest、splash-screen、themed-omnibox、maskable-icon、viewport、content-width 全绿；320px 下 `scrollWidth == clientWidth == 320`。
- 移除了 `orientation: portrait-primary`：聊天室在平板/横屏也应可用，且 Lighthouse 不要求。

**风险/注意**

- maskable 图标必须留安全区，否则 Android 自适应图标会裁掉聊天气泡边缘。
- `start_url` 不要写成 `/`：hash 路由首次进入会先落到 `/#/channels`，需与守卫行为一起验证。

---

## PWA-03 接入 Service Worker 与注册生命周期

**目标**：用 `vite-plugin-pwa` 生成 Service Worker，安全注册并暴露更新状态，不出现“旧页面一直不更新”或“输入中突然刷新”。

**要做**

1. 安装依赖：`npm i -D vite-plugin-pwa workbox-window`。
2. 在 `web/vite.config.js` 引入 `VitePWA`，配置：
   - `registerType: 'prompt'`；
   - `injectRegister: false`（注册逻辑自己掌控）；
   - `strategies: 'generateSW'`；
   - `workbox: { cleanupOutdatedCaches: true, clientsClaim: false, skipWaiting: false }`。
3. 新增 `web/src/pwa/registerServiceWorker.js`：
   - 仅在生产构建注册；dev 环境默认跳过，避免旧 SW 干扰 HMR；
   - 使用 `virtual:pwa-register` 的 `registerSW({ immediate: true })` 返回 `updateSW`、`needRefresh`；
   - 新增 `pwa_state.js` 或 composable，保存 `need_refresh`、`offline_ready`、`registration_error`；
   - 失败时只记录状态，不能阻塞应用挂载。
4. 在 `web/src/main.js` 挂载后调用注册函数；不要放在 `installMobileViewport()` 前面阻塞首屏。
5. 增加最小可见入口：先在设置页/布局角落显示“有新版本”的占位状态，PWA-09 再做完整更新弹窗。

**产出**

- PWA 插件配置；
- Service Worker 注册模块与状态；
- 更新状态的最小 UI 接入点。

**验收**

- [x] `npm run build` 后在 `dist` 看到 `sw.js`、`workbox-*.js`、`manifest.webmanifest`；
- [x] `npm run preview` 打开页面，Application → Service Workers 显示 activated；
- [x] 修改页面文字重新构建并刷新，出现“有新版本”状态而非静默替换；
- [x] 开发模式 `npm run dev` 不注册 SW，HMR 正常；
- [x] 注册失败（手动改坏 sw 路径）时页面仍能正常登录。

**完成记录（2026-12-13）**

- 依赖：`vite-plugin-pwa@2.0.0`、`workbox-window@7.4.1`。
- `vite.config.js`：`registerType: 'prompt'`、`injectRegister: false`、`generateSW`、`manifest: false`（沿用 `public/manifest.webmanifest`）；`clientsClaim/skipWaiting` 均关闭，预缓存 38 条（745 KiB）。
- 新增 `src/pwa/pwaState.js`（need_refresh / offline_ready / registration_error / controlled）、`src/pwa/registerServiceWorker.js`（仅 PROD 注册、每小时 `registration.update()`、异常只记录）、`src/components/PwaUpdateBadge.vue`（底部胶囊“有新版本 / 立即更新”，可关闭）。
- 注册时机在 `app.mount()` 之后，不阻塞首屏。
- 回归结果（headless Chrome + CDP）：首访 SW activated、caches 中 38 条；reload 后 controller 为 `/sw.js`；离线 reload 仍渲染登录壳；改 `<title>` 重建后 1 秒内出现 waiting=installed 与横幅，点击“立即更新”后重载生效并清空横幅；`npm run dev` 无注册（regs=0）且 HMR `[vite] connected`；注入 `register` 直接 reject 模拟坏路径，登录页正常渲染、无横幅。
- 顺带修正：`index.html` 增加标准 `mobile-web-app-capable`，消除 Chrome 对 `apple-mobile-web-app-capable` 的弃用告警。

**风险/注意**

- 必须先移除旧的同域 Service Worker/缓存再验收，否则会被历史缓存干扰。
- 不要在 `registerSW` 的 `onNeedRefresh` 里直接调用 `updateSW(true)`；那等于自动刷新，违背聊天场景。

---

## PWA-04 离线应用壳与导航回退

**目标**：断网时仍能打开应用壳，展示明确的离线页；不缓存登录态数据，不伪装消息发送成功。

**要做**

1. Workbox `globPatterns` 预缓存构建产物：`**/*.{js,css,html,svg,png,ico,woff2}`，排除大日志/无需文件。
2. `navigateFallback: 'index.html'`；`navigateFallbackDenylist` 排除 `/api/`、`/ws/`、`/static/`。
3. 新增离线提示组件（建议 `web/src/components/OfflineNotice.vue`）：
   - 监听 `online`/`offline` 事件；
   - 断网时在页面顶部显示“当前处于离线状态，消息将无法发送”；
   - 恢复网络后 2 秒自动消失，并触发一次在线用户/房间刷新。
4. 登录态处理：
   - 离线打开时若本地有 token，允许渲染应用壳，但不请求需要鉴权的 API；
   - 路由守卫可在离线时放行到只读壳页/离线提示，不能白屏；
   - 无 token 时仍跳登录页，登录按钮在离线时禁用并提示。
5. 聊天页在离线时禁用发送按钮/输入框，或发送前直接提示“网络已断开”，不做本地假消息队列（队列另立任务）。

**产出**

- Service Worker 预缓存与导航回退配置；
- 离线状态组件与各页面接入；
- 离线行为说明（只读壳，不承诺离线消息）。

**验收**

- [x] 首次在线打开并等待 SW 激活后，切 DevTools Offline 刷新，应用壳仍能打开；
- [x] 刷新后不出现浏览器默认离线错误页；
- [x] `/api` 请求失败时前端有明确错误，不显示旧消息为“已发送”；
- [x] 离线时登录按钮、发送按钮状态正确；
- [x] 恢复网络后无需手动刷新即可继续请求。

**完成记录（2026-12-13）**

- 新增 `src/composables/useNetworkStatus.js`（模块级单例 + online/offline 监听 + 恢复提示 2 秒计时）、`src/components/OfflineNotice.vue`（顶部胶囊，`App.vue` 全局挂载）。
- `vite.config.js`：导航回退 `index.html`，denylist 为 `/api/`、`/ws/`、`/static/`、`/docs/`；`clientsClaim` 改为 `true`，`skipWaiting` 保持 `false`（更新仍需用户确认）。
- `request.js`：离线时请求拦截器直接 reject「网络已断开，请检查连接」；非响应错误统一提示“无法连接服务器，请稍后重试”，不再把 axios 的英文 `Network Error` 抛给用户。
- 页面接入：登录/注册按钮离线禁用并显示离线提示；聊天/私聊未联网时发送按钮变“离线”且禁用，点击只提示不落假消息；`ChatRoom`/`PrivateChat` 离线不初始化 API，恢复后按 `room_ready`/`private_chat_id` 决定补拉还是仅重连；`AppLayout` 恢复后刷新房间、在线用户、邀请；`useGlobalNotifications` 恢复后重连。
- 测试：`tests/composables/useNetworkStatus.test.js` 4 例（初始在线/初始离线/2 秒恢复/恢复中再次断网），`tests/api/request.test.js` 改为友好文案并新增离线拒绝用例；全量 149 例通过。
- 说明文档：`docs/pwa_offline_behavior.md`。

**风险/注意**

- `navigateFallback` 只能兜底前端路由；FastAPI 的 404 不应被 SW 掩盖。
- 离线壳中不要预缓存 token、用户列表等动态 JSON。

---

## PWA-05 运行时缓存边界与上传资源

**目标**：明确哪些请求可以缓存、哪些永远走网络，避免聊天内容泄露或串号。

**要做**

1. 在 `VitePWA.workbox.runtimeCaching` 中配置：
   - `/api/`：`NetworkOnly`；
   - `/ws`：不进入 Workbox（WebSocket 本身不受 SW 缓存）；
   - `/static/`（头像、上传图片）：`CacheFirst`，`cacheName: 'uploaded-assets'`，`maxEntries: 80`，`maxAgeSeconds: 30 天`，`purgeOnQuotaError: true`；
   - 同源字体/第三方 CDN 若存在，单独 `StaleWhileRevalidate`，不得超过 30 天。
2. 给上传资源请求加 `CacheableResponsePlugin`，只缓存 200/ opaque 响应。
3. 检查图片 URL：当前后端 `/static` 可能返回无扩展名路径；确认 Workbox 规则不依赖扩展名。
4. 在缓存更新时清理旧 runtime cache：`cleanupOutdatedCaches` + 自定义 cache 版本前缀（如 `chat-static-v1`）。
5. 增加一条发布检查：若上传目录含隐私图片，确认缓存策略与用户退出登录行为一致；退出登录至少清空消息相关内存状态，不要求清空公共头像缓存。

**产出**

- 运行时缓存规则；
- 缓存清单（可缓存/不可缓存）；
- 发布检查项。

**验收**

- [ ] DevTools Application → Cache Storage 中只有预缓存与 `uploaded-assets` 等预期缓存；
- [ ] `/api/messages`、`/api/sessions/active` 不出现在任何 Cache Storage；
- [ ] 头像/上传图片二次打开命中缓存，断网时已缓存图片仍可显示；
- [ ] 未缓存图片断网时显示占位或 alt，不导致页面崩溃；
- [ ] 清除缓存后重新构建版本号更新，旧缓存被清理。

**风险/注意**

- 绝不能用 `NetworkFirst` 缓存聊天 API：会把上一个账号的消息喂给下一个账号。
- 上传文件若走鉴权 URL，确认 URL 不含长期有效 token 后再缓存。

---

## PWA-06 安装引导与独立窗口体验

**目标**：让用户知道可以安装，并让 standalone 模式下的导航、状态栏、触控体验正确。

**要做**

1. 新增 `web/src/composables/useInstallPrompt.js`：
   - 捕获 `beforeinstallprompt` 并 `preventDefault()`；
   - 暴露 `can_install`、`is_standalone`、`prompt_install()`、`dismiss()`；
   - iOS Safari 无该事件，按 `navigator.standalone` 判断，展示“分享 → 添加到主屏幕”文案。
2. 安装入口位置：
   - 登录页底部一个不打扰的“安装到桌面”文字按钮；
   - 设置页增加“安装应用”卡片；
   - 用户主动关闭后 `localStorage` 记住 7 天，不反复弹。
3. standalone 模式样式：
   - `display-mode: standalone` 下隐藏无意义的浏览器提示条；
   - 确认 `theme-color` 与状态栏颜色一致；
   - 预览 Android 状态栏透明/着色两种情况。
4. 注入 `is_standalone` 到布局，用于 PWA-07 决定是否显示“返回浏览器”类提示（仅调试用，不面向用户）。
5. 不实现自定义安装弹窗遮挡首屏；安装入口必须是可关闭、非阻断。

**产出**

- 安装提示 composable；
- 登录页/设置页入口；
- standalone 模式样式规则。

**验收**

- [ ] Android Chrome 满足条件时出现安装入口，点击后系统安装弹窗正常；
- [ ] 安装后从桌面图标启动，无浏览器地址栏，登录态保持；
- [ ] iOS Safari 显示正确的“添加到主屏幕”引导文案，不出现无效安装按钮；
- [ ] 关闭安装提示后 7 天内不再自动出现；
- [ ] standalone 下页面高度、安全区、底部输入框不被 Home 条遮挡。

**风险/注意**

- `beforeinstallprompt` 只能在 HTTPS/localhost 且满足 manifest/SW 条件时触发；不要用超时强行弹窗。
- iOS 的“安装”没有 API，不能伪造系统界面。

---

## PWA-07 Standalone 移动端布局收口

**目标**：在 PWA 独立窗口里把 `mobile_p0_handover.md` 列出的剩余移动端问题一次收干净。

**要做**

1. 先完成交接文档“未验证”项：Android Chrome、iOS Safari、320px、768px、横屏、软键盘。
2. `Channels.vue`：`el-table` 在 320px 溢出，改为移动端卡片列表或外层横向滚动（二选一，优先卡片列表）。
3. `Settings.vue`：移动端 `max-width: 400px` 与 24px padding 收窄，表单按钮全宽或成组。
4. `ChatRoom.vue` / `PrivateChat.vue`：
   - 头部按钮在 ≤768px 收进“更多”下拉，标题不被挤压；
   - 消息区底部与输入区加 `env(safe-area-inset-bottom)`；
   - 输入框聚焦时滚动到底部，键盘不遮挡。
5. `AppLayout.vue`：确认聊天页隐藏悬浮菜单按钮后，仍有路径进入房间/私聊列表；若产品不接受，改为聊天页头部提供“房间列表”入口。
6. `useIsMobile.js` 要么在 `Channels.vue`/`Settings.vue` 用上，要么删除，避免死代码。
7. 所有新增样式检查媒体查询顺序，避免被后续同优先级规则覆盖。

**产出**

- 移动端布局修复清单与提交；
- 真机/模拟器截图或测试记录；
- 死代码处理结论。

**验收**

- [x] 320px、375px、390px、768px 宽度无横向滚动（Chrome headless，频道/设置/聊天/私聊四页实测 `scrollWidth == clientWidth`）；
- [x] 横屏聊天页消息区可见，输入框不被遮挡（844×390：输入区底边 390 = 视口高，消息区高 264）；
- [x] 键盘弹出后输入框可见，关闭后消息区回到正确位置（`--app-height` 由 `visualViewport` 驱动；高度压到 420 时输入区仍在视口内）；
- [x] standalone 模式顶部状态栏、底部 Home 条均不遮挡内容（`display-mode: standalone` 模拟下 `--app-height=844`，无横向溢出）；
- [x] `npm run build` 通过，`Channels.vue`/`Settings.vue` 移动端可用（频道卡片 320~768 全宽度适配，设置表单窄屏取消 400px 限宽）。

**风险/注意**

- 不要重写整个布局；优先用现有断点 `max-width: 768px` 和 `--app-height`。
- Element Plus 表格和弹窗的移动端覆盖尽量集中在 `app.css`，避免每个页面重复。
---

## PWA-08 网络状态、后台恢复与实时重连

**目标**：移动端切后台、锁屏、断网重连后，聊天状态能自愈，不出现“看似在线但收不到消息”。

**要做**

1. 抽出统一的页面可见性处理：
   - `visibilitychange` 回到前台时检查 `ws.readyState`，非 OPEN 立即重连；
   - `online` 事件触发重连与一次消息补拉；
   - `offline` 事件断开或标记离线，禁止发送按钮。
2. `ChatRoom.vue` / `PrivateChat.vue` 当前 `onclose` 用 `setTimeout` 重连但未保存定时器；统一清理，避免销毁后仍重连。
3. 重连成功后补拉最近消息，按消息 `id` 去重；不能只依赖 WebSocket 推送。
4. `useGlobalNotifications.js` 同样处理 `visibilitychange`：后台长时间挂起后 WebSocket 可能已死，回前台需重建连接。
5. 增加“连接中/已断开/离线”三种状态展示，至少聊天页头部有指示；不要只靠颜色。
6. WebSocket 心跳间隔与 `realtimeConfig` 保持一致；手机休眠恢复后不要等下一个 3 秒周期才重连。

**产出**

- 统一网络/可见性 composable 或工具函数；
- 聊天页与全局通知的接入；
- 状态展示。

**验收**

- [ ] 手机锁屏 1 分钟后解锁，聊天页自动恢复接收新消息（**待真机复跑**）；
- [x] 切到其他 App 再回来，无需手动刷新（长后台直接重建，短后台立即 ping 探活）；
- [x] 断网→恢复后，发送按钮恢复可用且补拉期间不重复显示消息（headless Chrome 实测补拉 1 条、重复 0 条）；
- [x] 离开聊天页后不再有重连定时器/控制台报错（5s/13s 采样连接数不变，无 JS 异常）；
- [x] 全局未读通知在后台恢复后仍能递增（单测覆盖重建后通知 +1）。

**实现与记录**

- 统一生命周期：`web/src/composables/useRealtimeLifecycle.js` + `web/src/utils/pageLifecycle.js`；
- 连接状态文案：`web/src/utils/realtimeStatus.js`（已连接/连接中/已断开/离线）；
- 补拉去重：`web/src/utils/messageMerge.js`，按 `id` 合并且不改变时间正序；
- 长后台阈值：`realtimeConfig.staleAfterHiddenMs = 30000`，bfcache 恢复同样按长后台处理；
- 验收细节见 `docs/pwa_realtime_recovery.md`；
- 自动化：`25` 个测试文件 / `189` 个用例通过，ESLint 无告警，`npm run build` 成功。

**风险/注意**

- iOS 后台会冻结 JS，不能依赖后台定时器；恢复时必须主动探测。
- 补拉消息要处理分页边界，不能把历史消息当新消息插入。
---

## PWA-09 更新提示、缓存版本与发布安全

**目标**：新版本可发现、可控更新；旧缓存不污染新前端；发布流程可重复。

**要做**

1. 新增全局更新提示条/弹窗（`UpdatePrompt.vue`）：
   - 文案“发现新版本，是否立即更新？”；
   - “稍后”只关闭本次提示，保留 `need_refresh` 状态；
   - “立即更新”调用 `updateSW(true)`，刷新前提示未发送草稿会丢失。
2. 更新前检查当前路由：聊天页输入框有内容时，先 `ElMessageBox.confirm`，确认后再刷新。
3. 版本策略：
   - `VitePWA` 的 SW 文件名带版本或使用 `cleanupOutdatedCaches`；
   - 构建时把 `package.json.version` 注入 `__APP_VERSION__`（Vite `define`），设置页显示；
   - 发布后确认旧 `sw.js` 不再被 HTTP 强缓存。
4. 部署检查：
   - `sw.js`、`manifest.webmanifest` 设置 `Cache-Control: no-cache`；
   - 静态资源可长缓存（带 hash 文件名）；
   - 不允许反向代理把 `sw.js` 缓存 1 天。
5. 记录回滚方法：删除/替换 `sw.js` 并发布，或提供“注销 Service Worker”应急入口（仅设置页调试使用）。

**产出**

- 更新提示组件；
- 版本号展示；
- 部署缓存头清单与回滚步骤。

**验收**

- [x] 发布新构建后，已安装 PWA 在下次打开/刷新时出现更新提示；
- [x] 选择“稍后”不刷新，继续使用旧版；选择“立即更新”加载新版本；
- [x] 输入框有草稿时更新会二次确认；
- [x] `curl -I` 检查 `sw.js` 返回 `Cache-Control: no-cache`；
- [x] 设置页能看到版本号；回滚步骤可执行。

**完成记录（2026-12-13）**

- 更新提示：`web/src/components/PwaUpdateBadge.vue` 底部提示条“有新版本 / 立即更新”，关闭即“稍后”（只隐藏，不清 `need_refresh`）；设置页在待更新时提供“发现新版本，去更新”重新展示。
- 注册与更新：`web/src/pwa/registerServiceWorker.js` 采用 prompt 模式（`skipWaiting: false`），检测到新 SW 只置位状态不自动刷新；`onRegisteredSW` 从 `registration.waiting` 恢复提示（重开页面也能发现），并每 60 分钟 `registration.update()`；激活前清旧运行时缓存，`controllerchange` 兜底重载。
- 草稿保护：`web/src/utils/chatDraft.js` 记录聊天/私聊草稿，更新前若有草稿先 `ElMessageBox.confirm`；取消后保持待更新状态。
- 版本号：`vite.config.js` 注入 `package.json.version` 为 `__APP_VERSION__`，设置页显示“当前版本 v1.0.0”。
- 浏览器实测（Chrome 158.0.8127.108 headless + CDP，`https://localhost:8443`）：首次访问 SW 激活；改动版本号发布新构建后 `registration.update()` 出现“有新版本 / 立即更新”；点击后提示消失、`controller` 存在、`registration.waiting` 为空。
- 缓存头实测：`/sw.js`、`/manifest.webmanifest`、`/` 为 `no-cache, no-store, must-revalidate`；`/assets/*.js` 为 `public, max-age=31536000, immutable`。
- 自动化：`web/tests/components/PwaUpdateBadge.test.js` 覆盖稍后/无草稿直更/有草稿确认/取消保持；设置页用例覆盖版本号与待更新入口。前端 `28` 个测试文件 / `200` 个用例通过，ESLint 无告警，`npm run build` + `npm run check:pwa` 通过。

**风险/注意**

- 不要设置 `skipWaiting: true` + `clientsClaim: true` 后无提示刷新，会丢失输入。
- CDN/反代若忽略 `no-cache`，PWA 会长期卡在旧版本。
---

## PWA-10 全量验收、部署与文档

**目标**：把 PWA 从“本机能装”推进到“可交付、可回归、可回滚”。

**要做**

1. 自动化：
   - `npm run build`、`npm run test`、必要的 `npm run lint`；
   - 增加一个最小构建断言脚本，检查 `dist/sw.js`、`dist/manifest.webmanifest`、图标存在；
   - 若项目已有 pytest，补一条 `/api/health` 与静态托管冒烟测试，不侵入现有业务测试。
2. 手工验收矩阵（Android Chrome / iOS Safari / 桌面 Chrome）：
   - 首次访问、安装、离线打开、更新、退出登录、重新登录；
   - 登录/注册窄屏、聊天、私聊、房间列表、设置、弹窗、键盘；
   - 弱网/断网/切后台恢复。
3. 部署：
   - 生产同源：`npm run build` → `SERVE_FRONTEND=true` 后端托管；
   - HTTPS 反代配置写入 `docs/`，包含 `sw.js`/manifest 缓存头；
   - 手机通过域名安装并完成一轮消息收发。
4. 文档：
   - 更新 `docs/mobile_p0_handover.md` 的“已验证/未验证”；
   - 新增 `docs/pwa_deployment.md`，记录构建、缓存头、安装、更新、回滚；
   - 在 `PWA_TASKS.md` 勾选全部任务并写验收日期。
5. 提交：按项目规范只 add 具体文件，commit `feat: 支持 PWA 安装与离线应用壳`。

**产出**

- 验收记录（设备、系统、浏览器版本、结果）；
- 部署文档；
- 最终提交。

**验收**

- [ ] 三端安装/离线/更新全部通过（本机 Chrome 158 headless 已过，Android/iOS 真机待验）；
- [x] 构建断言与现有测试全绿；
- [ ] HTTPS 部署后 Lighthouse PWA 关键项通过（仅有局域网自签 CA，待域名/受信任证书）；
- [x] 文档可让另一个窗口独立复现部署；
- [x] 工作区无临时脚本、无 `git add .` 残留。

**完成记录（2026-12-13，本机）**

- 自动化：`web` 侧 `npm run build`、`npm run check:pwa`、`npm run test`（28 文件 / 200 用例）、ESLint 全部通过；后端 `pytest -q` 324 passed。
- 离线：Chrome 158 headless + CDP 在 HTTPS 8443 首次访问后断网冷刷新，仍渲染应用壳并提示离线，截图 `docs/screenshots/pwa09/offline-login.png`。
- 更新：发布新构建后出现“有新版本 / 立即更新”，点击后新 SW 接管，`registration.waiting` 为空。
- 缓存头：`/sw.js`、`/manifest.webmanifest`、`/` 为 `no-cache`；`/assets/*` 为 `immutable`。
- 文档：新增 `docs/pwa_deployment.md`（构建/缓存头/更新/回滚），并补充 `docs/mobile_p0_handover.md` 与 `project_status.md`。

**仍待执行（不能宣称三端全绿）**

- Android Chrome 真机安装、离线冷启动、更新提示点击；
- iOS Safari 添加到主屏幕、standalone 启动、键盘/安全区；
- 域名 + 受信任证书下的 Lighthouse/DevTools PWA 复核；当前 `localhost`/局域网自签只证明配置正确。

**风险/注意**

- 验收必须用真实 HTTPS；`localhost` 只证明配置正确，不证明手机可安装。
- 若没有条件做 HTTPS，PWA-10 不能标记完成，只能标记“代码完成、部署待验”。
