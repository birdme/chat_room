import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BK = chr(96)  # backtick
SQ = chr(39)  # single quote

def code(s=None):
    if s:
        return BK + BK + BK + s
    return BK + BK + BK

content = open('D:/chat_room/detailed_design.md', 'r', encoding='utf-8').read()
lines = content.split('\n')
new_lines = list(lines)

# =============================================
# 修改1: 第4章 (找到开始和结束)
# =============================================
ch4_start = None
ch4_end = None
for i, line in enumerate(new_lines):
    if line.strip() == '## 4. 聊天文件存储规则':
        ch4_start = i
    if ch4_start is not None and i > ch4_start and line.strip() == '---':
        ch4_end = i
        break

print(f'ch4: {ch4_start+1} -> {ch4_end+1}')

ch4_new = []
ch4_new.append('## 4. 文件存储规则')
ch4_new.append('')
ch4_new.append('### 4.1 目录结构与分类')
ch4_new.append('')
ch4_new.append('所有文件按类型分目录存储，确保结构清晰、方便扩展。')
ch4_new.append('')
ch4_new.append(code())
ch4_new.append('/data/')
ch4_new.append('  \u251c\u2500\u2500 avatars/              # 用户头像')
ch4_new.append('  \u2502   \u2514\u2500\u2500 {user_id}.jpg')
ch4_new.append('  \u251c\u2500\u2500 chat_images/          # 聊天中发送的图片')
ch4_new.append('  \u2502   \u251c\u2500\u2500 private/          # 私聊图片')
ch4_new.append('  \u2502   \u2502   \u2514\u2500\u2500 {min_user_id}_{max_user_id}_{timestamp}.{ext}')
ch4_new.append('  \u2502   \u251c\u2500\u2500 room/             # 聊天室图片')
ch4_new.append('  \u2502   \u2502   \u2514\u2500\u2500 room_{room_id}_{timestamp}.{ext}')
ch4_new.append('  \u2502   \u2514\u2500\u2500 thumb/            # 缩略图')
ch4_new.append('  \u251c\u2500\u2500 chat_files/           # 聊天中发送的其他文件')
ch4_new.append('  \u2502   \u251c\u2500\u2500 private/')
ch4_new.append('  \u2502   \u251c\u2500\u2500 room/')
ch4_new.append('  \u251c\u2500\u2500 chat_records/         # 聊天文本记录')
ch4_new.append('  \u2502   \u251c\u2500\u2500 private/          # 私聊记录')
ch4_new.append('  \u2502   \u2514\u2500\u2500 room/             # 聊天室记录')
ch4_new.append('  \u2514\u2500\u2500 exports/              # 用户导出的聊天记录')
ch4_new.append(code())
ch4_new.append('')
ch4_new.append('> **命名约定**：私聊文件名统一使用 min/max 排序确保唯一性；聊天室使用 room_id。')
ch4_new.append('')
ch4_new.append('### 4.2 聊天文本记录格式')
ch4_new.append('')
ch4_new.append('每条消息存储在纯文本文件中，内容格式如下：')
ch4_new.append('')
ch4_new.append(code())
ch4_new.append('[2026-11-04 10:00:00] [张三] 你好')
ch4_new.append('[2026-11-04 10:00:05] [李四] 在的，有什么事？')
ch4_new.append('[2026-11-04 10:01:00] [张三] 看看这个文件')
ch4_new.append('[2026-11-04 10:01:10] [李四] 好的，我下载看看')
ch4_new.append(code())
ch4_new.append('')
ch4_new.append('#### 私聊文本记录')
ch4_new.append('`/data/chat_records/private/{min_user_id}_{max_user_id}.txt`')
ch4_new.append('- 例如：用户1和用户5聊天 \u2192 `1_5.txt`')
ch4_new.append('')
ch4_new.append('#### 聊天室文本记录')
ch4_new.append('`/data/chat_records/room/room_{room_id}.txt`')
ch4_new.append('- 例如：聊天室ID为3 \u2192 `room_3.txt`')
ch4_new.append('')
ch4_new.append('### 4.3 核心设计理念')
ch4_new.append('')
ch4_new.append('| 特性 | 设计 |')
ch4_new.append('|------|------|')
ch4_new.append('| 文件唯一性 | 私聊按双方ID固定，聊天室按房间ID固定 |')
ch4_new.append('| 历史保留 | 永久保留所有聊天记录 |')
ch4_new.append('| 默认显示 | 默认加载最近2天的消息 |')
ch4_new.append('| 用户导出 | 用户可随时导出完整聊天记录 |')
ch4_new.append('| 定期清理 | 系统可配置定期清理（如超过30天自动归档或删除） |')
ch4_new.append('')
ch4_new.append('### 4.4 并发写入保护')
ch4_new.append('')
ch4_new.append('| 特性 | 设计 |')
ch4_new.append('|------|------|')
ch4_new.append('| 保护机制 | 使用 fcntl.flock 文件锁实现进程级排他写入 |')
ch4_new.append('| 锁粒度 | 按聊天室/私聊文件级别加锁，不同房间互不影响 |')
ch4_new.append('| 实现方式 | 写入前获取排他锁(EX LOCK)，写入完成后释放，确保原子写入 |')
ch4_new.append('| 失败处理 | 锁获取失败时进行重试（默认3次，间隔100ms），超过重试次数返回系统繁忙错误 |')
ch4_new.append('| 替代方案 | 可考虑迁移至 SQLite 数据库存储，利用数据库内置的并发控制机制 |')
ch4_new.append('')
ch4_new.append('#### 4.4.1 文件锁实现示例（Python）')
ch4_new.append('')
ch4_new.append('说明：为了兼容 Linux和 Windows 平台，采用非阻塞模式 + 重试机制（最多 3 次，间隔 100ms）。')
ch4_new.append('')
ch4_new.append(code('python'))
ch4_new.append('import fcntl')
ch4_new.append('import time')
ch4_new.append('')
ch4_new.append('def write_message(file_path, message):')
ch4_new.append('    if os.name == ' + SQ + 'posix' + SQ + ':')
ch4_new.append('        retries = 3')
ch4_new.append('        for attempt in range(retries):')
ch4_new.append('            with open(file_path, ' + SQ + 'a' + SQ + ') as f:')
ch4_new.append('                try:')
ch4_new.append('                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)')
ch4_new.append('                    try:')
ch4_new.append('                        f.write(message + ' + SQ + chr(92) + 'n' + SQ + ')')
ch4_new.append('                        f.flush()')
ch4_new.append('                        return')
ch4_new.append('                    finally:')
ch4_new.append('                        fcntl.flock(f.fileno(), fcntl.LOCK_UN)')
ch4_new.append('                except BlockingIOError:')
ch4_new.append('                    if attempt == retries - 1:')
ch4_new.append('                        raise')
ch4_new.append('                    time.sleep(0.1)')
ch4_new.append('    else:')
ch4_new.append('        import portalocker')
ch4_new.append('        with open(file_path, ' + SQ + 'a' + SQ + ') as f:')
ch4_new.append('            portalocker.lock(f, portalocker.LOCK_EX)')
ch4_new.append('            try:')
ch4_new.append('                f.write(message + ' + SQ + chr(92) + 'n' + SQ + ')')
ch4_new.append('                f.flush()')
ch4_new.append('            finally:')
ch4_new.append('                portalocker.unlock(f)')
ch4_new.append(code())
ch4_new.append('')
ch4_new.append('#### 4.4.2 性能优化建议')
ch4_new.append('- 高并发场景下，可将消息先写入内存队列（如 Redis），由后台线程批量刷盘')
ch4_new.append('- 对于万人聊天室，可考虑分片存储（按时间或用户数分片）')
ch4_new.append('')
ch4_new.append('---')

new_lines = new_lines[:ch4_start] + ch4_new + new_lines[ch4_end+1:]

# =============================================
# 修改2: 5.1.5 刷新Token
# =============================================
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
        end_idx = i + 1
        for j in range(i+1, min(i+10, len(new_lines))):
            if '### 5.1.6' in new_lines[j]:
                end_idx = j
                break
        new_lines = new_lines[:i] + new_token + new_lines[end_idx:]
        break

# =============================================
# 修改3: 10.2 心跳改为15秒
# =============================================
for i, line in enumerate(new_lines):
    if '心跳保活检测' in line:
        new_lines[i] = '- 心跳保活检测（15秒间隔）'
        break

# =============================================
# 修改4: 3.2.10 增加unread_count
# =============================================
for i, line in enumerate(new_lines):
    if '#### 3.2.10 message_read_status' in line:
        end_idx = len(new_lines)
        for j in range(i+1, min(i+10, len(new_lines))):
            if new_lines[j].strip().startswith('> **') and '设计说明' in new_lines[j]:
                for k in range(j+1, min(j+5, len(new_lines))):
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

result = '\n'.join(new_lines)
open('D:/chat_room/detailed_design.md', 'w', encoding='utf-8').write(result)
print('All 4 modifications done!')