# 项目背景
## chat_room
- 这是一个基于 Node.js + Express + Socket.IO 构建的多房间在线聊天室
- 支持创建房间、加入房间、实时聊天等基本功能
- 当前需要完成完整项目开发

## 关于MCP文件工具不可用
- MCP的 `mcp__file_tools__*` 系列工具在当前 Codex 桌面版环境中被桥接屏蔽，不可用
- `apply_patch` 也被桥接丢弃，不可用

## 写/读文件规范
在 Codex 桌面版 Windows 环境中，为避免中文字符通过管道传输时出现乱码，务必使用以下方案：

### 写文件（推荐方案：BASE64 编码）
```python
python -c "import base64; open('目标绝对路径', 'wb').write(base64.b64decode('BASE64字符串'))"
```
- 先将文件内容用 UTF-8 编码，再转为 BASE64（纯 ASCII，管道无编码问题）
- Python 内部解码后直接写二进制到磁盘
- 支持中文、Emoji 等所有 Unicode 字符

### 读文件验证
```python
python -c "print(open('目标绝对路径', 'r', encoding='utf-8').read())"
```

## 生成 BASE64 的工具脚本
如果需要在 PowerShell 中生成 BASE64 字符串，使用临时 .py 文件中转（避免管道转义问题）
```powershell
python -c "import sys,base64; print(base64.b64encode(sys.stdin.read().encode('utf-8')).decode('ascii'))"
```
