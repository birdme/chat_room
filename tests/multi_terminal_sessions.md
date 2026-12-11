# 多终端在线列表与终端去重测试用例

## 测试范围

- 终端身份识别与 IP 归一化
- 在线用户列表终端数量统计
- 终端详情展开/折叠展示
- 本人与他人终端信息权限
- 单终端退出与跨用户 session_id 防护
- 登录会话在线状态与 WebSocket 连接同步

## 前置条件

1. 后端已启动：`http://127.0.0.1:8000`
2. 前端已启动：`http://127.0.0.1:5173`
3. 已准备测试账号 A、B
4. 需要两个独立终端环境（两个浏览器、浏览器 + 无痕窗口，或 PC +手机浏览器）
5. 需要能够通过不同地址访问后端以验证 IP 归一化

## 用例

| 用例ID | 场景 | 前置条件 | 测试步骤 | 预期结果 | 优先级 |
|--------|------|----------|----------|----------|--------|
| ST-007 | 同一浏览器重复登录 | 账号 A 已注册 | 1. 使用同一邮箱在同一个浏览器登录两次；2. 打开用户列表并展开 A 的终端详情 | `terminal_count` 为 1；终端列表仅显示一条 `(IP, terminal_type)` 记录 | P0 |
| ST-008 | 不同终端同账号登录 | 账号 A 已注册 | 1. 使用同一邮箱分别在 PC 和手机浏览器登录；2. 展开 A 的终端详情 | 两条终端记录；`terminal_count` 为 2；不同终端类型分别显示 | P0 |
| ST-009 | 本机 IPv4/IPv6 地址归一化 | 可通过多地址访问后端 | 1. 使用同一邮箱分别通过 `127.0.0.1`、`::1`、`::ffff:127.0.0.1` 或 `localhost` 登录；2. 展开 A 的终端详情 | 三种地址归一化后视为同一终端；`terminal_count` 为 1，终端详情仅显示一条记录 | P1 |
| ST-010 | 他人终端 IP 脱敏 | 用户 A、B 均在线 | 1. A 展开用户 B 的终端详情 | IPv4 显示为前两段 + `*.*`，IPv6 显示为 `***`；返回值不包含 `session_id` | P0 |
| ST-011 | 本人终端信息完整 | 用户 A 已登录 | 1. A 展开自己的终端详情 | 显示完整 IP、终端类型和自己的 `session_id` | P0 |
| ST-012 | 单终端退出不影响其他终端 | A 已在两个不同终端登录，且两个终端均建立通知通道 | 1. 在终端 1 携带自己的 `session_id` 调用 `POST /api/sessions/logout`；2. 在终端 2 刷新用户列表并发送消息 | 终端 1 会话与对应 WebSocket 关闭；终端 2 仍在线且仍可收发消息 | P0 |
| ST-013 | 同终端重复会话一并退出 | A 已在同一浏览器重复登录且存在历史会话记录 | 1. 在当前终端调用 `POST /api/sessions/logout`；2. 查询 A 终端详情 | 同一 `(归一化IP, terminal_type)` 的旧会话与新会话均失效；其他终端仍在线 | P0 |
| ST-014 | 跨用户 session_id 登出防护 | A、B 均已登录且 A 拿到 B 的 session_id | 1. A 携带 B 的 `session_id` 调用 `POST /api/sessions/logout` | 返回 404；B 的会话不受影响 | P0 |
| ST-015 | 终端列表展开不遮挡 | A 用户项存在昵称、状态点、未读徽标和至少 1 个终端 | 1. 点击 A 的用户项；2. 观察昵称、状态点、徽标与终端列表 | 终端列表换行到用户项下方；昵称、状态和徽标完整可见；再次点击折叠 | P0 |
| ST-016 | 无 session_id 旧 Token 兼容 | 后端运行且存在不带 `session_id` 的旧有效 Token | 1. 使用旧 Token 调用需登录接口 | 认证成功；不影响新 Token 的 session 校验 | P1 |
| ST-017 | 同用户双连接心跳隔离 | A 在同一浏览器打开两个标签或两个终端，均建立通知通道 | 1. 只让终端 1 发送 `ping`；2. 等待服务端执行心跳检查 | 终端 1 保持在线；终端 2 因 `last_pong` 未刷新被精确清理，不影响终端 1 | P0 |
| ST-018 | 创建已久但刚断开保留宽限期 | A 已在线超过 1 小时 | 1. 关闭 A 全部 WebSocket；2. 在 180 秒内重新连接 | 会话不被误判离线；重连后 `last_disconnected_at` 被清空，`is_active` 保持 True | P0 |
| ST-019 | 超过宽限期未重连自动离线 | A 仅有一个登录会话 | 1. 关闭全部 WebSocket；2. 等待超过 180 秒并触发一次同步 | 会话 `is_active` 变为 False，终端列表不再显示该终端 | P0 |
| ST-020 | 宽限期内重连恢复会话 | A 刚断开 WebSocket | 1. 在 180 秒内使用同一 Token 重连通知通道 | 连接成功；会话保持 active；`last_disconnected_at` 为空 | P0 |
| ST-021 | 多终端会话粒度同步 | A 的终端 1 保持通知通道，终端 2 历史会话超过宽限期 | 1. 触发后台会话同步 | 终端 1 保持 active；终端 2 被置为 False，不因同一 `user_id` 被整体保活 | P0 |
| ST-022 | 会话过期优先于宽限期 | A 的某个会话 `expires_at` 已过，但 `last_disconnected_at` 仍在宽限期内 | 1. 查询活跃会话或触发同步 | 该会话直接置为 False；宽限期不延长已过期 Token 的生命周期 | P1 |
| ST-023 | 服务关闭强制离线 | 后端存在多个活跃会话 | 1. 停止后端服务 | 后台任务取消；全部 WebSocket 关闭；数据库活跃会话被强制置为离线 | P1 |

## 手工测试提示

1. 同一浏览器多标签并不代表多终端；同一浏览器登录两次仍按同终端去重。
2. 若本机无法访问 IPv6 地址，可至少验证 `localhost` 与 `127.0.0.1` 归一结果相同。
3. `terminal_count` 基于去重后的 `(归一化IP, terminal_type)`，不是活跃会话行数。
4. 无痕窗口可用作独立浏览器环境，但仍需注意代理/NAT 可能导致最终 IP 相同；如 IP 相同则需借助不同 `terminal_type` 验证。
5. 宽限期默认为 180 秒，可用后端环境变量 `OFFLINE_GRACE_SECONDS` 缩短以便手工验证；同时保持 `reconnect < heartbeat timeout < offline grace + sync interval`。
6. `SESSION_SYNC_INTERVAL_SECONDS` 默认 70 秒，只影响状态落库延迟；手工测试可将它调小，不要把它当宽限期。

## 自动化测试

自动化测试位于 `backend/tests/test_login_sessions.py`、`backend/tests/test_realtime_integration.py` 与 `backend/tests/test_websocket_heartbeat.py`，使用独立的文件型 SQLite 测试数据库执行。

运行方式：

```powershell
cd D:\chat_room\backend
python -m pytest tests -q
```

自动化覆盖点：

| 测试函数 | 覆盖内容 |
|----------|----------|
| `test_normalize_terminal_ip_variants` | `localhost`、IPv6 回环、IPv4 映射 IPv6 和空 IP 的归一化 |
| `test_same_terminal_relogin_keeps_only_latest_session` | 同终端重复登录后旧 Token 失效、新会话去重展示 |
| `test_active_list_deduplicates_existing_same_terminal_rows` | 历史同终端重复数据在查询侧兜底去重 |
| `test_terminal_details_mask_other_users_ip_and_hide_session_id` | 查看他人终端时 IP 脱敏且不暴露 session_id |
| `test_logout_only_invalidates_requested_session` | 单终端登出仅失效指定会话并保留其他终端 |
| `test_logout_all_closes_session_connections` | 不带 `session_id` 的兼容登出关闭该用户全部连接 |
| `test_logout_session_keeps_other_connections` | 单会话登出只关闭该会话连接 |
| `test_logout_rejects_foreign_session_id` | 跨用户 session_id 登出防护 |
| `test_create_login_session_normalizes_input_for_deduplication` | 创建会话时的 IP 与终端类型归一化 |
| `test_session_token_validation_uses_token_exp_not_db_expiry` | Token 有效期以 JWT exp 为准，避免 SQLite 时区比较异常 |
| `test_expired_active_sessions_are_deactivated` | 过期 active 会话自动清理 |
| `test_active_session_query_returns_usable_rows_after_expired_cleanup` | 过期清理后重新查询活跃行不触发 DetachedInstanceError |
| `test_session_sync_uses_last_disconnected_time_for_grace` | 宽限期从最后断开时间起算，不使用 `created_at` |
| `test_session_sync_keeps_reconnect_window_on_backend_restart` | 后端重启时保留宽限期内的重连窗口 |
| `test_session_sync_is_session_granular` | 同一用户其他终端在线不能保住过期终端 |
| `test_session_sync_force_offline_bypasses_grace` | 服务关闭时强制全量离线 |
| `test_session_sync_empty_online_sessions_still_uses_grace` | 重启后空在线集合仍按宽限期处理，不立即全量离线 |
| `test_1_heartbeat_is_isolated_by_connection_and_session` | 真实 WS 中心跳按连接隔离、欢迎消息 `conn_id` 逐连接发放 |
| `test_2_grace_starts_from_real_last_disconnected_at` | 老会话真实断开后从 `last_disconnected_at` 起算宽限期 |
| `test_3_session_sync_is_session_granular_in_real_ws` | 真实 WS 场景下 A 终端在线、B 终端超期离线 |
| `test_4_logout_closes_real_websocket_for_target_session` | 单终端登出关闭目标会话真实 WS，保留另一终端 |
| `test_5_expired_session_rejects_real_websocket` | 数据库会话过期后即使 JWT 未过期也拒绝 WS |
| `test_6_close_all_cleans_real_connections_and_handler_finally` | `close_all` 等待 handler finally 清理并记录断开时间 |
| `test_7_reconnect_within_grace_restores_session` | 宽限期内用同一 Token 重连恢复会话 |
| `test_heartbeat_timeout_only_removes_stale_connection` | 心跳超时仅移除过期连接，不影响同用户另一连接 |
| `test_connected_welcome_includes_scope_conn_id` | 房间/私聊欢迎消息携带服务端连接 ID |
| `test_realtime_timing_settings_are_centralized_and_ordered` | 心跳、重连、宽限期、同步间隔集中配置且顺序合法 |
| `test_online_session_ids_ignore_legacy_connections` | 无 `session_id` 的旧连接不参与会话级在线集合 |
| `test_close_all_waits_for_connection_handler_finally` | `close_all` 等待连接处理协程进入 finally |

运行完整实时相关测试：

```powershell
cd D:\chat_room\backend
python -m pytest tests/test_login_sessions.py tests/test_realtime_integration.py tests/test_websocket_heartbeat.py -q
```

最近一次结果：`29 passed`。
