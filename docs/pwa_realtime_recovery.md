# 网络状态、后台恢复与实时重连（PWA-08）

> 日期：2026-12-13
> 范围：`ChatRoom.vue`、`PrivateChat.vue`、`useGlobalNotifications.js`
> 结论：断网/切后台/锁屏恢复后自动重建连接并补拉消息，不出现“看似在线但收不到消息”。

## 1. 统一生命周期

| 能力 | 实现 | 说明 |
|---|---|---|
| 页面可见性 | `utils/pageLifecycle.js` | 监听 `visibilitychange` 与 bfcache `pageshow(persisted)`，返回隐藏时长 |
| 网络状态 | `composables/useNetworkStatus.js` | 单例 `online`；离线禁止鉴权请求与发送 |
| 统一接线 | `composables/useRealtimeLifecycle.js` | 聊天页/私聊页/通知共用；回前台时附带 `stale` 判定 |
| 连接状态文案 | `utils/realtimeStatus.js` | 已连接 / 连接中 / 已断开 / 离线，不只用颜色 |
| 补拉去重 | `utils/messageMerge.js` | 按消息 `id` 合并并保持时间正序 |

`stale` 的判定：隐藏超过 `realtimeConfig.staleAfterHiddenMs`（默认 30 秒），
或从 bfcache 恢复（`pageshow.persisted`，没有可信隐藏时长）。命中后直接重建连接。

## 2. 各页面行为

| 事件 | 行为 |
|---|---|
| 短时间切后台回来 | 连接仍 OPEN：立即发 `ping` 探活 + 补拉最近一页；连接已关：重建 |
| 长时间后台/锁屏回来 | 直接关闭旧连接并重建，避免半开连接等心跳超时 |
| `offline` | 立即关闭页面 WS、停心跳与重连定时器，状态显示“离线”，发送按钮禁用 |
| `online` | 重建 WS，成功后补拉最近一页并按 `id` 去重 |
| 离开聊天页 | `disconnectWebSocket()` 清重连定时器与心跳；`onclose` 已置空，不再重连 |
| 通知通道 | 同一套生命周期；回前台/联网重建后未读计数器继续递增 |

## 3. 与后端时序约束

```text
reconnect(3s) < heartbeat(25s) < 2 × heartbeat(50s)
```

- 前端心跳与后端 `WEBSOCKET_*` 配置共用 `.env` 默认值；
- 半开连接由“连续 2 个心跳周期无 pong”判定；
- 长后台不依赖后台定时器（iOS 会冻结 JS），只在恢复时判断。

## 4. 分页边界

- `history_loaded` 记录“从最新往前已加载的条数”；
- WS 新消息或补拉新增时 +N，删除消息时 -1；
- 补拉使用 `skip=0, limit=PAGE_SIZE`，只与本地按 `id` 合并，不把历史消息当新消息插入；
- 私聊补拉固定取最新 100 条后反转，保持旧→新顺序。

## 5. 验收记录（2026-12-13）

自动化：`cd web; npx vitest run` → 25 个文件 / 189 个用例全部通过；
`npx eslint src tests --ext .js,.vue` 无错误无警告；`npm run build` 成功（PWA 预缓存 41 条）。

| 验收项 | 结果 |
|---|---|
| 断网时状态显示“离线”、发送按钮禁用 | 通过（headless Chrome + CDP，390×844） |
| 断网期间对方发消息，恢复后自动补拉 | 通过，补拉 1 条、重复 0 条 |
| 恢复后状态回到“已连接” | 通过 |
| 390px 视口无横向滚动 | 通过（`scrollWidth=390`） |
| 离开聊天页后 WebSocket 不再重建 | 通过（5s / 13s 两次采样连接数不变） |
| 长后台（>30s）直接重建连接 | 通过（单测：旧连接 CLOSED，新连接建立） |
| 短后台（<30s）只探活不重建 | 通过（单测：仅发送 `ping`） |
| bfcache 恢复按长后台处理 | 通过（`pageLifecycle` 单测） |
| 通知通道恢复后未读递增 | 通过（单测：重建后收到通知，未读 +1） |
| 真机锁屏 1 分钟 | **待真机复跑**（模拟器/无头浏览器无法模拟 iOS 冻结） |

## 6. 已知限制

- 浏览器 DevTools 的 Offline 只模拟网络，不模拟 iOS 后台冻结；真机仍需复跑；
- 补拉只覆盖最新一页（房间 50 条 / 私聊 100 条），超出部分需进入聊天页后向上翻页；
- 离线不排队发送、不缓存消息，保持 PWA-04 的边界。
