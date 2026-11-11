old = "- **用户交互方式**：无需手动确认（不设确认/关闭按钮），用户看完后标记为'已读'即可"
new = """- **用户交互方式**：无需手动确认（不设确认/关闭按钮），用户看完后自动标记为已读即可
- **已读标记同步说明**：
  - 与 5.4.8 节"已读标记机制（方案A）"一致
  - 用户打开聊天窗口时，服务端自动将该会话的到期提醒系统消息标记为已读
  - 不要求用户点击任何按钮或执行任何操作
  - 已读标记不影响提醒功能本身：用户关闭聊天窗口后再次打开同一会话，不会重复推送已标记已读的提醒消息"""

file = r"D:\chat_room\detailed_design.md"
with open(file, "r", encoding="utf-8") as f:
    content = f.read()

count = content.count(old)
print(f"匹配次数: {count}")
if count > 0:
    content = content.replace(old, new, 1)
    with open(file, "w", encoding="utf-8") as f:
        f.write(content)
    print("替换成功")
else:
    print("未匹配到原文")
