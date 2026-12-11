"""
数据库初始化模块
提供数据库引擎、会话和Base
"""
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, declarative_base
import os

from app.core.config import settings

db_dir = os.path.dirname(settings.DATABASE_URL.replace("sqlite:///", ""))
if db_dir:
    os.makedirs(db_dir, exist_ok=True)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_sqlite_login_session_columns():
    """为现有 SQLite 数据库补充新增列，避免 create_all 只跳过已存在表。"""
    inspector = inspect(engine)
    if "login_sessions" not in inspector.get_table_names():
        return
    existing = {column["name"] for column in inspector.get_columns("login_sessions")}
    migrations = {
        "last_seen_at": "ALTER TABLE login_sessions ADD COLUMN last_seen_at DATETIME",
        "last_disconnected_at": "ALTER TABLE login_sessions ADD COLUMN last_disconnected_at DATETIME",
    }
    with engine.begin() as conn:
        for column, statement in migrations.items():
            if column not in existing:
                conn.execute(text(statement))


def init_db():
    import app.models
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_login_session_columns()
