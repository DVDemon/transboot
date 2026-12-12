#!/bin/bash
# Запуск backend'а (FastAPI + roslibpy). Используется transbot-backend.service.
set -e

cd /home/jetson/src/backend

export ROSBRIDGE_HOST=127.0.0.1
export ROSBRIDGE_PORT=9090
export API_HOST="${API_HOST:-0.0.0.0}"
export API_PORT="${API_PORT:-8000}"

# ждём, пока поднимется rosbridge
for _ in $(seq 1 60); do
    if (echo > /dev/tcp/127.0.0.1/9090) >/dev/null 2>&1; then
        break
    fi
    sleep 2
done

exec /usr/bin/python3 -m uvicorn app.main:app --host "$API_HOST" --port "$API_PORT" --no-access-log
