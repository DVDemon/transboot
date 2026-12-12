#!/bin/bash
# Открывает веб-пульт Transbot в браузере на экране робота.
# Используется автозапуском графической сессии и ярлыком на рабочем столе.
set -e

URL="${TRANSBOT_UI_URL:-http://127.0.0.1:8000/}"

# ждём, пока backend ответит (после логина стек поднимается не мгновенно)
for _ in $(seq 1 60); do
    if curl -sf -o /dev/null --max-time 2 http://127.0.0.1:8000/api/health; then
        break
    fi
    sleep 2
done

# --disable-gpu обязателен: с аппаратным GL Chromium на Jetson падает
# ("Can't initialize nvrm channel" + stack smashing), рендер идёт через SwiftShader.
exec chromium-browser \
    --disable-gpu \
    --password-store=basic \
    --disable-session-crashed-bubble \
    --hide-crash-restore-bubble \
    --noerrdialogs \
    --disable-infobars \
    --new-window "$URL" \
    --window-size=1600,1000 \
    --window-position=40,40 \
    --no-first-run \
    --no-default-browser-check \
    --disable-features=Translate
