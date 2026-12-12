"""
离线部署启动入口。

读取 config/chatroom.env（KEY=VALUE）并写入环境变量，然后启动 uvicorn。
不依赖 python-dotenv，避免额外运行时依赖。
"""
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
# 开发布局: <root>/backend/serve.py；安装布局: <root>/app/backend/serve.py。
if (BACKEND_DIR.parent / "config" / "chatroom.env").is_file():
    INSTALL_ROOT = BACKEND_DIR.parent
else:
    INSTALL_ROOT = BACKEND_DIR.parent.parent
DEFAULT_ENV_FILE = INSTALL_ROOT / "config" / "chatroom.env"


def load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


def main() -> None:
    env_file = Path(os.environ.get("CHATROOM_ENV_FILE", str(DEFAULT_ENV_FILE)))
    load_env_file(env_file)
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    os.chdir(BACKEND_DIR)

    import uvicorn

    from app.core.config import settings

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
        log_level="info",
        proxy_headers=True,
        forwarded_allow_ips="*",
        access_log=True,
    )


if __name__ == "__main__":
    main()
