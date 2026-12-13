"""内网聊天室 Windows 离线安装程序。

由 install.bat 以管理员权限调用。脚本只依赖 Python 标准库，不访问网络。
默认安装到 C:\\ChatRoom，安装后通过 start.bat 手工启动，不注册系统服务。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

LEGACY_SERVICE_NAME = "ChatRoom"
APP_TITLE = "内网聊天室"
VERSION = "1.1.0"
DEFAULT_DIR = r"C:\ChatRoom"
DEFAULT_PORT = 8000
FIREWALL_RULE = "ChatRoom (TCP {port})"
EXCLUDED_DIRS = {"__pycache__", ".pytest_cache", ".vscode"}
MARKER_NAME = ".chatroom_install"


def log(message: str = "") -> None:
    print(f"[{APP_TITLE}] {message}", flush=True)


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate() -> None:
    script = Path(__file__).resolve()
    params = " ".join(f'"{item}"' for item in [str(script), *sys.argv[1:]])

    class ShellExecuteInfoW(ctypes.Structure):
        _fields_ = [
            ("cbSize", ctypes.c_ulong),
            ("fMask", ctypes.c_ulong),
            ("hwnd", ctypes.c_void_p),
            ("lpVerb", ctypes.c_wchar_p),
            ("lpFile", ctypes.c_wchar_p),
            ("lpParameters", ctypes.c_wchar_p),
            ("lpDirectory", ctypes.c_wchar_p),
            ("nShow", ctypes.c_int),
            ("hInstApp", ctypes.c_void_p),
            ("lpIDList", ctypes.c_void_p),
            ("lpClass", ctypes.c_wchar_p),
            ("hkeyClass", ctypes.c_void_p),
            ("dwHotKey", ctypes.c_ulong),
            ("hIcon", ctypes.c_void_p),
            ("hProcess", ctypes.c_void_p),
        ]

    info = ShellExecuteInfoW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x00000040  # SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = sys.executable
    info.lpParameters = params
    info.lpDirectory = str(script.parent)
    info.nShow = 1
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        error = ctypes.windll.kernel32.GetLastError()
        if error == 1223:
            raise SystemExit("已取消管理员授权，安装未开始。")
        raise SystemExit("无法获取管理员权限，请右键 install.bat 选择“以管理员身份运行”。")
    if not info.hProcess:
        raise SystemExit("无法启动管理员安装进程。")
    try:
        ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, -1)
        exit_code = ctypes.c_ulong(1)
        ctypes.windll.kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(exit_code))
    finally:
        ctypes.windll.kernel32.CloseHandle(info.hProcess)
    raise SystemExit(exit_code.value)


def run(args, check: bool = False, timeout: int = 120):
    return subprocess.run(
        [str(item) for item in args],
        check=check,
        timeout=timeout,
        capture_output=True,
        text=True,
        encoding="mbcs",
        errors="replace",
    )


def prompt(text: str, default: str) -> str:
    if not sys.stdin or not sys.stdin.isatty():
        return default
    try:
        value = input(f"{text} [{default}]: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise SystemExit(130)
    return value or default


def normalize_port(value: str) -> int:
    try:
        port = int(str(value).strip())
    except ValueError as exc:
        raise SystemExit(f"端口必须是数字: {value}") from exc
    if not 1 <= port <= 65535:
        raise SystemExit(f"端口超出范围: {port}")
    return port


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


def remove_legacy_service(target: Path) -> None:
    """升级旧版本时清理此前注册的 Windows 服务。"""
    if run(["sc", "query", LEGACY_SERVICE_NAME]).returncode != 0:
        return
    log("检测到旧版 Windows 服务，正在停止并移除 ...")
    nssm = target / "tools" / "nssm.exe"
    if nssm.is_file():
        run([nssm, "stop", LEGACY_SERVICE_NAME], timeout=90)
        time.sleep(2)
        run([nssm, "remove", LEGACY_SERVICE_NAME, "confirm"], timeout=60)
    else:
        run(["sc", "stop", LEGACY_SERVICE_NAME], timeout=90)
        time.sleep(2)
        run(["sc", "delete", LEGACY_SERVICE_NAME], timeout=60)


def stop_running_processes(target: Path) -> None:
    """停止从当前安装目录手工启动的 Python 进程。"""
    script = str(target / "app" / "backend" / "serve.py").replace("'", "''")
    command = (
        f"$script='{script}'; "
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -and $_.CommandLine.Contains($script) } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    )
    run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command], timeout=60)


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("0.0.0.0", port))
        except OSError:
            return False
    return True


def copy_tree(source: Path, target: Path, ignore_names: set[str]) -> None:
    def ignore(directory, names):
        return [name for name in names if name in ignore_names or name.endswith(".pyc")]

    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target, ignore=ignore)


def find_bundle_root() -> Path:
    root = Path(__file__).resolve().parent
    required = [root / "app" / "backend" / "serve.py", root / "app" / "web" / "index.html", root / "python" / "python" / "python.exe"]
    missing = [str(item) for item in required if not item.is_file()]
    if missing:
        raise SystemExit("安装包不完整，缺少文件:\n  " + "\n  ".join(missing))
    return root


def default_secret() -> str:
    return secrets.token_urlsafe(48)


def write_env(path: Path, target: Path, port: int) -> dict:
    existing = parse_env(path)
    values = {
        "HOST": "0.0.0.0",
        "PORT": str(port),
        "DEBUG": "false",
        "DATABASE_URL": f"sqlite:///{target.as_posix()}/data/chat.db",
        "SECRET_KEY": existing.get("SECRET_KEY") or default_secret(),
        "ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": existing.get("ACCESS_TOKEN_EXPIRE_MINUTES", "240"),
        "ALLOWED_ORIGINS": f'["http://127.0.0.1:{port}","http://localhost:{port}"]',
        "UPLOAD_DIR": f"{target.as_posix()}/data/uploads",
        "MAX_UPLOAD_SIZE": existing.get("MAX_UPLOAD_SIZE", "104857600"),
        "SERVE_FRONTEND": "true",
        "FRONTEND_DIST": f"{target.as_posix()}/app/web",
        "ENABLE_DOCS": existing.get("ENABLE_DOCS", "false"),
    }
    lines = [
        "# 内网聊天室服务配置（由安装程序生成）",
        "# 修改后需重启 ChatRoom 服务生效；SECRET_KEY 不要随意更换。",
    ]
    for key, value in values.items():
        lines.append(f"{key}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    os.replace(temp, path)
    return values


def write_launchers(target: Path, port: int) -> None:
    start_vbs = f"""Dim shell, fso, root, exe, script, ok, i
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
exe = root & "\\python\\python\\python.exe"
script = root & "\\app\\backend\\serve.py"
If Not fso.FileExists(exe) Then
    MsgBox "安装目录不完整，缺少 python\\python\\python.exe", 16, "{APP_TITLE}"
    WScript.Quit 1
End If

Function Healthy()
    Dim req
    Healthy = False
    On Error Resume Next
    Set req = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    req.setTimeouts 1000, 1000, 1000, 1000
    req.open "GET", "http://127.0.0.1:{port}/api/health", False
    req.send
    If Err.Number = 0 Then
        If req.status = 200 Then Healthy = True
    End If
    Err.Clear
    On Error GoTo 0
End Function

If Not Healthy() Then
    shell.CurrentDirectory = root
    shell.Run Chr(34) & exe & Chr(34) & " " & Chr(34) & script & Chr(34), 0, False
    ok = False
    For i = 1 To 90
        WScript.Sleep 1000
        If Healthy() Then
            ok = True
            Exit For
        End If
    Next
    If Not ok Then
        MsgBox "服务启动失败，请检查安装目录下的 logs 目录。", 16, "{APP_TITLE}"
        WScript.Quit 1
    End If
End If
shell.Run "http://127.0.0.1:{port}/", 1, False
"""
    start_bat = f"""@echo off
cd /d "%~dp0"
if not exist "python\\python\\python.exe" (
    echo Installation is incomplete: python\\python\\python.exe is missing.
    pause
    exit /b 1
)
start "" wscript.exe //nologo "%~dp0start.vbs"
"""
    stop_ps1 = """$root = [System.IO.Path]::GetFullPath($PSScriptRoot)
$found = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -eq 'python.exe' -and $_.ExecutablePath -and
    $_.ExecutablePath.StartsWith($root, [System.StringComparison]::OrdinalIgnoreCase)
}
if (-not $found) {
    Write-Host '内网聊天室未在运行。'
    exit 0
}
$found | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Write-Host '内网聊天室已停止。'
"""
    stop_bat = """@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop.ps1"
pause >nul
"""
    (target / "start.bat").write_text(start_bat, encoding="utf-8", newline="\r\n")
    (target / "start.vbs").write_text(start_vbs, encoding="utf-16", newline="\r\n")
    (target / "stop.bat").write_text(stop_bat, encoding="utf-8", newline="\r\n")
    (target / "stop.ps1").write_text(stop_ps1, encoding="utf-8-sig", newline="\r\n")


def write_readme(target: Path, port: int) -> None:
    content = f"""{APP_TITLE} 使用说明

启动：双击 start.bat（或桌面“{APP_TITLE}”快捷方式）。
      程序会在后台启动并自动打开浏览器，启动窗口可关闭。
停止：双击 stop.bat（或开始菜单中的“停止{APP_TITLE}”）。
访问：http://127.0.0.1:{port}/

配置文件：config\\chatroom.env（端口、SECRET_KEY 等，修改后需重启）
数据目录：data\\（聊天数据库与上传文件）
日志目录：logs\\
卸载：双击 uninstall.bat，或开始菜单中的“卸载{APP_TITLE}”。

注意：本程序不会注册 Windows 服务，也不会开机自动启动。
开源许可：本项目自身代码见 LICENSE（Apache-2.0）；内置 Python 运行时、
Python/npm 依赖等第三方组件的许可证与版权声明见 THIRD-PARTY-NOTICES.md。
"""
    (target / "README.txt").write_text(content, encoding="utf-8", newline="\r\n")


def configure_firewall(port: int) -> None:
    result = run([
        "netsh", "advfirewall", "firewall", "add", "rule",
        "name=ChatRoom (TCP %d)" % port,
        "dir=in", "action=allow", "protocol=TCP", "localport=%d" % port,
        "profile=domain,private",
    ])
    if result.returncode != 0:
        log("警告：防火墙规则添加失败，请手动放行 TCP %d。%s" % (port, (result.stderr or "").strip()))
    else:
        log("防火墙已放行 TCP %d（域/专用网络）。" % port)


def create_shortcuts(target: Path, port: int) -> None:
    try:
        desktop = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"
        start_menu = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        desktop.mkdir(parents=True, exist_ok=True)
        app_menu = start_menu / APP_TITLE
        app_menu.mkdir(parents=True, exist_ok=True)

        url_content = "[InternetShortcut]\r\nURL=http://127.0.0.1:%d/\r\nIconIndex=0\r\n" % port
        for folder in (desktop, app_menu):
            (folder / f"{APP_TITLE}.url").write_text(url_content, encoding="ascii", newline="")

        shortcuts = [
            (desktop / f"启动{APP_TITLE}.lnk", target / "start.bat"),
            (app_menu / f"启动{APP_TITLE}.lnk", target / "start.bat"),
        (app_menu / f"停止{APP_TITLE}.lnk", target / "stop.bat"),
            (app_menu / f"卸载{APP_TITLE}.lnk", target / "uninstall.bat"),
        ]
        parts = ["$w=New-Object -ComObject WScript.Shell;"]
        for link, program in shortcuts:
            parts.append(
                f"$s=$w.CreateShortcut('{link}');"
                f"$s.TargetPath='{program}';"
                f"$s.WorkingDirectory='{target}';"
                f"$s.IconLocation='{target / 'python' / 'python' / 'python.exe'},0';"
                "$s.Save();"
            )
        result = run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "".join(parts)], timeout=60)
        if result.returncode != 0:
            log("警告：快捷方式创建失败，可直接双击安装目录中的 start.bat。")
    except Exception as exc:
        log(f"警告：创建快捷方式失败（{exc}），可直接双击安装目录中的 start.bat。")


def looks_like_install(target: Path) -> bool:
    return (target / MARKER_NAME).is_file() or (target / "app" / "backend" / "serve.py").is_file()


def install(args) -> int:
    if not is_admin():
        elevate()

    bundle = find_bundle_root()
    target = Path(args.dir).expanduser().resolve() if args.dir else Path(DEFAULT_DIR)
    existing_env = parse_env(target / "config" / "chatroom.env")
    existing_port = normalize_port(existing_env.get("PORT", str(DEFAULT_PORT)))
    port = args.port if args.port else existing_port

    if not args.quiet:
        target = Path(prompt("安装目录", str(target))).expanduser().resolve()
        port = normalize_port(prompt("服务端口", str(port)))

    if target.exists() and any(target.iterdir()) and not looks_like_install(target):
        if not args.force:
            raise SystemExit(f"目录 {target} 已存在且非本程序安装目录，已停止。可使用 --force 覆盖。")

    log(f"安装目录: {target}")
    log(f"服务端口: {port}")
    remove_legacy_service(target)
    stop_running_processes(target)

    if not port_is_free(port):
        raise SystemExit(f"端口 {port} 已被其他程序占用，请更换端口后重试。")

    for folder in (target, target / "app", target / "config", target / "data", target / "logs"):
        folder.mkdir(parents=True, exist_ok=True)

    log("正在复制程序文件 ...")
    backend_src = bundle / "app" / "backend"
    copy_tree(backend_src / "app", target / "app" / "backend" / "app", EXCLUDED_DIRS)
    shutil.copy2(backend_src / "serve.py", target / "app" / "backend" / "serve.py")
    copy_tree(bundle / "app" / "web", target / "app" / "web", {"node_modules"})
    copy_tree(bundle / "python", target / "python", {"__pycache__"})
    for name in ("uninstall.py", "uninstall.bat", "install.py", "install.bat"):
        source = bundle / name
        if source.is_file():
            shutil.copy2(source, target / name)
    for name in ("LICENSE", "THIRD-PARTY-NOTICES.md"):
        source = bundle / name
        if source.is_file():
            shutil.copy2(source, target / name)
    (target / "data" / "uploads").mkdir(parents=True, exist_ok=True)
    values = write_env(target / "config" / "chatroom.env", target, port)
    (target / MARKER_NAME).write_text(
        json.dumps({"version": VERSION, "installed_at": datetime.now().isoformat(timespec="seconds"), "port": port}, ensure_ascii=False),
        encoding="utf-8",
    )
    write_launchers(target, port)
    write_readme(target, port)

    configure_firewall(port)
    create_shortcuts(target, port)

    log("")
    log("安装完成。")
    log(f"启动方式: 双击 {target / 'start.bat'}（或桌面快捷方式）")
    log(f"访问地址: http://127.0.0.1:{port}/")
    log(f"数据目录: {target / 'data'}")
    log(f"配置文件: {target / 'config' / 'chatroom.env'}")
    if args.open_browser:
        try:
            os.startfile(f"http://127.0.0.1:{port}/")
        except Exception:
            pass
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="内网聊天室离线安装程序")
    parser.add_argument("--dir", help="安装目录，默认 C:\\ChatRoom")
    parser.add_argument("--port", type=int, help="服务端口，默认 8000")
    parser.add_argument("--quiet", action="store_true", help="不询问任何参数")
    parser.add_argument("--force", action="store_true", help="允许覆盖非本程序创建的目录")
    parser.add_argument("--open-browser", action="store_true", help="安装完成后打开浏览器")
    parser.add_argument("--uninstall", action="store_true", help="执行卸载")
    args = parser.parse_args()

    if args.uninstall:
        uninstall_path = find_bundle_root() / "uninstall.py"
        command = [sys.executable, str(uninstall_path), "--yes"]
        if args.dir:
            command += ["--dir", args.dir]
        os.execv(sys.executable, command)
    return install(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
