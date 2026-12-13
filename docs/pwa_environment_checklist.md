# PWA 环境检查清单（PWA-01 产出）

> 日期：2026-12-12
> 适用版本：`main` 分支，移动端 P0 改动尚未提交
> 结论：本机构建与同源静态托管已验证；HTTPS 验收环境已在本机搭好（自签本地 CA），待手机安装 CA 后做真机验收。

## 一、构建产物

| 项目 | 期望 | 当前结果 |
|---|---|---|
| 构建命令 | `cd D:\chat_room\web; npm run build` | 通过（Vite 5.4.21，13.51s） |
| 产物目录 | `D:\chat_room\web\dist` | 已生成 |
| 入口文件 | `dist/index.html` | 存在，0.53 kB |
| 静态资源 | `dist/assets/*` | 存在，带 hash 文件名 |
| PWA 文件（PWA-02 后） | `sw.js`、`manifest.webmanifest`、`icons/*` | 尚未生成 |

## 二、后端同源托管

启动方式（后端目录）：

```powershell
$env:SERVE_FRONTEND = "true"
C:\Python313\python.exe -m uvicorn app:create_app --factory --host 0.0.0.0 --port 8000
```

| 检查项 | 期望 | 当前结果 |
|---|---|---|
| 配置项 | `SERVE_FRONTEND=True` | 通过环境变量启用 |
| 前端目录 | `FRONTEND_DIST=../web/dist` | 解析到 `D:\chat_room\web\dist` |
| `/` | 返回 `index.html`，200 | 200，`text/html` |
| `/favicon.svg` | 200 | 200 |
| `/assets/*.js` | 200 | 200 |
| `/#/login` | 200，返回应用壳 | 200，包含 `id="app"` |
| `/api/health` | `{"status":"ok"}` | 200，`version=1.0.0` |

> `/#/login` 的 hash 不会发送到服务端，服务端实际收到的是 `/`；这是 hash 路由的正常行为。

## 三、路由与 PWA 起点

| 项目 | 当前值 | PWA 要求 |
|---|---|---|
| 路由模式 | `createWebHashHistory()` | 保持 hash 模式 |
| `manifest.start_url` | 未配置 | `/#/` |
| `manifest.scope` | 未配置 | `/` |
| 404 兜底 | 路由重定向到 `/channels` | 保留 |
| 登录守卫 | 未登录跳 `/login` | 离线壳阶段需放行只读壳 |

路由实测（Chrome headless，HTTPS）：

| 场景 | 结果 |
|---|---|
| 直接访问 `/#/login` | 渲染“聊天室登录 / 邮箱 / 密码 / 登录” |
| 直接访问 `/#/channels`（未登录） | 重定向到 `/#/login?redirect=/channels` |
| 登录页点击“立即注册” | 跳到 `/#/register`，渲染 4 个输入框 |
| 320px 视口 | `scrollWidth=320`，无横向滚动 |

## 四、网络与地址

| 项目 | 当前值 | 说明 |
|---|---|---|
| 本机地址 | `http://localhost:8000` | 桌面端 PWA 可在 `localhost` 验收 |
| 局域网地址 | `http://192.168.1.228:8000` | 只能测页面/接口连通，不能安装 PWA |
| 手机验收地址 | `https://192.168.1.228:8443` | 自签本地 CA，手机需先信任 |
| HTTPS 方式 | `uvicorn --ssl-certfile --ssl-keyfile` | 不依赖 Caddy/Nginx |
| 证书目录 | `D:\chat_room\tools\.certs` | 已被 `.gitignore` 排除 |
| 证书覆盖 | `localhost`、`127.0.0.1`、`192.168.1.228` | 换 IP 需重新生成 |

### 4.1 本地 HTTPS 验收环境

生成证书（换 IP 时重跑）：

```powershell
cd D:\chat_room
python tools\gen_local_cert.py --ip 127.0.0.1 --ip 192.168.1.228 --dns localhost
```

启动 HTTPS 同源服务：

```powershell
cd D:\chat_room
.\tools\start_https.ps1 -Port 8443
```

等价命令：

```powershell
$env:SERVE_FRONTEND = "true"
cd D:\chat_room\backend
python -m uvicorn app:create_app --factory --host 0.0.0.0 --port 8443 `
  --ssl-certfile D:\chat_room\tools\.certs\server.crt `
  --ssl-keyfile D:\chat_room\tools\.certs\server.key `
  --ssl-ciphers "ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:!aNULL:!eNULL:!MD5:!DSS"
```

手机信任步骤：

1. 把 `tools\.certs\ca.crt` 传到手机（不要传 `ca.key`）。
2. Android：设置 → 安全 → 加密与凭据 → 安装证书 → CA 证书。部分机型需在“开发者选项/凭据使用”里确认；小米/华为路径不同。
3. iOS：Safari 打开或 AirDrop 接收 `ca.crt` → 安装描述文件 → 设置 → 通用 → 关于本机 → 证书信任设置 → 对 “Chat Room Local CA” 开启完全信任。
4. 手机浏览器访问 `https://192.168.1.228:8443/#/login`，确认无证书警告且能打开登录页。

### 4.2 iPhone 安装步骤（推荐走描述文件）

先在电脑上启动证书分发页（只暴露 `ca.crt`，不会暴露私钥）：

```powershell
cd D:\chat_room
python tools\serve_ca.py --port 8088
```

iPhone 操作：

1. iPhone 先连上与电脑同一个 Wi-Fi；确认电脑的 `192.168.1.228` 没有变化。也可以直接扫下面这个码（指向安装页）：

![证书安装页二维码](/D:/chat_room/tools/.certs/ca-qr.png)

2. 用 **Safari**（必须 Safari，微信/QQ 内置浏览器不行）打开 `http://192.168.1.228:8088/`。
3. 点蓝色按钮“下载 iOS 描述文件”，弹出“此网站正尝试下载配置描述文件”时点“允许”。
4. 打开“设置”，顶部会出现“已下载描述文件”，点进去 → 右上角“安装” → 输入锁屏密码 → 再点“安装”。
5. 回到“设置 → 通用 → 关于本机 → 证书信任设置”，找到 “Chat Room Local CA”，把“完全信任”开关打开。
6. Safari 打开 `https://192.168.1.228:8443/#/login`，应无证书警告，并能看到登录页。

如果第 4 步顶部没有“已下载描述文件”：

- 设置 → 通用 → VPN 与设备管理 → 找到 “Chat Room Local CA” → 安装；
- 仍没有，就重新用 Safari 下载一次，注意不要用微信打开链接。

如果第 6 步仍有红色证书警告：

- 九成是第 5 步的“完全信任”没开；
- 确认访问地址的 IP 是 `192.168.1.228`，不是 `localhost` 或其他地址；
- 证书有效期到 2036 年，过期前不需要重装。

卸载方法：设置 → 通用 → VPN 与设备管理 → 删除描述文件；再到“证书信任设置”确认已关闭。

当前服务状态（2026-12-12 22:47 起，后台常驻）：

- `http://0.0.0.0:8000`，PID 54248，`SERVE_FRONTEND=true`；
- `https://0.0.0.0:8443`，PID 56660，同一份 `web/dist` + API + WSS；
- 日志：`tools\.certs\uvicorn-8000.log`、`tools\.certs\uvicorn-8443.log`；
- 停止：`Stop-Process -Id 54248,56660`（或按端口查 PID）。

> **iOS 专项修复（重要）**：uvicorn 0.24 默认 `ssl_ciphers="TLSv1"`，该套件列表会禁用
> TLS 1.2 的 `ECDHE-RSA-AES*-GCM` / ChaCha20，只剩 CBC-SHA。iOS Safari 的 ATS 要求
> 前向保密 + AEAD，因此 iPhone 访问 8443 会直接报“Safari 打不开该网页”，而 Android/桌面
> 浏览器不受影响（它们回落到 TLS 1.3 或接受 CBC）。修复方式是在启动参数中显式指定：

```powershell
--ssl-ciphers "ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:!aNULL:!eNULL:!MD5:!DSS"
```

`tools\start_https.ps1` 已内置该参数。**用旧命令手工启动 8443 会导致 iPhone 再次打不开。**

已验证结果（2026-12-12）：

| 检查项 | 结果 |
|---|---|
| 证书 SAN | `localhost`、`127.0.0.1`、`192.168.1.228` |
| Python `ssl` 校验（带 CA） | 通过，TLSv1.3 / TLSv1.2 |
| TLS 1.2 `ECDHE-RSA-AES128-GCM-SHA256` | 握手成功（模拟 iOS ATS 要求） |
| TLS 1.2 `ECDHE-RSA-AES256-GCM-SHA384` | 握手成功 |
| TLS 1.2 `ECDHE-RSA-CHACHA20-POLY1305` | 握手成功 |
| `https://localhost:8443/` | 200，`text/html` |
| `https://192.168.1.228:8443/` | 200，`text/html` |
| `/api/health` | 200，`{"status":"ok","version":"1.0.0"}` |
| `POST /api/auth/register` | 201，返回 access_token |
| `wss://.../ws/notifications?token=<valid>` | 连接成功，收到 `{"type":"connected",...}` |
| Chrome headless（iPhone UA）`/#/login` | 渲染邮箱、密码、登录按钮，无 JS 报错 |

> 自签 CA 仅用于内网验收，绝不能用于生产；生产必须用受信任 CA 签发的证书。

## 五、WebSocket

| 位置 | 地址构造 | 同源部署要求 |
|---|---|---|
| `useGlobalNotifications.js` | `${proto}//${location.host}/ws/notifications?token=...` | 反代保留 `/ws/` |
| `ChatRoom.vue` | `${proto}//${location.host}/ws/room/<id>?token=...` | 反代保留 `/ws/` |
| `PrivateChat.vue` | `${proto}//${location.host}/ws/private/<id>?token=...` | 反代保留 `/ws/` |

反代必须设置 `Upgrade` / `Connection: upgrade`，并将 `proxy_read_timeout` 设到大于心跳周期。

## 六、环境变量一致性

| 文件/代码 | 当前配置 | 问题 |
|---|---|---|
| `web/.env.production` | `VITE_API_BASE_URL=/api` | 名称与代码不一致 |
| `web/.env.development` | `VITE_API_BASE_URL=http://localhost:8000` | 同上 |
| `web/src/api/request.js` | `import.meta.env.VITE_API_BASE || '/api'` | 实际读取 `VITE_API_BASE` |
| `VITE_WS_URL` | 两个 env 均定义 | 前端未直接读取，实际用 `location.host` |

处理方式（PWA-02 前完成）：

1. 将 env 文件改为 `VITE_API_BASE=/api`（生产）与 `VITE_API_BASE=http://localhost:8000`（开发）；或
2. 将 `request.js` 改为读取 `VITE_API_BASE_URL`。

只保留一种，不保留双名；`VITE_WS_URL` 若不再使用则删除，避免误配。

## 七、验收口径

- 桌面端：`http://localhost:8000` 可验证 manifest、Service Worker、离线壳。
- 手机端：`https://192.168.1.228:8443` 已满足 HTTPS 条件，安装 CA 后可验收安装、standalone、离线启动。
- 局域网 HTTP：只验收页面布局、登录、接口连通，不作为 PWA 安装依据。
