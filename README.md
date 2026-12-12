# Transbot — система управления роботом

Приложение на борту робота Yahboom Transbot (Jetson Nano, ROS Melodic): backend на Python,
frontend на React. Управление и мониторинг по сети, без провода.

* Архитектура — [docs/architecture.md](docs/architecture.md)
* Железо (что реально стоит) — [docs/hardware.md](docs/hardware.md)
* Журналы работ — [ops/](ops/)

## Оформление

Темы — светлая и тёмная, по умолчанию берётся системная (`prefers-color-scheme`).
Переключатель в шапке, выбор запоминается. Для закладок можно зафиксировать тему:
`http://<ip>/?theme=dark` или `?theme=light`.

Палитра и типографика взяты из [docs/design-reference.html](docs/design-reference.html)
(фирменный синий `#0271FF`, радиус 12px); шапка с брендингом МАИ сознательно не повторяется.

## Что показывает дашборд

* **камера (RGB)** и **глубина** — WebRTC (H.264, аппаратное кодирование, через MediaMTX),
  во вкладках: кодируется только тот поток, который открыт; поворот камеры — ±45° от «прямо»;
* **лидар** — 2D-карта скана с адаптивным масштабом;
* **телеметрия** — напряжение, скорость, поза, частота лидара, версия прошивки.

## Структура

```
backend/            FastAPI + roslibpy (мост в ROS через rosbridge)
frontend/           React 18 + Vite + TypeScript (собирается в dist/)
ros/transbot_extra/ ROS-пакет: TF лидара/камеры, watchdog команд движения
ros/transbot_media/ медиа-сервис: глубина из ROS + RGB из MJPEG -> H.264 -> RTSP
ros/ws/             отдельный catkin-воркспейс под transbot_extra
deploy/             systemd-юниты и скрипты запуска
docs/               архитектура и описание платформы
ops/                журналы работ, бэкапы
```

## Как это работает

```
браузер ──HTTP/WS──▶ backend :8000 ──roslibpy──▶ rosbridge :9090 ──▶ ROS
                          └──MJPEG-прокси──▶ web_video_server :8080
```

rosbridge слушает **только localhost**, наружу открыт единственный API (порт 8000).
Причина — в Python 3 на этой машине не работают `tf2_ros` и `tf.transformations`
(собраны под Python 2.7): см. D1 в архитектуре.

## Как подключиться

Приложение доступно с любой машины в той же сети:

| Адрес | Когда |
|---|---|
| **http://192.168.1.93/** | основной, WiFi MTS (сейчас) |
| http://transbot.local/ | то же по имени (mDNS), IP может меняться |
| http://192.168.1.92/ | если подключён Ethernet-кабель |
| http://<ip>:8000/ | напрямую, без редиректа с 80-го порта |

Порт 80 прозрачно перенаправляется на 8000 (`transbot-web-redirect.service`), поэтому
порт в адресе указывать не обязательно. Проверено с внешнего клиента: `200` на `/` и `/api/state`;
rosbridge `:9090` снаружи закрыт.

## Быстрый старт

Всё уже поднято как systemd-сервисы:

```bash
systemctl status rosbridge transbot-extra transbot-backend transbot-firewall

curl -s localhost:8000/api/health | python3 -m json.tool
open http://<ip-робота>:8000/          # SPA
```

## Разработка

Backend (Python 3.6):

```bash
cd backend
python3 -m pip install --user -r requirements.txt
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Frontend (Node 16 в `/opt/node16`, системный Node 8 не трогаем):

```bash
cd frontend
export PATH=/opt/node16/bin:$PATH
npm install
npm run build      # результат в dist/, его раздаёт backend
npm run dev        # dev-сервер с прокси на :8000
```

ROS-пакет (нужен пересбор после правок):

```bash
cd ros/ws
source /opt/ros/melodic/setup.bash
catkin_make install
```

## Автозапуск

| Что | Где | Как включить |
|---|---|---|
| rosbridge, extra-слой, backend, firewall, редирект 80→8000 | systemd (`enabled`) | `sudo systemctl enable --now rosbridge transbot-extra transbot-backend transbot-firewall transbot-web-redirect` |
| видео: MediaMTX + media-слой (глубина + публикация RTSP) | systemd (`enabled`) | `sudo systemctl enable --now transbot-mediamtx transbot-media` |
| гашение неиспользуемых узлов вендора | systemd (`enabled`) | `sudo systemctl enable --now transbot-trim` |
| Пульт в браузере на экране робота (**отключён**) | `~/.config/autostart/transbot-ui.desktop.disabled` | `./deploy/install-autostart.sh` |
| Ярлык на рабочем столе | `~/Desktop/transbot-ui.desktop` | он же |

Проверено: после перезагрузки робота весь стек поднимается сам, окно пульта открывается
после логина в графическую сессию. Chromium запускается с `--disable-gpu` — с аппаратным GL
на Jetson он падает (`Can't initialize nvrm channel`).

⚠️ Локальное окно браузера **отключено по умолчанию**: на Jetson Nano декодирование двух
H.264-потоков (RGB + глубина) в софтверном режиме вместе с ROS-стеком упирается в CPU и
рвёт поток глубины. Смотреть надо с ноутбука — там всё работает. Включить обратно:

```bash
rm ~/.config/autostart/transbot-ui.desktop   # ярлык на рабочем столе останется
```

## Порты

| Порт | Что | Доступ |
|---|---|---|
| **80** | редирект на 8000 (короткий адрес) | LAN |
| 8000 | backend + SPA | LAN |
| 8080 | `web_video_server` (MJPEG) | LAN |
| 6500 | штатное Flask-приложение Yahboom | LAN |
| 9090 | rosbridge | только localhost (iptables) |
| 11311 | ROS Master | LAN |
