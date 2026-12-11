# 测试用例

本目录存放聊天室的测试用例。用例编号规则与《详细设计说明书》第 16 章保持一致：

| 前缀 | 模块 |
|------|------|
| UT | 用户模块 |
| RT | 聊天室模块 |
| PT | 私聊模块 |
| FT | 文件模块 |
| WT | WebSocket |
| NT | 全局通知与未读 |
| ST | 安全 |
| LT | 性能 |
| EC | 错误码 |
| SRT | 搜索 |
| CT | 清理 |
| MT | 移动端 |

目录说明：

- 本 README 仅维护测试文档索引，详细用例内容保存在对应模块文档中。
- 新增测试内容时优先并入现有模块文档；只有形成新的独立测试范围且已有多个相关用例时，才新增独立文档。
- 文档命名使用小写英文和下划线，避免在 Windows 与大小写敏感系统之间出现路径差异。

当前已完成的用例文档：

- `websocket_notifications.md` — 全局通知通道、未读角标、连接心跳隔离测试
- `room_invite.md` — 聊天室公开性与邀请机制测试
- `auth_and_room_display.md` — 邮箱注册、用户显示模式与房间列表计数测试
- `multi_terminal_sessions.md` — 多终端在线列表、终端去重、会话宽限期与单终端登出测试

## 自动化测试入口

后端自动化测试位于 `backend/tests/`，运行：

```powershell
cd D:\chat_room\backend
python -m pytest tests -q
```

实时连接相关测试：

```powershell
python -m pytest tests/test_login_sessions.py tests/test_realtime_integration.py tests/test_websocket_heartbeat.py -q
```

前端构建与静态检查：

```powershell
cd D:\chat_room\web
npm run lint
npm run build
```

| 测试文件 | 覆盖范围 |
|----------|----------|
| `backend/tests/test_login_sessions.py` | 终端归一化、会话去重、单终端登出、过期清理、宽限期同步 |
| `backend/tests/test_realtime_integration.py` | 真实 WebSocket 心跳隔离、会话粒度同步、登出关闭连接、宽限期重连 |
| `backend/tests/test_websocket_heartbeat.py` | 心跳超时清理、`conn_id` 欢迎消息、时序配置、`close_all` 生命周期 |
