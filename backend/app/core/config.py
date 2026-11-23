# D:\chat_room\backend\app\core\config.py
from pydantic_settings import BaseSettings
from typing import List
import os

class Settings(BaseSettings):
    # 项目信息
    PROJECT_NAME: str = "Chat Room API"
    PROJECT_VERSION: str = "1.0.0"
    PROJECT_DESCRIPTION: str = "A real-time chat room application"

    # 服务配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    # 数据库
    DATABASE_URL: str = "sqlite:///./data/chat.db"

    # JWT
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # CORS
    ALLOWED_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:8080"]

    # 文件上传
    UPLOAD_DIR: str = "./data/uploads"
    MAX_UPLOAD_SIZE: int = 100 * 1024 * 1024  # 100MB
    STATIC_URL_PREFIX: str = "/static"
    ALLOWED_EXTENSIONS: set = {
        "jpg", "jpeg", "png", "gif", "bmp", "webp", "svg",
        "txt", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "pdf",
        "zip", "rar", "7z", "tar", "gz",
        "mp3", "wav", "ogg", "aac",
        "mp4", "avi", "mov", "wmv", "mkv",
        "py", "js", "ts", "html", "css", "json", "xml", "yaml", "yml",
    }

    # 速率限制
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT: str = "60/minute"      # 默认接口速率
    RATE_LIMIT_AUTH: str = "10/minute"         # 认证接口速率

    # 房间配置
    DEFAULT_MAX_MEMBERS: int = 200

settings = Settings()
