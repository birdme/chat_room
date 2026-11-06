import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

content = open('D:/chat_room/detailed_design.md', 'r', encoding='utf-8').read()
lines = content.split(chr(10))

# Replace chapter 4 (lines 268-355, 0-indexed)
ch4_new = [
    '## 4. 文件存储规则',
    '',
    '### 4.1 目录结构与分类',
    '',
    '所有文件按类型分目录存储，确保结构清晰、方便扩展。',
    '',
    chr(96)*3,
    '/data/',
    '  \u251c\u2500\u2500 avatars/              # 用户头像',
    '  \u2502   \u2514\u2500\u2500 {user_id}.jpg',
    '  \u251c\u2500\u2500 chat_images/          # 聊天中发送的图片',
    '  \u2502   \u251c\u2500\u2500 private/          # 私聊图片',
    '  \u2502   \u2502   \u2514\u2500\u2500 {min_user_id}_{max_user_id}_{timestamp}.{ext}',
    '  \u2502   \u251c\u2500\u2500 room/             # 聊天室图片',
    '  \u2502   \u2502   \u2514\u2500\u2500 room_{room_id}_{timestamp}.{ext}',
    '  \u2502   \u2514\u2500\u2500 thumb/            # 缩略图',
    '  \u251c\u2500\u2500 chat_files/           # 聊天中发送的其他文件',
    '  \u2502   \u251c\u2500\u2500 private/',
    '  \u2502   \u251c\u2500\u2500 room/',
    '  \u251c\u2500\u2500 chat_records/         # 聊天文本记录',
    '  \u2502   \u251c\u2500\u2500 private/          # 私聊记录',
    '  \u2502   \u2514\u2500\u2500 room/             # 聊天室记录',
    '  \u2514\u2500\u2500 exports/              # 用户导出的聊天记录',
    chr(96)*3,
    '',
    '> **命名约定**：私聊文件名统一使用 min/max 排序确保唯一性；聊天室使用 room_id。',
    '',
    '### 4.2 聊天文本记录格式',
    '',
    '每条消息存储在纯文本文件中，内容格式如下：',
    '',
    chr(96)*3,
    '[2026-11-04 10:00:00] [张三] 你好',
    '[2026-11-04 10:00:05] [李四] 在的，有什么事？',
    '[2026-11-04 10:01:00] [张三] 看看这个文件',
    '[2026-11-04 10:01:10] [李四] 好的，我下载看看',
    chr(96)*3,
    '',
    '#### 私聊文本记录',
    '/data/chat_records/private/{min_user_id}_{max_user_id}.txt',
    '- 例如：用户1和用户5聊天 → 1_5.txt',
    '',
    '#### 聊天室文本记录',
    '/data/chat_records/room/room_{room_id}.txt',
    '- 例如：聊天室ID为3 → oom_3.txt',
    '',
    '### 4.3 核心设计理念',
    '',
    '| 特性 | 设计 |',
    '|------|------|',
    '| 文件唯一性 | 私聊按双方ID固定，聊天室按房间ID固定 |',
    '| 历史保留 | 永久保留所有聊天记录 |',
    '| 默认显示 | 默认加载最近2天的消息 |',
    '| 用户导出 | 用户可随时导出完整聊天记录 |',
    '| 定期清理 | 系统可配置定期清理（如超过30天自动归档或删除） |',
    '',
    '### 4.4 并发写入保护',
    '',
    '| 特性 | 设计 |',
    '|------|------|',
    '| 保护机制 | 使用 fcntl.flock 文件锁实现进程级排他写入 |',
    '| 锁粒度 | 按聊天室/私聊文件级别加锁，不同房间互不影响 |',
    '| 实现方式 | 写入前获取排他锁(EX LOCK)，写入完成后释放，确保原子写入 |',
    '| 失败处理 | 锁获取失败时进行重试（默认3次，间隔100ms），超过重试次数返回系统繁忙错误 |',
    '| 替代方案 | 可考虑迁移至 SQLite 数据库存储，利用数据库内置的并发控制机制 |',
    '',
    '#### 4.4.1 文件锁实现示例（Python）',
    '',
    '说明：为了兼容 Linux和 Windows 平台，采用非阻塞模式 + 重试机制（最多 3 次，间隔 100ms）。',
    '',
    chr(96)*3 + 'python',
    'import fcntl',
    'import time',
    '',
    'def write_message(file_path, message):',
    '    if os.name == ' + chr(39) + 'posix' + chr(39) + ':',
    '        retries = 3',
    '        for attempt in range(retries):',
    '            with open(file_path, ' + chr(39) + 'a' + chr(39) + ') as f:',
    '                try:',
    '                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)',
    '                    try:',
    '                        f.write(message + chr(39) + chr(92) + 'n' + chr(39) + ')',
    '                        f.flush()',
    '                        return',
    '                    finally:',
    '                        fcntl.flock(f.fileno(), fcntl.LOCK_UN)',
    '                except BlockingIOError:',
    '                    if attempt == retries - 1:',
    '                        raise',
    '                    time.sleep(0.1)',
    '    else:',
    '        import portalocker',
    '        with open(file_path, ' + chr(39) + 'a' + chr(39) + ') as f:',
    '            portalocker.lock(f, portalocker.LOCK_EX)',
    '            try:',
    '                f.write(message + chr(39) + chr(92) + 'n' + chr(39) + ')',
    '                f.flush()',
    '            finally:',
    '                portalocker.unlock(f)',
    chr(96)*3,
    '',
    '#### 4.4.2 性能优化建议',
    '- 高并发场景下，可将消息先写入内存队列（如 Redis），由后台线程批量刷盘',
    '- 对于万人聊天室，可考虑分片存储（按时间或用户数分片）',
    '',
    '---',
]

new_lines = lines[:268] + ch4_new + lines[356:]

# ==== 修改2: 5.1.5 Token无感刷新 ====
for i, line in enumerate(new_lines):
    if '### 5.1.5' in line and '刷新' in line:
        new_token = [
            '### 5.1.5 刷新Token（无感刷新）',
            '- URL: POST /api/auth/refresh',
            '- 请求头: Authorization: Bearer {access_token}',
            '- 请求体: { "refresh_token": "{refresh_token}" }',
            '- 响应: { "access_token": "...", "refresh_token": "..." }',
            '',
            '#### 设计说明',
            '- **Access Token**：有效期 15 分钟，用于正常 API 鉴权',
            '- **Refresh Token**：有效期 7 天，用于换取新的 Access Token',
            '- **客户端逻辑**：前端在请求时若收到 401 状态码，自动调用 refresh 接口重试，用户无感知',
            '- **登录会话表**：login_sessions.refresh_token 字段存储当前有效的 refresh_token',
        ]
        end_idx = i + 5
        for j in range(i+1, min(i+10, len(new_lines))):
            if '### 5.1.6' in new_lines[j]:
                end_idx = j
                break
        new_lines = new_lines[:i] + new_token + new_lines[end_idx:]
        break

# ==== 修改3: 10.2 心跳改为15秒 ====
for i, line in enumerate(new_lines):
    if '心跳保活检测' in line:
        new_lines[i] = '- 心跳保活检测（15秒间隔）'
        break

# ==== 修改4: 3.2.10 增加unread_count ====
for i, line in enumerate(new_lines):
    if '#### 3.2.10 message_read_status' in line:
        end_idx = i + 18
        for j in range(i+1, min(i+20, len(new_lines))):
            if new_lines[j].strip().startswith('> **') and '设计说明' in new_lines[j]:
                for k in range(j, min(j+5, len(new_lines))):
                    if new_lines[k].strip().startswith('---'):
                        end_idx = k
                        break
                break
        
        new_untable = [
            '#### 3.2.10 message_read_status - 消息未读状态表',
            '| 字段名 | 类型 | 约束 | 说明 |',
            '|--------|------|------|------|',
            '| id | INTEGER | PRIMARY KEY | 状态ID |',
            '| user_id | INTEGER | NOT NULL | 用户ID |',
            '| chat_type | TEXT | NOT NULL | 聊天类型(private/room) |',
            '| chat_id | INTEGER | NOT NULL | 私聊用户ID或聊天室ID |',
            '| last_read_time | DATETIME | NOT NULL | 最后已读时间（用于判断未读消息） |',
            '| unread_count | INTEGER | NOT NULL DEFAULT 0 | 未读消息计数 |',
            '| updated_at | DATETIME | NOT NULL | 更新时间 |',
            '',
            '> **设计说明**：由于消息内容存储在文件中，无全局唯一ID，因此使用时间戳+计数双重机制判断未读状态。',
            '> - 有新消息时，对应会话的 unread_count +1',
            '> - 用户查看会话时，unread_count 置 0，last_read_time 更新为当前时间',
        ]
        new_lines = new_lines[:i] + new_untable + new_lines[end_idx:]
        break

result = chr(10).join(new_lines)
open('D:/chat_room/detailed_design.md', 'w', encoding='utf-8').write(result)
print('All 4 modifications complete!')
open('D:/chat_room/_modify_done.txt', 'w').write('done')
