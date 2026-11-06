# 读取文件内容
with open('D:/chat_room/detailed_design.md', 'r', encoding='utf-8') as f:
    content = f.read()

# 定位需要替换的段落
idx_start = content.find('#### 4.4.1 ')
idx_end = content.find('#### 4.4.2 ')
print(f'替换位置: {idx_start} -> {idx_end}')

new_section = '''#### 4.4.1 文件锁实现示例（Python）

> **说明**：以下实现同时兼容 Linux（fcntl）和 Windows（portalocker），
> 使用非阻塞模式+重试机制（最多3次，间隔100ms），与失败处理策略保持一致。

```python
import os
import time

def write_message(file_path, message, max_retries=3, retry_interval=0.1):
    """向聊天文件追加消息，使用文件锁防止并发写入冲突。
    
    参数:
        file_path: 聊天文件路径
        message: 待写入的消息文本
        max_retries: 最大重试次数（默认3次）
        retry_interval: 重试间隔秒数（默认100ms）
        
    返回:
        True 写入成功，False 超过重试次数后仍无法获取锁
        
    异常:
        非锁相关的 IO 异常会直接向上抛出
    """
    # Linux / macOS 使用 fcntl.flock
    if os.name == 'posix':
        import fcntl
        for attempt in range(max_retries):
            try:
                with open(file_path, 'a') as f:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    try:
                        f.write(message + '\\n')
                        f.flush()
                        return True
                    finally:
                        fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except BlockingIOError:
                if attempt == max_retries - 1:
                    return False
                time.sleep(retry_interval)
    # Windows 使用 portalocker 库（需先安装：pip install portalocker）
    else:
        import portalocker
        for attempt in range(max_retries):
            try:
                with open(file_path, 'a') as f:
                    portalocker.lock(f, portalocker.LOCK_EX | portalocker.LOCK_NB)
                    try:
                        f.write(message + '\\n')
                        f.flush()
                        return True
                    finally:
                        portalocker.unlock(f)
            except portalocker.LockException:
                if attempt == max_retries - 1:
                    return False
                time.sleep(retry_interval)
```

> **注意**：Windows 环境下需要先安装 portalocker：`pip install portalocker`

'''

new_content = content[:idx_start] + new_section + content[idx_end:]

with open('D:/chat_room/detailed_design.md', 'w', encoding='utf-8') as f:
    f.write(new_content)

print('替换完成')
