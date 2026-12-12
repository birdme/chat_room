#!/usr/bin/env bash
# 内网聊天室 Linux 便携版启动脚本
set -u
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8
export PYTHONDONTWRITEBYTECODE=1

if [ ! -x "runtime/python/bin/python3.12" ]; then
    echo "[ChatRoom] Portable package is incomplete: runtime/python/bin/python3.12 missing."
    exit 1
fi

exec ./runtime/python/bin/python3.12 ./portable_start.py

