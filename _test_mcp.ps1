$u8 = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText('D:\chat_room\test_mcp.txt', @'
MCP 文件工具写测试
时间：2026-11-18
编码：UTF-8 无 BOM
中文测试：正常工作 🎉
'@, $u8)