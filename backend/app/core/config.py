from pydantic_settings import BaseSettings
from typing import List
import os

class Settings(BaseSettings):
    # 服务配置
    HOST: str = \"0.0.0.0\"
    PORT: int = 8000
    DEBUG: bool = True
    
    # 数据库
    DATABASE_URL: str = \"sqlite:///./data/chat.db\"
    
    # JWT
    SECRET_KEY: str = \"your-secret-key-change-in-production\"
    ALGORITHM: str = \"HS256\"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS
    CORS_ORIGINS: str = \"http://localhost:5173,http://localhost:8080\"
    
    # 文件上传
    UPLOAD_DIR: str = \"./data/uploads\"
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    
    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(',')]
    
    class Config:
        env_file = \".env\"
        case_sensitive = True

settings = Settings()
