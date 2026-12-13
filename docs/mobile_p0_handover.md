# 移动端 P0 适配交接文档

> 生成时间：2026-12-12（Asia/Shanghai）；2026-12-13 更新 PWA-07 收口结果
> 承接窗口：新开 Codex 窗口，从本文件 + `git diff` 继续
> 当前分支：`main`，改动**尚未提交**

## 一、这轮做了什么

目标是先解决手机浏览器访问 Web 版聊天室的 P0 问题：页面高度跳动、软键盘遮挡输入框、移动端侧边栏交互、登录/注册页窄屏溢出、Element Plus 弹窗溢出、安全区适配。

`npm run build` 已通过（Vite 构建成功）。**尚未在真机 / 手机模拟器上验证**，这是下一步第一优先级。

## 二、改动文件清单（6 改 + 2 新增）

| 文件 | 改动 |
|------|------|
| `web/index.html` | viewport 增加 `viewport-fit=cover`；新增 `theme-color` |
| `web/src/main.js` | 引入并调用 `installMobileViewport()` |
| `web/src/utils/mobileViewport.js` | **新增**：监听 `visualViewport` / resize / orientationchange，把真实可视高度写入 CSS 变量 `--app-height` |
| `web/src/styles/app.css` | 全局高度改用 `var(--app-height, 100dvh)`；移动端输入框字号 16px 防 iOS 自动放大；弹窗/消息框/下拉宽度限制；安全区内边距 |
| `web/src/components/AppLayout.vue` | 高度变量化、侧边栏移动端宽度/安全区/触控尺寸、进入聊天后自动收起侧边栏、聊天页隐藏悬浮菜单按钮、resize 监听改为可卸载 |
| `web/src/views/Login.vue` | 移动端登录页 padding、卡片宽度、标题字号 |
| `web/src/views/Register.vue` | 移动端注册页 padding、可滚动、卡片宽度、标题字号 |
| `web/src/composables/useIsMobile.js` | **新增**：响应式 `is_mobile` composable；已在 `Channels.vue` 用于移动端卡片列表 |

查看完整差异：`cd D:\chat_room; git diff`（新增文件用 `git status` 查看）。

## 三、关键实现细节（别改错）

### 1. 高度变量

- `mobileViewport.js` 用 `window.visualViewport.height` 计算高度，写入 `document.documentElement.style['--app-height']`。
- `app.css`、`AppLayout.vue` 中所有高度写法均为**两行 fallback**：
  ```css
  height: 100vh;
  height: var(--app-height, 100dvh);
  ```
  **顺序不能反**：旧浏览器不认 `var()` 时保留 `100vh`；顺序反了会导致矮屏设备显示不全。
- 变量缺失时回退 `100dvh`，`100dvh` 不支持的浏览器回退上一行 `100vh`。

### 2. 侧边栏行为

- 断点统一为 `max-width: 768px`。
- 点用户/聊天室进入会话后调用 `closeSidebarOnMobile()`，移动端自动收起侧边栏。
- 聊天页（`/chat/*`、`/private/*`）在移动端**不显示左上角悬浮 ☰**，避免盖住聊天标题；聊天页有「返回」按钮回 `/`，回到首页后菜单按钮恢复。
- `resize` 监听改为命名函数 `handleResize`，`onUnmounted` 中 `removeEventListener`，修掉原来的泄漏。

### 3. 安全区与键盘

- `viewport-fit=cover` + `env(safe-area-inset-*)` 适配刘海/底部 Home 条。
- `input/textarea/select` 在移动端字号 16px，避免 iOS 聚焦时自动 zoom。
- 弹窗统一 `width: min(92vw, 420px)`、`max-height: calc(100dvh - 32px)`、body 可滚动。

## 四、已验证 / 未验证

已验证：

- `cd D:\chat_room\web; npm run build` → 成功（最后验证时间 2026-12-12）。
- `AppLayout.vue` 中媒体查询的 `.app-sidebar .sidebar-header` 优先级已修正，避免被后面的 `.sidebar-header { height: 56px }` 覆盖。

PWA-07 已补验（2026-12-13，Chrome headless + 390/320 移动视口）：320/375/390/768 频道页无横向滚动；聊天页 320px 头部仅保留「返回 + 标题 + 更多」，菜单右缘 308<320；点外部、Esc 均关闭，点「更多」自身不误关；点输入框滚到底；844×390 横屏输入区底边=视口高 390。真机 iOS/Android 仍待手动过一遍。

PWA-09 已补验（2026-12-13，Chrome 158 headless + CDP，HTTPS 8443）：发布新构建后出现“有新版本 / 立即更新”，点击后新 SW 接管；版本号、`/sw.js` 的 `no-cache` 缓存头均已核对。详见 `docs/pwa_deployment.md`。

未验证：

1. Android Chrome / iOS Safari 真机或 DevTools 移动模拟。
2. 键盘弹出时：登录页、注册页、聊天输入框是否仍被遮挡；iOS 上 `visualViewport` 滚动时是否需要把页面 `scrollTop` 跟随（当前只改高度，未处理 `visualViewport.offsetTop`）。
3. 横屏、窄屏 320px、平板 768px 边界。
4. 聊天页隐藏 ☰ 后，移动端如何在聊天页打开侧边栏——当前设计是「返回首页再开」，需确认产品是否接受。

## 五、本地运行 & 手机访问

```powershell
# 后端（监听 0.0.0.0 才能被手机访问）
cd D:\chat_room\backend
python -m uvicorn app:create_app --factory --host 0.0.0.0 --port 8000

# 前端开发服务器（vite.config.js 已 host: true）
cd D:\chat_room\web
npm run dev
```

手机与电脑同一局域网，访问 `http://<电脑局域网IP>:5173`。开发模式下 `/api`、`/ws` 由 Vite 代理到 `localhost:8000`，手机无需改 `.env.development`。

生产同源部署：

```powershell
cd D:\chat_room\web; npm run build
$env:SERVE_FRONTEND = "true"
cd D:\chat_room\backend; python -m uvicorn app:create_app --factory --host 0.0.0.0 --port 8000
```

`backend/app/__init__.py` 只在 `SERVE_FRONTEND=True` 时挂载 `web/dist`；`web/dist` 已被 `.gitignore` 忽略。

## 六、下一窗口建议顺序

1. 先跑 `git status` + `git diff` 复核这 8 个文件，确认没有丢改动。
2. 真机/模拟器过一遍 P0 清单（登录、注册、侧边栏、聊天、键盘、弹窗）。
3. 剩余移动端问题已处理（2026-12-13）：
   - `Channels.vue` ≤768px 改为卡片列表，320~768 无横向滚动。
   - `Settings.vue` 窄屏取消表单 400px 限宽，页面 padding 收到 16/12，表单按钮全宽。
   - `ChatRoom.vue` / `PrivateChat.vue` 头部按钮收进「更多」下拉，320px 下菜单右缘 308px；消息区与输入区补底部安全区 padding。
   - 两个聊天页输入框点击/聚焦都会滚到底部；`mobileViewport.js` 已接入并由单测覆盖。
4. `useIsMobile.js` 已在 `Channels.vue` 使用，保留。
5. 全部验证后按项目规范提交（`main` 分支，禁止 `git add .`）：
   ```powershell
   git add web/index.html web/src/main.js web/src/styles/app.css `
     web/src/components/AppLayout.vue web/src/views/Login.vue `
     web/src/views/Register.vue web/src/utils/mobileViewport.js `
     web/src/composables/useIsMobile.js
   git commit -m "feat: Web 端移动端 P0 适配"
   ```

## 七、坑位提醒

- 本项目已有 `HANDOVER.md`、`project_status.md`，本文件只记录**移动端这轮**，不要重复覆盖全局交接。
- `AppLayout.vue` 的 scoped 样式里，媒体查询块写在主样式**前面**，同优先级下会被后面的规则覆盖；新增移动端覆盖时要么提高优先级（如 `.app-sidebar .sidebar-header`），要么把媒体查询移到文件末尾。
- 项目规则见 `AGENTS.md`：蛇形命名、分支 `master`（当前仓库实际在 `main`）、commit 格式 `type: 描述`。提交前先确认远端分支。
