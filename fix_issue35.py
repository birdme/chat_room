old_marker = "### 35. 聊天记录保留与导出策略（待确认问题）⬜ 待确认"
new_marker = "### 35. 聊天记录保留与导出策略（待确认问题）⬜ 待确认"

file = r"D:\chat_room\修改建议清单.md"
with open(file, "r", encoding="utf-8") as f:
    content = f.read()

# Find the section
start = content.find(old_marker)
if start == -1:
    print("未找到问题35")
    exit()

# Find the next section marker
next_section = content.find("\n### ", start + 10)
if next_section == -1:
    next_section = len(content)

section = content[start:next_section]
print("=== 问题35 当前内容 ===")
print(section)

# Build updated section
new_section = """### 35. 聊天记录保留与导出策略（待确认问题）⬜ 待确认
- **位置**: detailed_design.md 第9章（清理机制）
- **问题**: 隐私与用户体验的矛盾：①用户希望消息不长期保留以保护隐私；②用户可能需要导出自己的聊天记录作为备份
- **当前处理**:
  - 已更新第9章清理策略：**默认保留2天，自动清理**（凌晨3点执行）
  - 已新增系统消息 `system_notice`：记录过期前60分钟向用户推送提醒
  - 已新增第9.4节"导出与清理的关系"：用户在2天内可导出，过期后文件删除不可恢复
  - 清理后再次打开会话时推送 `cleanup_notification` 通知用户记录已被清理
  - 已新增到期提醒的**已读标记机制（方案A）**：用户打开聊天窗口时，服务端自动将系统消息标记为已读，无需用户手动操作（见第9.2节、第5.4.8节）
- **待决策**:
  - ❓ 服务器只保留2天，用户需在2天内导出，是否接受这个时间窗口？
  - ❓ 是否需要"延长保留"功能（例如用户点击"再保留X天"）？
  - ✔️ ~~系统消息提醒方式是否需要用户手动确认？~~ **已确定：采用方案A，自动标记已读，无需用户操作**
  - ❓ 导出的TXT文件中是否包含用户本地的标记（如"此文件由用户于2026-11-06导出，服务器不保留历史记录"）？

"""

content = content[:start] + new_section + content[next_section:]

with open(file, "w", encoding="utf-8") as f:
    f.write(content)
print("\n更新成功")
