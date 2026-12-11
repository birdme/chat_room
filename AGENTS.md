# chat_room 项目规则

## 技术栈（实测，别按别的写）

- **后端**：FastAPI + uvicorn + SQLAlchemy 2.0，Python 3.13
  - 入口 `backend\run.py`；工厂 `backend\app\__init__.py:create_app()`
  - 依赖（`backend\requirements.txt`）：fastapi / uvicorn[standard] / sqlalchemy>=2.0 /
    passlib[bcrypt] / python-jose / python-multipart
- **前端**：Vue 3 + Vite + Element Plus + Pinia + Vue Router + axios，目录 `web\`
- **数据库**：SQLite，`backend\data\chat.db`
- **启动**：
  - 后端 `cd backend; python -m uvicorn app:create_app --factory --host 127.0.0.1 --port 8000`
  - 前端 `cd web; npm run dev`（5173），产物 `cd web; npm run build` → `web\dist`

> 注意：这里**不是** Node.js + Express + Socket.IO（旧文档写错了）。后端是 Python FastAPI。

## 项目进度

- 进度与变更记录**只以 `project_status.md` 为准**，不维护 CHANGELOG.md

## 写文件规则

**按全局 `~/.codex/AGENTS.md` 的「写文件：强制协议」执行**，本机特有的只有下面三条：

- **`apply_patch` 可用**（2026-11-23 起）。已用自建代理
  `C:\Users\unicom\proxy\responses_proxy.py`（端口 8770）替掉旧桥接，
  它把 custom 工具还原成 `custom_tool_call` + 原始 `input`。
  **改文件首选 `apply_patch`**，整篇大文件再用下面的分块写法。
- **MCP 文件工具 `mcp__file_tools__*` 不可用。** Codex 把 MCP 工具推迟到 `tool_search`
  后面发出（`tool_search_always_defer_mcp_tools`），而桥接丢弃 `tool_search` → 模型看不到。
- **强制的写入方式**：单次 ≤ 40 行，第 1 块 `[System.IO.File]::WriteAllText`，
  之后每块 `AppendAllText`，编码固定 `New-Object System.Text.UTF8Encoding $false`；
  每块写完立刻回读长度和行数；全写完做四件套校验（存在 / 字节数 / 首末行 / 结构计数）。
  **四项全过才可以说「写完了」。**
- 引号、反引号、`'@` 太多导致 here-string 不好用时，用 base64 纯 ASCII 传输：
  `python -c "import base64; open(r'D:\path\f.md','wb').write(base64.b64decode('BASE64'))"`

### apply_patch 在本项目怎么用（实测踩过的坑）

格式（Codex 解析器只认这个，写错直接 `verification failed`）：

```
*** Begin Patch
*** Update File: D:\chat_room\backend\app\services\message_service.py
 上下文行（原样，含全部前导空格）
-要删除的行
+要新增的行
*** End Patch
```

- 第一行必须 `*** Begin Patch`，最后一行必须 `*** End Patch`
- 块头只能是 `*** Add File: <绝对路径>` / `*** Update File: <绝对路径>` / `*** Delete File: <绝对路径>`
- **禁止 git 统一 diff 语法**：不要写 `--- a/...`、`+++ b/...`、`@@ -0,0 +1,2 @@`
- 新增文件时内容每行都要以 `+` 开头

**本项目最大的坑：缩进。** 后端是 12 空格嵌套的 Python 服务层，实测模型写 patch 时
**经常把 12 空格压成 1~8 个**，于是报 `Failed to find expected lines` —— 不是工具坏了，
是上下文没对上（代理日志能证明发出去的就是错缩进）。

> 2026-12-11 更新：`deepseek-v4.1-flash-1017` 与 `glm-5.3`（百炼 MaaS）实测都能正确处理
> 12 空格缩进的 `*** Update File:`，**Update File 已解除限制**，可以直接用。
> 下面只是失败后的兜底顺序。

如果确实遇到缩进不匹配，按这个顺序换招：

1. **首选：`exec_command` + python 精确字符串替换**（最可靠）：
   ```python
   t = open(p, encoding='utf-8', newline='').read()
   t = t.replace('ChatService.', 'ChatRecordService.')
   open(p, 'w', encoding='utf-8', newline='').write(t)
   ```
   改完立刻用 grep 确认目标字符串残留为 0，再跑 `python -c "import app"` 验证。
2. 次选：小文件整篇重写 —— `*** Delete File:` + `*** Add File:`
3. 只有上下文短、缩进浅（0~4 空格）时才用 `*** Update File:`

连续两次 `Failed to find expected lines` 必须换招，**不要反复重试同一种写法**。

实例（2026-12-10）：`ChatService` → `ChatRecordService` 的改名，模型试了 6 次
patch 全失败在缩进上；用上面第 1 条一次成功（2 处替换，后端 import 通过）。

## 数据库字段命名规范

- **全项目统一使用蛇形命名（snake_case）**，前后端均适用
- 后端 Pydantic 模型、SQLAlchemy 列名：`member_count`、`sender_name`、`created_at`
- 前端 Pinia store 的字段：`current_user`、`is_logged_in`
- 前端 Vue 模板中 `el-table-column prop`：`member_count`
- API 请求/响应字段：`user_id`、`channel_name`、`message_content`
- 禁止在任意一层使用驼峰（`memberCount`、`currentUser`、`isLoggedIn`）
- **如果后端返回已经是 snake_case，前端必须直接消费，不需要写转换层**

## Git 提交规范

- 分支：`master`
- 提交信息格式：`type: 描述`，type 取 `feat` / `fix` / `docs` / `style` / `refactor` / `perf` / `test`
- 流程：`git status` → `git add <具体文件>` → `git commit -m "type: 描述"` → `git push origin master`
- **不要 `git add .`** —— 会把 `dist/`、`node_modules/`、临时脚本一起加进去，逐个文件加
- 仓库没有 `.gitattributes`，行尾由 `core.autocrlf=true` 管着，**不要去改这个配置**

## 当前已知的待修项（2026-11-18）

- `backend\app\crud\__init__.py` 从 `message.py` 导入了不存在的 `get_messages`、
  `update_read_status`（实际只有 `get_room_messages` / `pin_message`）→ **后端启动即 ImportError**
- `web\src\stores\chat.js:3` 仍在用 `@/utils/axios`（baseURL 写死 `http://localhost:8765`，
  那是 DeepSeek 桥接，不是后端），应改成 `@/api/request`
- `web\src\api\friend.js`、`web\src\views\Friends.vue` 是 0 字节空文件（当前无任何引用）
- `web\src\App.vue`(98B)、`web\src\layouts\MainLayout.vue`(117B) 只是最小骨架，语法完整可运行
- `backend\app\utils\file_lock.py` 直接 `import fcntl`（POSIX 专用），Windows 上无法导入；
  目前没被引用所以没炸，一旦启用必须改成跨平台实现
