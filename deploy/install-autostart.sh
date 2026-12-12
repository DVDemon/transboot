#!/bin/bash
# Установка автозапуска UI (графическая сессия) и ярлыка на рабочем столе.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$HOME/.config/autostart"
cp "$HERE/transbot-ui.desktop" "$HOME/.config/autostart/transbot-ui.desktop"
cp "$HERE/transbot-ui-launcher.desktop" "$HOME/Desktop/transbot-ui.desktop"
chmod +x "$HOME/.config/autostart/transbot-ui.desktop" "$HOME/Desktop/transbot-ui.desktop"
echo "автозапуск UI установлен:"
echo "  $HOME/.config/autostart/transbot-ui.desktop"
echo "  $HOME/Desktop/transbot-ui.desktop"
