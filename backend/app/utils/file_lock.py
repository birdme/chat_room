"""
文件锁工具（跨平台）

提供跨进程文件锁，解决高并发写入场景（如同时注册、文件操作）的竞争问题。
POSIX 使用 fcntl.flock，Windows 使用 msvcrt.locking。
支持上下文管理器和装饰器两种使用方式。
"""

import os
import sys
import time
from contextlib import contextmanager

if os.name == "nt":  # Windows
    import msvcrt
else:  # POSIX (Linux/macOS)
    import fcntl


class FileLock:
    """跨进程文件锁（支持 Windows msvcrt / POSIX fcntl）"""

    def __init__(self, lock_path: str, timeout: float = 10.0, interval: float = 0.05):
        self.lock_path = lock_path
        self.timeout = timeout
        self.interval = interval
        self._fd = None

    def acquire(self):
        """尝试获取锁，超时则抛出 TimeoutError"""
        lock_dir = os.path.dirname(self.lock_path)
        if lock_dir:
            os.makedirs(lock_dir, exist_ok=True)
        deadline = time.time() + self.timeout
        while True:
            try:
                fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o644)
                if os.name == "nt":
                    # Windows: 锁定整个文件
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    # POSIX: flock 非阻塞模式
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self._fd = fd
                return
            except (IOError, OSError, OverflowError):
                if self._fd is not None:
                    try:
                        os.close(self._fd)
                    except OSError:
                        pass
                    self._fd = None
                if time.time() > deadline:
                    raise TimeoutError(f"获取文件锁超时: {self.lock_path}")
                time.sleep(self.interval)

    def release(self):
        """释放锁"""
        if self._fd is not None:
            try:
                if os.name == "nt":
                    # Windows: 必须先 seek 到锁定的位置再解锁
                    os.lseek(self._fd, 0, os.SEEK_SET)
                    msvcrt.locking(self._fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(self._fd, fcntl.LOCK_UN)
                os.close(self._fd)
            except (IOError, OSError):
                pass
            finally:
                self._fd = None

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()
        return False

    @contextmanager
    def locked(self):
        self.acquire()
        try:
            yield
        finally:
            self.release()


def lock_file(lock_path: str, timeout: float = 10.0):
    """装饰器用法：确保被装饰函数在锁保护下执行"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            lock = FileLock(lock_path, timeout)
            with lock:
                return func(*args, **kwargs)
        return wrapper
    return decorator
