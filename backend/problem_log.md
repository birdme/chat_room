# 文件写入问题记录

> 原始记录，2026-11-16 保存。末尾「校订」一节是事后核对结论，
> 不改动上面的正文。配套 skill：`win-shell-commands`、`win-utf8-files`。

日期: 2026-11-16
项目: D:\chat_room\backend
环境: Windows 11, PowerShell 5.1/7.x, Python 3.13.2, Codex 桌面版

## 问题汇总

### 1. BOM（字节序标记）问题

| 项目 | 内容 |
|---|---|
| 现象 | PowerShell 的 `>` 或 `Out-File` 写入的文件默认带 UTF-8 with BOM（`\xEF\xBB\xBF`），Codex 工具读取时不识别 BOM 导致读取为空或报错 |
| 触发场景 | `echo "..." > file.py` 或 `"内容" \| Out-File file.py` |
| 根因 | PowerShell 默认编码为 UTF-8 with BOM，而非标准无 BOM UTF-8 |
| 解决方案 | 使用 `[System.IO.File]::WriteAllText(path, content, [System.Text.Encoding]::UTF8)` |
| 已解决 | ✅ 是 |

示例：

```powershell
# 错误（带 BOM）
echo "content" > file.py

# 正确（无 BOM）
[System.IO.File]::WriteAllText("file.py", "content", [System.Text.Encoding]::UTF8)
```

### 2. 中文/非 ASCII 编码问题

| 项目 | 内容 |
|---|---|
| 现象 | 含中文的文件被执行时报 `SyntaxError: Non-UTF-8 code starting with` 或显示乱码（锟斤拷/娴嬭瘯） |
| 触发场景 | 用默认 ANSI 编码（GBK/Code Page 936）写入含中文注释或字符串的 `.py` 文件 |
| 根因 | 写入使用系统 ANSI 编码，Python 默认用 UTF-8 读取，编码不匹配 |
| 解决方案 | `WriteAllText` 指定 `[System.Text.Encoding]::UTF8` |
| 已解决 | ✅ 是 |

### 3. JSON 中文转义问题

| 项目 | 内容 |
|---|---|
| 现象 | API 返回的 JSON 中中文显示为 `\uXXXX` Unicode 转义序列 |
| 触发场景 | FastAPI 返回含中文的 JSON 响应 |
| 根因 | `json.dumps(data, ensure_ascii=True)` 默认将非 ASCII 转义为 `\uXXXX` |
| 解决方案 | `json.dumps(data, ensure_ascii=False)`；FastAPI 默认已设为 `ensure_ascii=False` |
| 已解决 | ✅ 是 |

### 4. 行尾符号（CRLF vs LF）

| 项目 | 内容 |
|---|---|
| 现象 | 不同 Shell 写入的文件行尾不一致，跨平台时报 `^M` 错误 |
| 触发场景 | Windows 写入给 Linux 执行的脚本 |
| 根因 | Windows 默认 CRLF（`\r\n`），Linux 需要 LF（`\n`） |
| 解决方案 | 写入后 `.Replace("\r\n", "\n")` 或 Git 设置 `core.autocrlf` |
| 已解决 | ⚠️ 部分解决（当前纯 Windows 环境，影响不大） |

### 5. Shell 字符串转义与引号嵌套

| 项目 | 内容 |
|---|---|
| 现象 | PowerShell 中含 `'`、`"`、`$` 的 Python 代码被错误解析导致 `SyntaxError` 或变量替换 |
| 触发场景 | `powershell -Command "python -c 'print($HOME)'"` |
| 根因 | PowerShell 的 `$` 触发变量替换，引号解析规则与 Python 不同 |
| 解决方案 | 使用 `'...'@` here-string；写入临时文件再执行；对 `$` 使用反引号 `` `$ `` 转义 |
| 已解决 | ✅ 是 |

示例：

```powershell
# 错误：$ 被解释为变量
python -c "print('$HOME')"

# 正确：转义 $
python -c "print('`$HOME')"

# 正确：使用 here-string
python @'
content
'@
```

### 6. 数据库文件锁问题

| 项目 | 内容 |
|---|---|
| 现象 | `sqlite3.OperationalError: database is locked`；`test.db` 被占用无法删除 |
| 触发场景 | uvicorn 进程异常退出后 SQLite 文件未被释放 |
| 根因 | Windows 文件锁机制；进程被强制终止后锁未释放 |
| 解决方案 | `taskkill /F /IM python.exe` 杀掉所有 Python 进程 |
| 已解决 | ✅ 是（手动方案）；建议引入 signal 清理函数 |

### 7. cd 跨命令状态不保持

| 项目 | 内容 |
|---|---|
| 现象 | `cd /d D:\path && python test.py` 报错 `A positional parameter cannot be found` |
| 触发场景 | 组合使用 cd + python 时默认 shell 为 PowerShell |
| 根因 | PowerShell 的 cd 是 `Set-Location` 别名，不支持 `/d`（`/d` 是 cmd 语法） |
| 解决方案 | 显式指定 `shell: "cmd"`；或用 `Set-Location`；或用绝对路径 |
| 已解决 | ✅ 是 |

### 8. exec_command 默认 Shell 不明确

| 项目 | 内容 |
|---|---|
| 现象 | 同样命令有时被 cmd 执行成功，有时被 PowerShell 执行失败 |
| 触发场景 | 未主动指定 shell 时 |
| 根因 | exec_command 在 Windows 上的默认 shell 切换策略不明确 |
| 解决方案 | 复杂命令时显式指定 `shell: "cmd"` 或 `shell: "powershell"` |
| 已解决 | ⚠️ 部分解决（已有规避方案） |

### 9. `2>$null` 语法错误

| 项目 | 内容 |
|---|---|
| 现象 | `2>$null` 报错 `Missing file specification after redirection operator` |
| 触发场景 | 在 PowerShell 中抑制错误流 |
| 根因 | `$null` 在重定向中的行为因 PS 版本而异 |
| 解决方案 | 使用 `2>&1 \| Out-Null` 或直接省略 |
| 已解决 | ✅ 是 |

### 10. Here-string 中含 Markdown 符号被解析

| 项目 | 内容 |
|---|---|
| 现象 | PowerShell here-string 中包含 `---`、`` ` `` |
| 触发场景 | 在 `'...'@` 包裹的多行内容中包含 Markdown 表格、水平线 |
| 根因 | PowerShell 解析器先处理语法再执行命令 |
| 解决方案 | 用 Python 脚本生成文件；或分批写入 |
| 已解决 | ✅ 已解决（用 Python 生成器脚本） |



### 11. 缺少 app/main.py 入口文件

| 项目 | 内容 |
|---|---|
| 现象 | uvicorn 启动 app.main:app 时报 ModuleNotFoundError: No module named 'app.main' |
| 触发场景 | 执行 uvicorn app.main:app --reload |
| 根因 | FastAPI 应用代码全在 app/__init__.py 的 create_app() 中，但缺少 app/main.py 文件来实例化和导出 app 对象；run.py 入口仅在 if __name__ == __main__ 块中运行，不作为可 import 的模块入口 |
| 解决方案 | 在 app/ 下创建 app/main.py，内容为 from app import create_app; app = create_app() |
| 已解决 | ✅ 是（2026-11-17 创建） |

## 未解决/待改进问题

### A. 跨 Shell 命令链兼容性

PowerShell 不支持 `&&`（用 `;`），cmd 不支持 `$env:VAR=value`，Git Bash 用 `export`。

建议方案：统一使用 Python 脚本作为跨平台入口，或使用 Makefile/npm scripts。

### B. Codex 文件读取编码检测

读取带 BOM 的文件时工具可能误判。当前只能靠写入时确保无 BOM。

### C. Here-string 长度限制

内容很大时（300+ 行）可能截断或超时。建议分块写入或使用 Python 生成器。

## 最佳实践速查

写入 Python 文件（推荐）

```powershell
$content = @"
print("Hello, 你好")
"@
[System.IO.File]::WriteAllText("path\to\file.py", $content, [System.Text.Encoding]::UTF8)
```

执行命令（指定 shell）

```powershell
# cmd 方式
cmd /c "cd /d D:\path && python script.py"

# PowerShell 方式
powershell -NoProfile -Command "Set-Location D:\path; python script.py"
```

删除文件

```powershell
Remove-Item "D:\path\to\file" -Force
```

## 时间线

| 时间 | 事件 |
|---|---|
| 2026-11-16 | 首次发现 BOM 问题（PowerShell 写入带 BOM） |
| 2026-11-16 | 发现中文编码问题，引入 `WriteAllText` + UTF8 方案 |
| 2026-11-16 | 发现 Shell 切换问题，明确指定 `shell: "cmd"` |
| 2026-11-16 | 发现数据库文件锁问题，引入 `taskkill` 方案 |
| 2026-11-16 | 发现 here-string 中 Markdown 符号被解析问题 |

---

## 校订（2026-11-16 事后核对，正文未改动）

上面有四处结论与实测不符，已在 skill 里按正确版本写，正文保留原样以免丢信息：

1. **`[System.Text.Encoding]::UTF8` 会写 BOM。** 它是 `UTF8Encoding(true)`，
   `GetPreamble()` 就是 `EF BB BF`。所以问题 1、2 和「最佳实践速查」里那个
   「正确（无 BOM）」的例子，其实仍然带 BOM。正确写法是
   `New-Object System.Text.UTF8Encoding $false`。
2. **PS 5.1 的 `>` / `Out-File` 默认不是 UTF-8 + BOM，而是 UTF-16LE**；
   `Set-Content` 才是 ANSI(cp936)。只有 PS 7 默认 UTF-8 无 BOM。
   「读到为空」更像是 UTF-16 被当 UTF-8 解析，而不是 BOM 被拒。
3. **`python @'…'@` 不是合法写法**（here-string 是表达式，不能当参数传）。
   应写文件再执行，或 `$code | python -`。问题 10 里「用 Python 生成器」
   也属于绕过——正确改法是换成单引号 here-string `@'…'@`，它不插值、不处理反引号。
4. **`2>$null` 在 PowerShell 里是合法的。** 报 `Missing file specification`
   说明 `$null` 已被更外层展开成空串，即发生了 shell 嵌套；根因同问题 8，不是
   `$null` 本身。另外 `taskkill /F /IM python.exe` 会连带杀掉无关进程，
   且强杀正是留下 `-wal` 残留的原因，建议改为按 PID 精准杀。

5. **环境本身还有三条坑**，原记录未提，但会让上面几乎每个方案一起失效：
   本机没有 PowerShell 7（`pwsh` 不存在，`&&` 永远不可用）；未签名 `.ps1`
   会被拒（`PSSecurityException`，需 `-ExecutionPolicy Bypass`）；
   `Get-NetTCPConnection` 在沙箱下报「拒绝访问」，套 `-ErrorAction
   SilentlyContinue` 会把占用端口误报成空闲。已写进 skill 的环境事实表。

逐条处方（含「根治 / 绕过」判定）见
`.codex\skills\win-shell-commands\references\symptom-matrix.md`。
