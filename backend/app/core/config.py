# D:\chat_room\backend\app\core\config.py
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """应用配置。所有敏感/环境相关配置均可通过环境变量覆盖。

    示例（PowerShell 设置环境变量）：
      $env:SECRET_KEY = "my-secret-key"
      $env:DATABASE_URL = "postgresql://user:pass@localhost/chatroom"
      $env:ALLOWED_ORIGINS = '["http://localhost:5173", "https://example.com"]'
    """

    # 项目信息
    PROJECT_NAME: str = "Chat Room API"
    PROJECT_VERSION: str = "1.0.0"
    PROJECT_DESCRIPTION: str = "A real-time chat room application"

    # 服务配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    # 数据库 — 可用环境变量 DATABASE_URL 覆盖
    # 示例: postgresql://user:pass@localhost:5432/chatroom
    DATABASE_URL: str = "sqlite:///./data/chat.db"

    # JWT — 生产环境必须用环境变量 SECRET_KEY 注入
    # 开发默认值仅用于本地调试，部署时务必设置强随机值
    SECRET_KEY: str = "dev-secret-key-do-not-use-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 240  # 4 小时

    # CORS — 可用环境变量 ALLOWED_ORIGINS（JSON 数组字符串）覆盖
    ALLOWED_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:8080"]

    # 文件上传
    UPLOAD_DIR: str = "./data/uploads"
    MAX_UPLOAD_SIZE: int = 100 * 1024 * 1024  # 100MB
    STATIC_URL_PREFIX: str = "/static"
    ALLOWED_EXTENSIONS: set = {
        # 图片（排除 svg/html：可被浏览器渲染为可执行内容，存在 XSS 风险）
        "jpg", "jpeg", "png", "gif", "bmp", "webp",
        # 文档
        "txt", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "pdf",
        # 压缩包
        "zip", "rar", "7z", "tar", "gz",
        # 音视频
        "mp3", "wav", "ogg", "aac",
        "mp4", "avi", "mov", "wmv", "mkv",
    }

    # 速率限制 — 注意：默认内存实现仅适用于单实例部署
    # 多进程/多实例部署建议使用 Redis 等共享存储
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT: str = "60/minute"      # 默认接口速率
    RATE_LIMIT_AUTH: str = "10/minute"         # 认证接口速率

    # 房间配置
    DEFAULT_MAX_MEMBERS: int = 200

    # 聊天记录清理/保留
    AUTO_CLEANUP_ENABLED: bool = True
    CLEANUP_CHECK_INTERVAL_HOURS: int = 2      # 清理/提醒检查间隔（小时）
    CLEANUP_HOUR: int = 3                      # 每日清理执行时间（凌晨3点）
    RETENTION_DAYS: int = 2                    # 保留天数（超过此天数会删除）
    WARN_BEFORE_EXPIRE_MINUTES: int = 60       # 到期前提前提醒时长（分钟）


settings = Settings()
