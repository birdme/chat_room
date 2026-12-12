"""内网聊天室 Windows 卸载程序。"""
from __future__ import annotations

import argparse
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

SERVICE_NAME = "ChatRoom"
APP_TITLE = "内网聊天室"
DEFAULT_DIR = r"C:\ChatRoom"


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
            raise SystemExit("已取消管理员授权，卸载未开始。")
        raise SystemExit("无法获取管理员权限，请右键 uninstall.bat 选择“以管理员身份运行”。")
    if not info.hProcess:
        raise SystemExit("无法启动管理员卸载进程。")
    try:
        ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, -1)
        exit_code = ctypes.c_ulong(1)
        ctypes.windll.kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(exit_code))
    finally:
        ctypes.windll.kernel32.CloseHandle(info.hProcess)
    raise SystemExit(exit_code.value)


def run(args, timeout: int = 90):
    return subprocess.run(
        [str(item) for item in args],
        timeout=timeout,
        capture_output=True,
        text=True,
        encoding="mbcs",
        errors="replace",
    )


def service_exists() -> bool:
    return run(["sc", "query", SERVICE_NAME]).returncode == 0


def stop_and_remove_service(target: Path) -> None:
    if not service_exists():
        return
    nssm = target / "tools" / "nssm.exe"
    log("正在停止并移除 Windows 服务 ...")
    if nssm.is_file():
        run([nssm, "stop", SERVICE_NAME])
        time.sleep(3)
        run([nssm, "remove", SERVICE_NAME, "confirm"])
    else:
        run(["sc", "stop", SERVICE_NAME])
        time.sleep(3)
        run(["sc", "delete", SERVICE_NAME])


def stop_running_processes(target: Path) -> None:
    script = str(target / "app" / "backend" / "serve.py").replace("'", "''")
    root = str(target).replace("'", "''")
    current = os.getpid()
    parent = os.getppid()
    command = (
        f"$script='{script}'; $root='{root}'; $skip=@({current},{parent}); "
        "Get-CimInstance Win32_Process | "
        "Where-Object { $skip -notcontains $_.ProcessId -and $_.Name -eq 'python.exe' -and $_.ExecutablePath -and "
        "( $_.CommandLine.Contains($script) -or ($_.ExecutablePath -and "
        "$_.ExecutablePath.StartsWith($root, [System.StringComparison]::OrdinalIgnoreCase)) ) } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    )
    run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command], timeout=60)


def remove_firewall() -> None:
    script = (
        "Get-NetFirewallRule -DisplayName 'ChatRoom*' -ErrorAction SilentlyContinue | "
        "Remove-NetFirewallRule -ErrorAction SilentlyContinue"
    )
    run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], timeout=60)


def remove_shortcuts() -> None:
    desktop = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"
    start_menu = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    for path in (
        desktop / f"{APP_TITLE}.url",
        start_menu / f"{APP_TITLE}.url",
        desktop / f"启动{APP_TITLE}.lnk",
        start_menu / APP_TITLE / f"启动{APP_TITLE}.lnk",
    ):
        try:
            path.unlink()
        except FileNotFoundError:
            pass
    shutil.rmtree(start_menu / APP_TITLE, ignore_errors=True)


def confirm(text: str, default: bool = False) -> bool:
    if not sys.stdin or not sys.stdin.isatty():
        return default
    suffix = "Y/n" if default else "y/N"
    try:
        value = input(f"{text} [{suffix}]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        raise SystemExit(130)
    if not value:
        return default
    return value in {"y", "yes"}


def schedule_delete(path: Path) -> None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    temp_root = Path(tempfile.gettempdir())
    cleanup = temp_root / f"chatroom-cleanup-{os.getpid()}.cmd"
    cleanup.write_text(
        "@echo off\r\n"
        f'set "TARGET={path}"\r\n'
        "for /l %%i in (1,1,40) do (\r\n"
        '  if not exist "%TARGET%" exit /b 0\r\n'
        "  ping 127.0.0.1 -n 2 >nul\r\n"
        '  rmdir /s /q "%TARGET%" >nul 2>nul\r\n'
        ")\r\n"
        "exit /b 0\r\n",
        encoding="ascii",
        newline="",
    )
    subprocess.Popen(
        ["cmd.exe", "/c", str(cleanup)],
        cwd=str(temp_root),
        creationflags=flags,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def target_runs_this_copy(args) -> bool:
    try:
        target = Path(args.dir).expanduser().resolve() if args.dir else Path(DEFAULT_DIR)
        return target in Path(sys.executable).resolve().parents
    except Exception:
        return False


def uninstall(args) -> int:
    if target_runs_this_copy(args):
        try:
            os.chdir(tempfile.gettempdir())
        except OSError:
            pass
    if not is_admin():
        elevate()

    target = Path(args.dir).expanduser().resolve() if args.dir else Path(DEFAULT_DIR)
    if not target.is_dir():
        raise SystemExit(f"安装目录不存在: {target}")

    log(f"准备卸载: {target}")
    if not args.yes and not confirm("确定要卸载内网聊天室吗？"):
        log("已取消。")
        return 0

    purge = args.purge_data
    if not args.yes and not purge:
        purge = confirm("是否同时删除聊天记录与上传文件（不可恢复）？", default=False)

    stop_and_remove_service(target)
    stop_running_processes(target)
    remove_firewall()
    remove_shortcuts()

    data_dir = target / "data"
    kept_dir = None
    if data_dir.is_dir():
        if purge:
            log("将删除全部聊天数据。")
        else:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            kept_dir = target.parent / f"ChatRoom-data-{stamp}"
            try:
                shutil.move(str(data_dir), str(kept_dir))
                log(f"聊天数据已保留: {kept_dir}")
            except Exception as exc:
                log(f"警告：保留数据失败，将原样留在安装目录。{exc}")
                kept_dir = None

    log("正在删除程序文件 ...")
    running_from_target = False
    try:
        running_from_target = target in Path(sys.executable).resolve().parents
    except Exception:
        pass
    deferred = running_from_target
    for child in list(target.iterdir()):
        if deferred and child.name == "python":
            continue
        if child.name == "data" and kept_dir is None and data_dir.is_dir():
            continue
        try:
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
        except Exception:
            pass

    for leftover in ("uninstall.py", "uninstall.bat"):
        if deferred:
            break
        try:
            (target / leftover).unlink()
        except Exception:
            pass
    if deferred:
        schedule_delete(target)
    else:
        try:
            target.rmdir()
        except OSError:
            schedule_delete(target)

    log("卸载完成。")
    if kept_dir:
        log(f"数据备份目录: {kept_dir}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="内网聊天室卸载程序")
    parser.add_argument("--dir", help="安装目录，默认 C:\\ChatRoom")
    parser.add_argument("--yes", action="store_true", help="不再询问")
    parser.add_argument("--purge-data", action="store_true", help="同时删除聊天数据")
    args = parser.parse_args()
    return uninstall(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
