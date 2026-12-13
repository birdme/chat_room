# PWA 构建、部署、更新与回滚

> 适用版本：`web/package.json` 的 `version`（当前 `1.0.0`，构建时注入 `__APP_VERSION__`）
> 最后验证：2026-12-13（本机 HTTPS 8443 + 新起进程 8451，Chrome 158 headless）
> 结论：同源部署、缓存头、构建产物断言、离线冷刷新、更新提示与立即更新均已实测通过；真机安装矩阵见文末“未完成项”。

## 一、构建

```powershell
cd D:\chat_room\web
npm ci                 # 首次或依赖变更时
npm run build          # 生成 dist/
npm run check:pwa      # 断言 sw.js/manifest/图标/index.html 齐全
```

`npm run check:pwa` 会检查：

- `dist/sw.js`（≥1KB，包含 Workbox、`cleanupOutdatedCaches`、`index.html` 回退）；
- `dist/manifest.webmanifest`（`start_url=/#/`、`scope=/`、`display=standalone`、192/512/maskable 图标）；
- `dist/index.html`（`rel="manifest"`、`apple-touch-icon`、`theme-color`、`viewport-fit=cover`）；
- `dist/icons/` 下 4 个图标文件存在且非空。

> 版本号来源是 `web/package.json` 的 `version`，发版前先改这里；设置页显示的就是构建时注入的值。
> `dist/` 已被 `.gitignore` 忽略，不要提交构建产物。

## 二、同源部署（FastAPI 托管）

```powershell
cd D:\chat_room\web; npm run build
$env:SERVE_FRONTEND = "true"      # 必须
cd D:\chat_room\backend
python -m uvicorn app:create_app --factory --host 0.0.0.0 --port 8000
```

- `FRONTEND_DIST` 默认 `../web/dist`，相对 `backend/` 解析；换目录时用环境变量覆盖。
- 生产必须走 HTTPS（受信任证书，不能用自签 CA）。Service Worker 只在安全上下文注册。
- 反代必须保留 `Upgrade` / `Connection: upgrade` 转发 `/ws/`，并放行 `/static/`。

## 三、缓存头清单（反代必须一致）

| 路径 | Cache-Control | 原因 |
|---|---|---|
| `/`、`/index.html` | `no-cache, no-store, must-revalidate` | 入口每次回源，才能拿到新的 assets 引用 |
| `/sw.js` | `no-cache, no-store, must-revalidate` | SW 被缓存会长期卡旧版本 |
| `/manifest.webmanifest` | `no-cache, no-store, must-revalidate` | 图标/名称/start_url 更新要生效 |
| `/assets/*` | `public, max-age=31536000, immutable` | 文件名带内容 hash，URL 变化即失效 |
| `/icons/*`、`/favicon.svg` | 可长缓存 | 文件名固定，换图时改文件名或加版本 |
| `/api/*`、`/ws/*` | 不缓存 | 业务数据 |

后端 `FrontendCacheMiddleware` 已按上表设置（仅 `SERVE_FRONTEND=true` 时挂载）。
实测（2026-12-13，HTTPS 8443）：

```text
/sw.js                  200  cache-control: no-cache, no-store, must-revalidate
/manifest.webmanifest   200  cache-control: no-cache, no-store, must-revalidate
/                       200  cache-control: no-cache, no-store, must-revalidate
/assets/index-*.js      200  cache-control: public, max-age=31536000, immutable
```

复核命令：

```powershell
curl.exe -k -s -D - -o NUL https://<域名>/sw.js | Select-String 'cache-control'
```

### Nginx 参考

```nginx
server {
    listen 443 ssl http2;
    server_name chat.example.internal;

    root /srv/chat_room/web/dist;
    index index.html;

    location = /sw.js {
        add_header Cache-Control "no-cache, no-store, must-revalidate" always;
        try_files $uri =404;
    }
    location = /manifest.webmanifest {
        add_header Cache-Control "no-cache, no-store, must-revalidate" always;
        try_files $uri =404;
    }
    location = / {
        add_header Cache-Control "no-cache, no-store, must-revalidate" always;
        try_files /index.html =404;
    }
    location /assets/ {
        add_header Cache-Control "public, max-age=31536000, immutable" always;
        try_files $uri =404;
    }
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 3600s;
    }
}
```

> 用 Nginx 托管静态文件时，后端只提供 `/api`、`/ws`、`/static`，`SERVE_FRONTEND` 可关闭。
> 两条路径任选其一，但缓存头必须一致；不要只把 `sw.js` 交给 CDN 且给长缓存。

## 四、更新流程

1. 改 `web/package.json` 的 `version`（用户可见版本号）。
2. `npm run build && npm run check:pwa`。
3. 发布 `dist/`，确认 `/sw.js` 响应头是 `no-cache`。
4. 已安装的 PWA 下次打开或每小时自动 `registration.update()` 时发现新 SW：
   - 底部出现“有新版本 / 立即更新”提示条；
   - 点“稍后”只隐藏提示，设置页仍显示“发现新版本，去更新”；
   - 点“立即更新”前，如聊天输入框有草稿会二次确认；
   - 确认后激活新 SW 并刷新，旧运行时缓存被清理。
5. 未点更新前，`skipWaiting=false`，页面继续用旧版本，不会静默刷新丢输入。

页面重开后仍有 waiting SW 时，`registerServiceWorker.js` 会从
`registration.waiting` 恢复提示状态（已由单测覆盖）。

## 五、回滚

### 场景 A：新前端有 bug，但 SW 正常

1. 回退 `dist/` 到上一个构建（保留旧 hash 资源），发布。
2. 确认 `/sw.js`、`/manifest.webmanifest`、`/` 均为 `no-cache`。
3. 用户下次打开会看到更新提示，点“立即更新”回到旧版本。

### 场景 B：SW 本身导致白屏/死循环

1. 用“最后一版可用 `dist/`”覆盖发布。
2. 若客户端仍在旧 SW 控制下，发布一个**临时 `sw.js`**：

```js
self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys()) await caches.delete(key)
      await self.clients.claim()
      const clients = await self.clients.matchAll({ type: 'window' })
      for (const client of clients) client.navigate(client.url)
    })()
  )
})
```

3. 该文件必须 `no-cache` 返回；客户端拿到后会清空 Cache Storage 并重载。
4. 确认恢复正常后，立即换回正常构建的 `sw.js`，避免临时脚本长期留存。

### 场景 C：单台设备卡住（应急）

浏览器 DevTools → Application → Service Workers → Unregister，并 Clear storage；
或设置页调试入口（当前未内置，仅开发调试用，不在生产暴露）。

## 六、验收记录

### 已完成（2026-12-13，本机）

| 项目 | 结果 |
|---|---|
| `npm run build` | 通过 |
| `npm run check:pwa` | 通过（sw/manifest/4 图标/index 齐全） |
| 前端单测 `npm run test` | 通过 |
| 后端 PWA 相关 pytest | 通过 |
| HTTPS 8443 缓存头 | `sw.js` / manifest / `/` 均 `no-cache`，`/assets/*` immutable |
| 更新提示恢复 | 单测覆盖 waiting SW → `need_refresh` |
| 草稿二次确认 | 单测覆盖有草稿/取消两条路径 |
| 设置页版本号 | 读取 `__APP_VERSION__` |
| 浏览器修改断网冷刷新 | Chrome 158 headless：断网后刷新仍渲染登录壳并提示离线 |
| 端到端更新流程 | Chrome 158 headless：发布新构建 → 出现更新条 → 点击后由新 SW 接管 |

### 未完成（不能据此宣称 PWA-10 全绿）

- Android Chrome 真机安装、离线冷启动、更新提示实机点击；
- iOS Safari 真机安装、standalone 启动、键盘/安全区；
- 域名 + 受信任证书环境（当前只有局域网自签 CA）；
- Lighthouse PWA 关键项（Lighthouse 12 已移除 PWA 分类，需用 Chrome DevTools Application 面板人工核对）。

上述项目完成后，在 `PWA_TASKS.md` 的 PWA-10 验收项打勾并补设备/系统/浏览器版本。
