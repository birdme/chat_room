# D:\chat_room\backend\app\core\config.py
from pydantic_settings import BaseSettings
from typing import List
from pydantic import model_validator


class Settings(BaseSettings):
    """应用配置。所有敏感/环境相关配置均可通过环境变量覆盖。

    示例（PowerShell 设置环境变量）：
      $env:SECRET_KEY = "my-secret-key"
      $env:DATABASE_URL = "postgresql://user:pass@localhost/chatroom"
      $env:ALLOWED_ORIGINS = '["http://localhost:5173", "https://example.com"]'
    """

    # 项目信息
    PROJECT_NAME: str = "Chat Room API"
    PROJECT_VERSION: str = "1.1.0"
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
    # 前端静态资源：离线部署时由后端同源提供，默认关闭以保持开发模式不变
    SERVE_FRONTEND: bool = False
    FRONTEND_DIST: str = "../web/dist"
    ENABLE_DOCS: bool = True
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

    # WebSocket / 登录会话在线状态时序配置（单位：秒）。
    # 约束：RECONNECT_INTERVAL_SECONDS < WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS
    #       < OFFLINE_GRACE_SECONDS + SESSION_SYNC_INTERVAL_SECONDS。
    # 前一约束保证断开后能先尝试重连；后一约束保证偶发断线/丢心跳不会被
    # 下一次会话同步立即判离线。心跳发送间隔必须明显小于超时时间。
    WEBSOCKET_HEARTBEAT_INTERVAL_SECONDS: int = 25
    WEBSOCKET_HEARTBEAT_CHECK_INTERVAL_SECONDS: int = 45
    WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS: int = 60
    WEBSOCKET_RECONNECT_INTERVAL_SECONDS: int = 3
    FRONTEND_WEBSOCKET_HEARTBEAT_INTERVAL_SECONDS: int = 25
    FRONTEND_WEBSOCKET_RECONNECT_INTERVAL_SECONDS: int = 3

    @model_validator(mode="after")
    def validate_realtime_time_order(self):
        """启动时校验实时连接时序，避免错误配置造成抖动误判。"""
        if self.WEBSOCKET_HEARTBEAT_INTERVAL_SECONDS >= self.WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS:
            raise ValueError("WEBSOCKET_HEARTBEAT_INTERVAL_SECONDS must be less than WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS")
        if self.WEBSOCKET_HEARTBEAT_CHECK_INTERVAL_SECONDS > self.WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS:
            raise ValueError("WEBSOCKET_HEARTBEAT_CHECK_INTERVAL_SECONDS must not exceed WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS")
        if self.WEBSOCKET_RECONNECT_INTERVAL_SECONDS >= self.WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS:
            raise ValueError("WEBSOCKET_RECONNECT_INTERVAL_SECONDS must be less than WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS")
        if self.OFFLINE_GRACE_SECONDS <= self.WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS:
            raise ValueError("OFFLINE_GRACE_SECONDS must be greater than WEBSOCKET_HEARTBEAT_TIMEOUT_SECONDS")
        return self

    # 聊天记录清理/保留
    AUTO_CLEANUP_ENABLED: bool = True
    CLEANUP_CHECK_INTERVAL_HOURS: int = 2      # 清理/提醒检查间隔（小时）
    CLEANUP_HOUR: int = 3                      # 每日清理执行时间（凌晨3点）
    RETENTION_DAYS: int = 2                    # 保留天数（超过此天数会删除）
    WARN_BEFORE_EXPIRE_MINUTES: int = 60       # 到期前提前提醒时长（分钟）

    # 登录会话离线宽限期：从“最后断开时间”起算，覆盖网络抖动与自动重连。
    # 与同步间隔共同覆盖重连窗口；具体时序见上方集中配置注释。
    OFFLINE_GRACE_SECONDS: int = 180
    # 登录会话与 WebSocket 在线状态的同步间隔。
    SESSION_SYNC_INTERVAL_SECONDS: int = 70


settings = Settings()
