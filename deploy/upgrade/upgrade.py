r"""内网聊天室 Windows 升级程序。

只替换程序文件，保留 config\、data\、logs\ 以及现有端口配置。
运行前会自动停止旧服务，并将原 app\ 备份到 backups\upgrade-<时间>\。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

APP_TITLE = "内网聊天室"
PACKAGE_ROOT = Path(__file__).resolve().parent
PAYLOAD_APP = PACKAGE_ROOT / "app"
PORTABLE_PAYLOAD = PACKAGE_ROOT / "portable"
INSTALLED_PAYLOAD = PACKAGE_ROOT / "installed"
VERSION_FILE = PACKAGE_ROOT / "VERSION"
PORTABLE_LAUNCHERS = (
    "portable_start.py",
    "start.bat",
    "stop.bat",
    "stop.ps1",
    "README.txt",
)
INSTALLED_SCRIPTS = (
    "install.py",
    "install.bat",
    "uninstall.py",
    "uninstall.bat",
)


def log(message: str = "") -> None:
    print(f"[{APP_TITLE}] {message}", flush=True)


def read_version() -> str:
    try:
        version = VERSION_FILE.read_text(encoding="utf-8-sig").strip()
    except OSError as exc:
        raise SystemExit(f"升级包不完整，无法读取 VERSION: {exc}") from exc
    if not version:
        raise SystemExit("升级包中的 VERSION 为空。")
    return version


def is_admin() -> bool:
    if os.name != "nt":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate(target: Path) -> None:
    script = Path(__file__).resolve()
    params = " ".join(
        f'"{item}"' for item in [str(script), "--dir", str(target), "--elevated"]
    )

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
        if ctypes.windll.kernel32.GetLastError() == 1223:
            raise SystemExit("已取消管理员授权，升级未开始。")
        raise SystemExit("无法获取管理员权限，请右键 upgrade.bat 选择“以管理员身份运行”。")
    if not info.hProcess:
        raise SystemExit("无法启动管理员升级进程。")
    try:
        ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, -1)
        exit_code = ctypes.c_ulong(1)
        ctypes.windll.kernel32.GetExitCodeProcess(
            info.hProcess, ctypes.byref(exit_code)
        )
    finally:
        ctypes.windll.kernel32.CloseHandle(info.hProcess)
    raise SystemExit(exit_code.value)


def target_writable(target: Path) -> bool:
    probe = target / f".upgrade_probe_{os.getpid()}"
    try:
        probe.write_text("ok", encoding="ascii")
        probe.unlink()
        return True
    except OSError:
        return False


def looks_like_install(path: Path) -> bool:
    if path.resolve() == PACKAGE_ROOT:
        return False
    if not (path / "app" / "backend" / "serve.py").is_file():
        return False
    if not (path / "app" / "web" / "index.html").is_file():
        return False
    return (
        (path / "data").is_dir()
        or (path / "config" / "chatroom.env").is_file()
        or (path / ".chatroom_install").is_file()
    )


def discover_candidates() -> list[Path]:
    candidates: list[Path] = []
    for path in (
        Path.cwd(),
        PACKAGE_ROOT.parent,
        Path(r"C:\ChatRoom"),
    ):
        if looks_like_install(path) and path not in candidates:
            candidates.append(path)
    parent = PACKAGE_ROOT.parent
    try:
        children = sorted(parent.iterdir(), key=lambda item: item.name.lower())
    except OSError:
        children = []
    for child in children:
        if (
            child.is_dir()
            and child.name.lower().startswith("chatroom")
            and looks_like_install(child)
            and child not in candidates
        ):
            candidates.append(child)
    return candidates


def choose_target(raw: str | None) -> Path:
    if raw:
        target = Path(raw).expanduser().resolve()
    else:
        candidates = discover_candidates()
        default = candidates[0] if candidates else Path(r"C:\ChatRoom")
        if not sys.stdin or not sys.stdin.isatty():
            target = default
        else:
            suffix = f" [{default}]" if default else ""
            value = input(f"安装目录{suffix}: ").strip()
            target = Path(value or default).expanduser().resolve()
    if not looks_like_install(target):
        raise SystemExit(
            f"目录 {target} 不是可识别的内网聊天室安装目录。"
            "\n请确认其中存在 app\\backend\\serve.py、app\\web\\index.html 和 data\\。"
        )
    return target


def current_version(target: Path) -> str:
    version_file = target / "VERSION"
    if version_file.is_file():
        try:
            value = version_file.read_text(encoding="utf-8-sig").strip()
            if value:
                return value
        except OSError:
            pass
    marker = target / ".chatroom_install"
    if marker.is_file():
        try:
            return str(json.loads(marker.read_text(encoding="utf-8-sig")).get("version", ""))
        except (OSError, ValueError):
            pass
    return ""


def stop_service(target: Path) -> None:
    script = str(target / "app" / "backend" / "serve.py").replace("'", "''")
    current_pid = os.getpid()
    command = (
        f"$script='{script}'; $self={current_pid}; "
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -eq 'python.exe' -and $_.ProcessId -ne $self "
        "-and $_.CommandLine -and $_.CommandLine.Contains($script) } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    )
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            command,
        ],
        capture_output=True,
        text=True,
        encoding="mbcs",
        errors="replace",
        timeout=60,
    )
    if result.returncode != 0:
        raise SystemExit(
            "停止旧服务失败："
            + (result.stderr or result.stdout or f"exit {result.returncode}").strip()
        )
    time.sleep(2)


def copy_tree(source: Path, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
    )


def backup_install(target: Path, stamp: str) -> Path:
    backup = target / "backups" / f"upgrade-{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    copy_tree(target / "app", backup / "app")
    for name in ("VERSION", ".chatroom_install", *PORTABLE_LAUNCHERS):
        source = target / name
        if source.is_file():
            shutil.copy2(source, backup / name)
    (backup / "backup.json").write_text(
        json.dumps(
            {
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "source_version": current_version(target),
                "target_version": read_version(),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return backup


def replace_app(target: Path, stamp: str) -> None:
    new_app = target / f".upgrade-app-new-{stamp}"
    old_app = target / f".upgrade-app-old-{stamp}"
    try:
        copy_tree(PAYLOAD_APP, new_app)
        (target / "app").rename(old_app)
        try:
            # 直接复制到最终目录：刚创建的目录偶尔会被杀毒/索引服务短暂占用，
            # 复制比“新建目录后改名”更稳。失败时删除半成品并恢复旧 app。
            copy_tree(new_app, target / "app")
        except Exception:
            shutil.rmtree(target / "app", ignore_errors=True)
            old_app.rename(target / "app")
            raise
    except Exception:
        shutil.rmtree(new_app, ignore_errors=True)
        if not (target / "app").exists() and old_app.exists():
            old_app.rename(target / "app")
        raise
    shutil.rmtree(old_app, ignore_errors=True)
    shutil.rmtree(new_app, ignore_errors=True)


def copy_release_files(target: Path, version: str) -> bool:
    portable = (target / "portable_start.py").is_file()
    if portable:
        for name in PORTABLE_LAUNCHERS:
            source = PORTABLE_PAYLOAD / name
            if not source.is_file():
                raise SystemExit(f"升级包不完整，缺少 portable\\{name}")
            shutil.copy2(source, target / name)
    else:
        for name in INSTALLED_SCRIPTS:
            source = INSTALLED_PAYLOAD / name
            if source.is_file():
                shutil.copy2(source, target / name)

    for name in ("LICENSE", "THIRD-PARTY-NOTICES.md"):
        source = PACKAGE_ROOT / name
        if source.is_file():
            shutil.copy2(source, target / name)
    (target / "VERSION").write_text(version + "\n", encoding="ascii", newline="\n")

    marker = target / ".chatroom_install"
    if marker.is_file():
        try:
            data = json.loads(marker.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            data = {}
        data["version"] = version
        data["upgraded_at"] = datetime.now().isoformat(timespec="seconds")
        marker.write_text(
            json.dumps(data, ensure_ascii=False),
            encoding="utf-8",
        )
    return portable


def verify(target: Path, version: str) -> None:
    required = (
        target / "app" / "backend" / "serve.py",
        target / "app" / "web" / "index.html",
        target / "VERSION",
    )
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise SystemExit("升级后校验失败，缺少文件:\n  " + "\n  ".join(missing))
    actual = target.joinpath("VERSION").read_text(encoding="utf-8-sig").strip()
    if actual != version:
        raise SystemExit(f"升级后版本校验失败：期望 {version}，实际 {actual}")


def main() -> int:
    parser = argparse.ArgumentParser(description="内网聊天室离线升级程序")
    parser.add_argument("--dir", help="聊天室安装目录，例如 C:\\ChatRoom")
    parser.add_argument("--force", action="store_true", help="版本相同时仍重新覆盖程序")
    parser.add_argument("--elevated", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    version = read_version()
    if not PAYLOAD_APP.is_dir():
        raise SystemExit("升级包不完整，缺少 app\\ 目录。")
    target = choose_target(args.dir)
    old_version = current_version(target)

    log(f"升级目录: {target}")
    log(f"版本: {old_version or '未知'} -> {version}")
    if old_version == version and not args.force:
        log("当前已经是该版本，无需升级。如需修复程序文件，请加 --force。")
        return 0

    if not target_writable(target):
        if args.elevated:
            raise SystemExit("管理员权限下仍无法写入安装目录，请检查目录权限。")
        if os.name != "nt":
            raise SystemExit("当前用户无权写入安装目录。")
        log("需要管理员权限，正在请求提权 ...")
        elevate(target)

    log("正在停止旧服务 ...")
    stop_service(target)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log("正在备份原程序 ...")
    backup = backup_install(target, stamp)
    log(f"备份目录: {backup}")

    log("正在替换程序文件 ...")
    replace_app(target, stamp)
    portable = copy_release_files(target, version)
    verify(target, version)

    log("")
    log("升级完成。")
    log(f"运行模式: {'便携版' if portable else '安装版'}")
    log("配置文件、聊天数据库和上传文件均未改动。")
    log("请重新运行 start.bat 启动服务。")
    log(f"如需回滚，可将 {backup / 'app'} 覆盖回 {target / 'app'}。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
