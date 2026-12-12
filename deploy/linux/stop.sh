#!/usr/bin/env bash
# 内网聊天室 Linux 便携版停止脚本
set -u
cd "$(dirname "$0")" || exit 1

pid_file="logs/server.pid"
if [ ! -f "$pid_file" ]; then
    echo "[ChatRoom] ChatRoom is not running (logs/server.pid not found)."
    exit 0
fi

pid="$(cat "$pid_file" 2>/dev/null)"
if [ -z "${pid:-}" ] || ! kill -0 "$pid" 2>/dev/null; then
    echo "[ChatRoom] ChatRoom is not running."
    rm -f "$pid_file"
    exit 0
fi

kill -TERM "$pid" 2>/dev/null
for _ in $(seq 1 30); do
    if ! kill -0 "$pid" 2>/dev/null; then
        break
    fi
    sleep 0.5
done
if kill -0 "$pid" 2>/dev/null; then
    echo "[ChatRoom] Graceful shutdown timed out, sending SIGKILL."
    kill -KILL "$pid" 2>/dev/null
fi
rm -f "$pid_file"
echo "[ChatRoom] ChatRoom stopped."

