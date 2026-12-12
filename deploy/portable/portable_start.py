"""内网聊天室便携版启动器。

解压后双击 start.bat：
1. 首次运行生成 config/chatroom.env（随机 SECRET_KEY、端口、路径）；
2. 放行 Windows 防火墙端口（首次需管理员权限）；
3. 后台启动内置 Python 运行的服务，等待健康检查通过后打开浏览器。

只依赖标准库，不需要目标机器预装 Python。
"""
from __future__ import annotations

import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

APP_TITLE = "内网聊天室"
ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / "config" / "chatroom.env"
PACKAGE_PYTHON = ROOT / "python" / "python" / "python.exe"
SERVE_PY = ROOT / "app" / "backend" / "serve.py"
DEFAULT_PORT = 8010
FIREWALL_MARKER = ROOT / "config" / ".firewall_ready"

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
        raise SystemExit(f"config\\chatroom.env 中的 PORT 不是数字: {raw}")
    if not 1 <= port <= 65535:
        raise SystemExit(f"config\\chatroom.env 中的 PORT 超出范围: {port}")
    return port


def write_env(port: int) -> None:
    existing = parse_env(ENV_PATH)
    values = {
        "HOST": "0.0.0.0",
        "PORT": str(port),
        "DEBUG": "false",
        "DATABASE_URL": f"sqlite:///{ROOT.as_posix()}/data/chat.db",
        "SECRET_KEY": existing.get("SECRET_KEY") or secrets.token_urlsafe(48),
        "ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": existing.get("ACCESS_TOKEN_EXPIRE_MINUTES", "240"),
        "ALLOWED_ORIGINS": f'["http://127.0.0.1:{port}","http://localhost:{port}"]',
        "UPLOAD_DIR": f"{ROOT.as_posix()}/data/uploads",
        "MAX_UPLOAD_SIZE": existing.get("MAX_UPLOAD_SIZE", "104857600"),
        "SERVE_FRONTEND": "true",
        "FRONTEND_DIST": f"{ROOT.as_posix()}/app/web",
        "ENABLE_DOCS": "false",
    }
    lines = [
        "# 内网聊天室便携版配置（首次启动自动生成）",
        "# 修改端口等参数后需重新启动 start.bat；SECRET_KEY 不要随意更换。",
    ]
    for key, value in values.items():
        lines.append(f"{key}={value}")
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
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


def ensure_firewall(port: int) -> bool:
    if os.environ.get("CHATROOM_SKIP_FIREWALL") == "1":
        return True
    rule = f"ChatRoom Portable (TCP {port})"
    try:
        probe = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", f"name={rule}"],
            capture_output=True, text=True, encoding="mbcs", errors="replace", timeout=30,
        )
        if probe.returncode == 0:
            return True
        add = subprocess.run(
            [
                "netsh", "advfirewall", "firewall", "add", "rule",
                f"name={rule}", "dir=in", "action=allow", "protocol=TCP",
                f"localport={port}", "profile=domain,private",
            ],
            capture_output=True, text=True, encoding="mbcs", errors="replace", timeout=30,
        )
        if add.returncode == 0:
            return True
        log(f"警告：防火墙规则添加失败，局域网可能无法访问 TCP {port}。")
        return False
    except Exception as exc:
        log(f"警告：防火墙配置异常（{exc}），局域网可能无法访问 TCP {port}。")
        return False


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
    try:
        os.startfile(f"http://127.0.0.1:{port}/")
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


def start_service(port: int) -> bool:
    env = dict(os.environ)
    env["CHATROOM_ENV_FILE"] = str(ENV_PATH)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    log_file = open(ROOT / "logs" / "server.log", "ab", buffering=0)
    try:
        proc = subprocess.Popen(
            [str(PACKAGE_PYTHON), str(SERVE_PY)],
            cwd=str(ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            creationflags=flags,
            close_fds=True,
        )
    finally:
        log_file.close()

    log(f"正在启动服务（端口 {port}）...")
    for _ in range(90):
        if proc.poll() is not None:
            log(f"服务进程已退出，退出码 {proc.returncode}。日志末尾：")
            print(tail_log() or "（日志为空）")
            return False
        if health_ok(port):
            return True
        time.sleep(1)
    log("启动超时。日志末尾：")
    print(tail_log() or "（日志为空）")
    return False


def main() -> int:
    if not PACKAGE_PYTHON.is_file() or not SERVE_PY.is_file():
        log("便携包不完整：缺少 python\\python\\python.exe 或 app\\backend\\serve.py")
        return 1

    port = read_port()
    (ROOT / "data" / "uploads").mkdir(parents=True, exist_ok=True)
    (ROOT / "logs").mkdir(parents=True, exist_ok=True)

    if health_ok(port):
        log(f"服务已在运行：http://127.0.0.1:{port}/")
        open_browser(port)
        return 0

    if port_in_use(port):
        alt = find_free_port(port)
        if alt is None:
            log(f"端口 {port} 已被其他程序占用，且未找到可用备用端口。")
            log(r"请修改 config\chatroom.env 中的 PORT 后重试。")
            return 1
        log(f"端口 {port} 已被其他程序占用，自动改用端口 {alt}。")
        port = alt

    write_env(port)
    if ensure_firewall(port):
        FIREWALL_MARKER.write_text("ok", encoding="ascii")
    else:
        # 非管理员时防火墙规则加不上是正常情况：仍写标记，避免下次再弹 UAC。
        FIREWALL_MARKER.write_text("skipped", encoding="ascii")
        log("未添加防火墙规则；本机可正常使用，局域网访问需管理员手动放行该端口。")

    if not start_service(port):
        return 1

    ip = lan_ip()
    log("")
    log("启动成功。")
    log(f"本机访问：http://127.0.0.1:{port}/")
    if ip != "127.0.0.1":
        log(f"局域网访问：http://{ip}:{port}/")
    log(r"停止服务：双击 stop.bat；配置：config\chatroom.env；日志：logs\server.log")
    open_browser(port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
