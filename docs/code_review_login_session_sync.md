# 登录会话在线状态同步代码 Review

- **Review 对象**：`face61d212d9f6c68ca2b27b71b6ade8ec76d914`
- **提交主题**：`fix: improve login session online state sync`
- **Review 日期**：2026-12-11
- **范围**：后端登录会话、WebSocket 生命周期、心跳检测、登出逻辑及相关前端心跳/展示改动；不含 UI 样式细节。
- **结论**：整体方向正确，重启后假在线、断线后长期假在线、重复终端、伪造 session_id 登出均有针对性处理，并补了较多测试；但发现 2 个高优先级功能缺陷和多个中优先级边界/安全问题，建议先修复再上线。

## 1. 总体评估

| 场景 | 现状 | 评价 |
|---|---|---|
| 后端重启后清理历史假在线 | 启动时调用 `sync_sessions_with_connections(db, set())` | 正确 |
| 所有 WS 断开后不立即离线 | 70 秒后台同步 + 宽限期 | 方向正确，但宽限期依据 `created_at`，见 R2 |
| 同一 IP + 终端类型重复登录 | 新登录会失效同终端旧会话 | 基本正确 |
| 跨用户伪造 `session_id` 登出 | 强制 token/session/user 匹配 | 已防护 |
| 心跳循环退出后无法恢复 | 改为永久循环 | 修复正确 |
| 心跳更新影响同用户其他连接 | `conn_id` 精确更新 | 修复正确 |
| 关闭时 WS 注册表不完整 | `close_all()` 清理 notification 映射 | 有改进，但清理顺序仍需完善，见 R4 |

## 2. 发现的问题

### R1（高）通知通道心跳会刷新同用户所有连接

**位置**：

- `backend/app/api/ws.py`：`_handle_notification_connection()`
- `backend/app/websocket/handlers.py`：`_handle_ping()`
- `backend/app/websocket/manager.py`：`update_pong()`

**问题**：

通知通道接收消息后调用：

```python
await handle_message(raw_data, user_id, {}, db)
```

作用域是空字典。`_handle_ping()` 在消息中没有可识别的 `conn_id` 时会退回 `scope.get("conn_id")`，也为空，最终调用：

```python
manager.update_pong(user_id, conn_id=None)
```

而 `conn_id=None` 的兼容行为是更新该用户所有连接的 `last_pong`。

前端通知通道虽然会发送自己生成的 `Date.now()` 作为 `conn_id`，但它与后端 `id(websocket)` 不匹配；后端通知通道欢迎消息虽返回了 `conn_id`，前端 `useGlobalNotifications.js` 没有处理 `connected` 消息，也没有更新本地 `wsConnId`。因此该值最终无法被后端识别。

**影响**：

同一用户只要通知通道正常心跳，就会刷新房间/私聊连接的 `last_pong`；反之，聊天页心跳也可能保住通知通道。已经不再收发消息、实际应超时清理的连接可能长期留在 `manager.active_connections` 中，导致房间在线人数虚高、会话假在线和连接对象泄漏。

**建议**：

1. 通知通道循环中构造真实 scope：

```python
scope = {
    "user_id": user_id,
    "conn_id": id(websocket),
}
await handle_message(raw_data, user_id, scope, db)
```

2. 后端应始终以连接对象中的真实 `conn_id` 为准，避免信任客户端传入的 ID。
3. `update_pong()` 对无法识别的 `conn_id` 应 warning 或忽略，并加回归测试：同一用户两条连接，只有 A 心跳，60 秒后 B 必须超时清理。
4. 前端处理通知通道 `connected.conn_id`，作为防御性改进。

### R2（高）离线宽限期使用“会话创建时间”而不是“最后断开时间”

**位置**：

- `backend/app/crud/login_session.py`：`sync_sessions_with_connections()`
- `backend/app/models/login_session.py`

**问题**：

后台同步逻辑对无连接用户的判定是：

```python
beyond_grace = created_at is None or (now - created_at).total_seconds() >= offline_grace_seconds
```

`created_at` 是登录会话创建时间。用户可能已在线数小时后刚断开；此时 `created_at` 早已超过 70 秒，后台循环下一轮就会把会话置为离线，宽限期几乎不起作用。

现有测试只覆盖“刚创建时保留、人为把 `created_at` 调到 71 秒前失效”，没有覆盖“创建已久但刚断开”的真实场景。

**影响**：

客户端 3 秒自动重连、浏览器刷新、短网络抖动期间，只要后台循环执行，登录会话仍会被立刻离线；随后 WS 重连虽会恢复 active，但会造成状态抖动、列表闪烁或业务误判。

**建议**：

1. 给会话增加 `last_seen_at` / `last_disconnected_at` 字段。
2. WS 连接成功和收到有效心跳时更新 `last_seen_at`。
3. 全部连接断开时更新 `last_disconnected_at`，后台同步按 `now - last_disconnected_at >= offline_grace_seconds` 判定。
4. 宽限期应大于重连间隔、心跳超时和后台同步间隔，建议统一配置为 120~180 秒。
5. 暂不加字段时必须明确说明为何 `created_at` 可接受，但当前业务语义下不建议保留。
### R3（中）同步循环按用户有无任意 WS 清理该用户全部会话

**位置**：

- `backend/app/__init__.py`：`_session_sync_loop()`
- `backend/app/crud/login_session.py`：`sync_sessions_with_connections()`

**问题**：

同步传入的是：

```python
set(manager.active_connections.keys())
```

判定粒度是用户，而数据库会话是终端粒度。只要用户有一个在线连接，该用户所有 active 登录会话都会被认为在线。

**影响**：

1. 用户在 A 终端保持通知通道，但 B 终端已关闭超过宽限期，B 的会话仍会显示在线。
2. 用户只打开一个页面时，另一个历史会话仍可能长期保留。
3. 同终端去重只基于 IP + `pc/mobile`，无法准确表达真实多终端状态。

**建议**：

1. 改为按 `session_id` 同步：

```python
online_session_ids = {
    conn.get("session_id")
    for conns in manager.active_connections.values()
    for conn in conns
    if conn.get("session_id")
}
sync_sessions_with_connections(db, online_session_ids)
```

2. 查询条件改为过滤 `LoginSession.session_id` 不在线的行。
3. 无 `session_id` 的旧 token 连接不能代表所有登录会话在线，需单独定义兼容策略。
4. 补测试：A session 有连接、B session 无连接且超宽限期时，只有 B 被置离线。

### R4（中）`close_all()` 清空映射不会触发 WS finally 清理

**位置**：

- `backend/app/websocket/manager.py`：`close_all()`
- `backend/app/api/ws.py`：连接处理 `finally`

**问题**：

应用关闭时 `manager.close_all()` 直接清空映射。虽然先调用了 `ws.close()`，但连接处理协程的 `finally` 未必在清空前执行；有些连接需要 receive 循环收到断开事件后才进入 finally。

**影响**：

- 应用关闭时可能跳过 `_set_session_offline_if_no_ws()`；
- 心跳循环和连接处理协程之间仍有生命周期竞争；
- 启动时全量清理可恢复展示，但关闭阶段内部状态不干净。

**建议**：

1. `close_all()` 先关闭所有连接，再等待连接处理协程进入 finally；或保存连接处理 task 并逐个 await。
2. 更简单的方案：应用关闭时直接调用一次 `sync_sessions_with_connections(db, set())`，明确“关闭即全量离线”。
3. 避免 receive 协程仍在运行时直接清空 `active_connections`。

### R5（中）空集合下 `notin_` 的语义依赖隐晦行为

**位置**：

- `backend/app/crud/login_session.py`

**问题**：

当 `online_user_ids` 为空时，`LoginSession.user_id.notin_(set())` 通常会编译为假条件，导致查询所有 active 行。当前函数再用 `if not online_user_ids` 分支强制全部离线，掩盖了该行为。

**建议**：

显式处理空集合，先判断再构造查询，避免依赖 SQLAlchemy 对空 `notin_` 的编译细节。

### R6（中）会话与 token 生命周期存在不同步窗口

**位置**：

- `backend/app/core/security.py`
- `backend/app/services/auth_service.py`
- `backend/app/crud/login_session.py`

**问题**：

`security.py` 刻意不比较数据库 `expires_at`，理由是避免 aware/naive datetime 异常；`refresh_token()` 生成的新 token 不带 `session_id`，也没有延长数据库会话。

**影响**：

1. 刷新后的 token 无法关联登录会话，WS 与按终端登出无法精确到该会话。
2. token 与数据库会话过期时间可能因刷新、时钟或写入延迟而不一致。
3. session 被置离线后，带 `session_id` 的 token 会被拒绝，但无 `session_id` 的 refresh token 仍可放行。

**建议**：

1. 明确单一事实来源：建议由 `LoginSession` 控制会话生命周期，JWT exp 与 `expires_at` 同步生成，验证时统一归一化 naive/aware UTC 后比较。
2. `refresh_token()` 应保留原 `session_id` 并延长对应会话 `expires_at`。
3. 封装统一 `utc_now()`，避免 `datetime.utcnow()` 与 aware datetime 混用。
4. 补测试：token 未过期但 session 已登出应 401；session 过期但 token 未过期时行为也要有明确断言。
### R7（中）登出按终端键批量失效，且全终端登出不会关闭正常连接

**位置**：

- `backend/app/api/sessions.py`：`logout()`

**问题**：

指定 `session_id` 登出时，会把同一 `(IP, terminal_type)` 的所有 active session 置离线，并断开匹配 `session_id` 的 WS。多个浏览器实例在同一 IP 且都归为 `pc` 时会被视为同一终端，无法精确登出某一个登录实例。

更严重的是全终端登出分支：

```python
target_session_ids = {None}
```

随后关闭连接时：

```python
if target_session_ids and conn.get("session_id") not in target_session_ids:
    continue
```

正常带 `session_id` 的连接会被 `not in {None}` 过滤掉，反而不会关闭。

**建议**：

1. “退出当前终端”应以 `session_id` 精确失效，不按终端键批量合并。
2. 全终端登出时直接断开该用户全部连接，不要使用 `{None}` 作为目标集合。
3. 按终端合并历史会话时，应使用收集到的全部 `target_session_ids` 过滤连接。
4. 加测试：全终端登出后，带 `session_id` 的 WS 连接必须关闭；指定终端登出时其他终端连接不受影响。

### R8（中）`update_session_active()` 未校验归属和过期时间

**位置**：

- `backend/app/crud/login_session.py`
- `backend/app/api/ws.py`

**问题**：

WS 建立时只要 token 中有 `session_id`，就调用 `update_session_active(db, session_id, is_active=True)`。该函数只按 `session_id` 查询，不校验 user、`expires_at`，并直接提交。

**影响**：

1. WS 路径没有复用 HTTP `get_current_active_user()` 的会话归属校验语义。
2. 已过期数据库会话可被 WS 恢复 active，而 JWT 验证只检查 token exp，不检查数据库 `expires_at`。
3. 每次 WS 建连都会写数据库，提交频率偏高。

**建议**：

改为按 `session_id + user_id` 查询；设为 active 前检查 `expires_at`，过期则关闭 WS。至少复用统一校验函数，保证 HTTP 与 WS 权限语义一致。

### R9（中）登出后台任务未保存引用，可能被 GC

**位置**：

- `backend/app/api/sessions.py`

**问题**：

```python
asyncio.create_task(_close_user_connections())
```

返回的 task 没有保存引用。Python 文档明确说明，仅事件循环持有弱引用的任务可能被垃圾回收，导致任务未完成即消失；当前 `try/except` 也无法观察任务内部失败。

**建议**：

保存 task 到集合并加 done callback 清理和记录异常；或直接 `await _close_user_connections()`。连接数量有限时，await 能保证登出完成且便于排查。

### R10（低）通知通道 `connected.conn_id` 前端未消费

**位置**：

- `backend/app/api/ws.py`
- `web/src/composables/useGlobalNotifications.js`

**问题**：

后端通知通道欢迎消息包含 `conn_id`，但前端只处理 `pong` 和通知消息，未处理 `connected`，也没有更新本地 `wsConnId`。前端继续发送 `Date.now()`，与后端真实连接 ID 不匹配。

**建议**：

在 `onmessage` 中处理：

```js
if (data.type === 'connected') {
  wsConnId = data.conn_id ?? wsConnId
}
```

并继续发送 `{ type: 'ping', conn_id: wsConnId }`。

### R11（低）会话 API 在清理函数 commit 后继续使用 ORM 对象

**位置**：

- `backend/app/api/sessions.py`

**问题**：

`get_active_sessions()` 内部的 `_deactivate_expired_sessions()` 会执行 `db.commit()`。SQLAlchemy 默认 `expire_on_commit=True`，随后 API 访问 `s.created_at`、`s.username` 等属性会触发刷新。当前通常可行，但并发删除或会话关闭时可能出现 DetachedInstanceError。

**建议**：

清理函数返回有效行，或 commit 后重新查询；也可封装“过期清理 + 查询”为统一事务边界。

### R12（低）会话 API 暴露面较大

**位置**：

- `backend/app/api/sessions.py`

所有登录用户都能查看所有用户的在线状态、终端数量、终端类型和脱敏 IP。若产品定位是内网在线列表可接受；否则应限制为管理员、好友或同房间成员，并在文档中明确威胁模型。

### R13（低）`datetime.utcnow()` 已弃用

`crud/login_session.py` 和 `models/login_session.py` 使用 Python 3.12 起弃用的 `datetime.utcnow()`。建议统一使用 `datetime.now(timezone.utc).replace(tzinfo=None)`，或引入 `utc_now()` 工具函数，集中维护数据库 naive UTC 约定。

### R14（低）`_terminal_keys` 是死字段

`get_active_sessions_api()` 中 `_terminal_keys` 只写入并最终 pop，没有参与判断。建议删除，减少无意义状态。

### R15（低）ChatRoom / PrivateChat 欢迎消息缺少 `conn_id`

前端在收到 `connected` 后会尝试读取 `data.conn_id`，但房间/私聊后端欢迎消息没有该字段，因此前端保留 `Date.now()` 作为心跳 `conn_id`。建议统一协议：所有 `connected` 消息都返回服务端 `conn_id`，前端统一消费；后端仍以 scope 中的连接 ID 为最终准绳。

### R16（低）心跳与离线参数缺少集中配置

前端心跳 25 秒、后端检查 45 秒、超时 60 秒、重连 3 秒、会话同步 70 秒、宽限 70 秒散落在代码中。建议放入 settings 并注释约束：

```text
reconnect_interval < heartbeat_timeout < offline_grace + sync_interval
```

同时补真实超时清理和重连恢复的集成测试。
## 3. 测试覆盖评估

已覆盖：

- IP 归一化；
- 同终端登录去重；
- 列表终端去重；
- IP 脱敏；
- 登出同终端会话；
- 拒绝跨用户 session_id；
- token 不按 DB `expires_at` 判断；
- 过期会话清理；
- 同步宽限期；
- 后端重启全量清理。

缺失的关键测试：

1. **心跳隔离**：同一用户多条连接，只有 A 发心跳，B 应超时；当前通知通道心跳会错误保住 B。
2. **创建已久但刚断开的宽限期**：现有测试通过修改 `created_at` 模拟的是错误时间轴。
3. **会话级同步**：A 终端在线、B 终端离线时，只有 B 应清理。
4. **登出后 WS 连接关闭**：现有测试只覆盖 HTTP 与数据库状态，没有真实 WS 断言。
5. **会话过期但 token 未过期时的 WS 建连行为**。
6. **应用关闭时任务取消与连接清理顺序**。

## 4. 建议修复优先级

### 上线前必须处理

1. R1：通知通道心跳污染同用户其他连接。
2. R2：离线宽限期依据 `created_at`，刚断开的会话没有有效宽限。
3. R7：全终端登出不会关闭带 `session_id` 的正常 WS 连接。

### 尽快处理

1. R3：改为会话级同步，避免一个终端在线保住所有终端。
2. R4：完善应用关闭时的连接清理顺序。
3. R6：统一 refresh token 与登录会话的生命周期设计。
4. R8：WS 恢复会话时校验归属与过期时间。
5. R9：保存或等待登出关闭连接任务。

### 后续迭代

R10~R16 属于协议一致性、代码质量和可配置性问题，可安排到后续迭代。

## 5. 结论

这次提交已经明显改善登录会话在线状态，尤其是重启清理、重复终端、伪造 session_id 防护和心跳永久循环。但从实际运行语义看，仍存在心跳污染、宽限期依据错误、会话级与用户级状态不一致、全终端登出连接未正确关闭等问题。

**建议：不要直接上线该提交。至少修复 R1、R2、R7 中的全终端登出连接问题后，再进行一轮针对真实 WebSocket 生命周期的集成测试。**