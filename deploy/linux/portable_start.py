"""内网聊天室 Linux 便携版启动器。

用法：
    ./start.sh            # 首次生成 config/chatroom.env 并启动
    ./stop.sh             # 停止服务

只依赖内置 Python 运行时（runtime/python），不需要目标机器预装 Python。
"""
from __future__ import annotations

import os
import secrets
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

APP_TITLE = "内网聊天室"
ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / "config" / "chatroom.env"
PACKAGE_PYTHON = ROOT / "runtime" / "python" / "bin" / "python3.12"
SERVE_PY = ROOT / "app" / "backend" / "serve.py"
DEFAULT_PORT = 8010
PID_FILE = ROOT / "logs" / "server.pid"

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def log(message: str = "") -> None:
    print(f"[{APP_TITLE}] {message}", flush=True)


def parse_env(path: Path) -> dict:
    result = {}
    if not path.is_file():
        return result
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        result[key.strip()] = value
    return result


def read_port() -> int:
    raw = parse_env(ENV_PATH).get("PORT", str(DEFAULT_PORT))
    try:
        port = int(raw)
    except ValueError:
        raise SystemExit(f"config/chatroom.env 中的 PORT 不是数字: {raw}")
    if not 1 <= port <= 65535:
        raise SystemExit(f"config/chatroom.env 中的 PORT 超出范围: {port}")
    return port


def write_env(port: int) -> None:
    defaults = {
        "HOST": "0.0.0.0",
        "PORT": str(port),
        "DEBUG": "false",
        "DATABASE_URL": f"sqlite:///{ROOT}/data/chat.db",
        "SECRET_KEY": secrets.token_urlsafe(48),
        "ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": "240",
        "ALLOWED_ORIGINS": f'["http://127.0.0.1:{port}","http://localhost:{port}"]',
        "UPLOAD_DIR": f"{ROOT}/data/uploads",
        "MAX_UPLOAD_SIZE": "104857600",
        "SERVE_FRONTEND": "true",
        "FRONTEND_DIST": f"{ROOT}/app/web",
        "ENABLE_DOCS": "false",
    }
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    if ENV_PATH.is_file():
        # 已存在则保留用户修改与注释，只补齐缺失的关键项。
        existing = parse_env(ENV_PATH)
        missing = [f"{k}={v}" for k, v in defaults.items() if k not in existing]
        if not missing:
            return
        text = ENV_PATH.read_text(encoding="utf-8")
        if not text.endswith("\n"):
            text += "\n"
        text += "\n# 以下为缺失项自动补齐\n" + "\n".join(missing) + "\n"
        ENV_PATH.write_text(text, encoding="utf-8", newline="\n")
        return

    lines = [
        "# 内网聊天室 Linux 便携版配置（首次启动自动生成）",
        "# 修改端口等参数后需重新执行 start.sh；SECRET_KEY 不要随意更换。",
    ]
    for key, value in defaults.items():
        lines.append(f"{key}={value}")
    temp = ENV_PATH.with_suffix(".tmp")
    temp.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    os.replace(temp, ENV_PATH)


def health_ok(port: int, timeout: float = 1.5) -> bool:
    try:
        with _OPENER.open(f"http://127.0.0.1:{port}/api/health", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def find_free_port(port: int, attempts: int = 50) -> int | None:
    """从 port 开始向后找一个可监听的空闲端口。"""
    for candidate in range(port + 1, min(port + attempts, 65535) + 1):
        if not port_in_use(candidate):
            return candidate
    return None


def set_env_port(port: int) -> None:
    """把已有配置中的 PORT 和 ALLOWED_ORIGINS 改为新端口。"""
    text = ENV_PATH.read_text(encoding="utf-8")
    lines = []
    seen = set()
    for line in text.splitlines():
        key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if key == "PORT":
            lines.append(f"PORT={port}")
            seen.add("PORT")
        elif key == "ALLOWED_ORIGINS":
            lines.append(
                f'ALLOWED_ORIGINS=["http://127.0.0.1:{port}","http://localhost:{port}"]'
            )
            seen.add("ALLOWED_ORIGINS")
        else:
            lines.append(line)
    if "PORT" not in seen:
        lines.append(f"PORT={port}")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def lan_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"
    finally:
        sock.close()


def open_browser(port: int) -> None:
    if os.environ.get("CHATROOM_NO_BROWSER") == "1":
        return
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return
    try:
        subprocess.Popen(
            ["xdg-open", f"http://127.0.0.1:{port}/"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def tail_log(lines: int = 15) -> str:
    path = ROOT / "logs" / "server.log"
    if not path.is_file():
        return ""
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return ""
    return "\n".join(content[-lines:])


def firewall_hint(port: int) -> None:
    """Linux 防火墙不做自动修改，只给出对应命令提示。"""
    hints = []
    if Path("/usr/sbin/ufw").exists() or Path("/usr/bin/ufw").exists():
        hints.append(f"ufw: sudo ufw allow {port}/tcp")
    if Path("/usr/bin/firewall-cmd").exists():
        hints.append(f"firewalld: sudo firewall-cmd --permanent --add-port={port}/tcp && "
                     "sudo firewall-cmd --reload")
    if hints:
        log(f"如局域网无法访问，请放行 TCP {port}：")
        for hint in hints:
            log(f"  {hint}")


def start_service(port: int) -> bool:
    env = dict(os.environ)
    env["CHATROOM_ENV_FILE"] = str(ENV_PATH)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    log_file = open(ROOT / "logs" / "server.log", "ab", buffering=0)
    try:
        proc = subprocess.Popen(
            [str(PACKAGE_PYTHON), str(SERVE_PY)],
            cwd=str(ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            close_fds=True,
        )
    finally:
        log_file.close()

    PID_FILE.write_text(f"{proc.pid}\n", encoding="ascii")
    log(f"正在启动服务（端口 {port}）...")
    for _ in range(90):
        if proc.poll() is not None:
            PID_FILE.unlink(missing_ok=True)
            log(f"服务进程已退出，退出码 {proc.returncode}。日志末尾：")
            print(tail_log() or "（日志为空）")
            return False
        if health_ok(port):
            return True
        time.sleep(1)
    PID_FILE.unlink(missing_ok=True)
    log("启动超时。日志末尾：")
    print(tail_log() or "（日志为空）")
    return False


def already_running(port: int) -> bool:
    if not health_ok(port):
        return False
    log(f"服务已在运行：http://127.0.0.1:{port}/")
    open_browser(port)
    return True


def main() -> int:
    if not PACKAGE_PYTHON.is_file() or not SERVE_PY.is_file():
        log("便携包不完整：缺少 runtime/python/bin/python3.12 或 app/backend/serve.py")
        return 1

    port = read_port()
    (ROOT / "data" / "uploads").mkdir(parents=True, exist_ok=True)
    (ROOT / "logs").mkdir(parents=True, exist_ok=True)

    if already_running(port):
        return 0

    if port_in_use(port):
        alt = find_free_port(port)
        if alt is None:
            log(f"端口 {port} 已被其他程序占用，且未找到可用备用端口。")
            log("请修改 config/chatroom.env 中的 PORT 后重试。")
            return 1
        log(f"端口 {port} 已被其他程序占用，自动改用端口 {alt}。")
        port = alt
        set_env_port(port)

    write_env(port)
    firewall_hint(port)

    if not start_service(port):
        return 1

    ip = lan_ip()
    log("")
    log("启动成功。")
    log(f"本机访问：http://127.0.0.1:{port}/")
    if ip != "127.0.0.1":
        log(f"局域网访问：http://{ip}:{port}/")
    log("停止服务：./stop.sh；配置：config/chatroom.env；日志：logs/server.log")
    open_browser(port)
    return 0


if __name__ == "__main__":
    sys.exit(main())

