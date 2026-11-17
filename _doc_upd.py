import sys
sys.stdout.reconfigure(encoding='utf-8')

# 1. CHANGELOG.md - prepend new entry
with open('D:/chat_room/CHANGELOG.md', 'r', encoding='utf-8') as f:
    orig = f.read()

new_entry = '## [2026-11-17] - 修复: 添加缺失的 TokenResponse Pydantic 模型\n\n### 修复内容\n\n修复 app/schemas/user.py 中缺少 TokenResponse 类定义的问题\n\n### 变更详情\n\n#### app/schemas/user.py\n| 字段 | 说明 |\n|------|------|\n| **新增** TokenResponse 类 | 令牌响应模型, 包含 access_token, token_type(默认 bearer), user: UserResponse |\n\n### 问题排查过程\n1. 发现 app/api/auth.py 中导入 TokenResponse 但该 class 未在 user.py 中定义\n2. 通过 ast.parse 检查所有 app/ 下 .py 文件的语法(全部通过)\n3. 定位到 TokenResponse 在重构或行尾编辑中被遗漏\n4. 在 UserResponse 与 MessageCreate 之间添加缺失的 TokenResponse 定义\n5. 验证所有 schema 和路由导入恢复正常\n\n'

with open('D:/chat_room/CHANGELOG.md', 'w', encoding='utf-8') as f:
    f.write(new_entry + orig)
print('CHANGELOG.md OK')

# 2. HANDOFF.md - append update record
with open('D:/chat_room/backend/HANDOFF.md', 'r', encoding='utf-8') as f:
    h = f.read()

h_update = '\n---\n\n### 更新记录\n\n#### 2026-11-17\n- **新增** TokenResponse schema(app/schemas/user.py): 令牌响应模型\n'

with open('D:/chat_room/backend/HANDOFF.md', 'w', encoding='utf-8') as f:
    f.write(h + h_update)
print('HANDOFF.md OK')

# 3. detailed_design.md - add TokenResponse row
with open('D:/chat_room/docs/detailed_design.md', 'r', encoding='utf-8') as f:
    d = f.read()

old = '| UserResponse | 用户详情响应(含 id, email, nickname, avatar_url, created_at) |'
new_row = '| TokenResponse | 令牌响应模型(含 access_token, token_type, user: UserResponse) |\n| UserResponse | 用户详情响应(含 id, email, nickname, avatar_url, created_at) |'

if old in d:
    d = d.replace(old, new_row)
    with open('D:/chat_room/docs/detailed_design.md', 'w', encoding='utf-8') as f:
        f.write(d)
    print('detailed_design.md OK')
else:
    print('WARN: target not found in detailed_design.md')

# 4. Cleanup log file
import os
logpath = 'D:/chat_room/debug_tokenresponse.log'
if os.path.exists(logpath):
    os.remove(logpath)
    print('log file removed')

print()
print('=== ALL DONE ===')