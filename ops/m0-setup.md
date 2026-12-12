# Журнал работ: M0 — каркас (TF лидара, watchdog, rosbridge, backend, SPA)

**Дата:** 12.12.2026 · **Хост:** `Transbot` · **Исполнитель:** агент DSH

Цель M0 из [docs/architecture.md](../docs/architecture.md): убрать блокеры фазы 1 —
лидар без TF, отсутствие таймаута команд, отсутствие моста в ROS для Python 3.

## 1. Node.js для сборки frontend

Oфициальная сборка **Node 18** не запускается: требует `GLIBC_2.28`, а в Ubuntu 18.04 — **2.27**
(`node: /lib/aarch64-linux-gnu/libc.so.6: version 'GLIBC_2.28' not found`).
Взят **Node 16.20.2** (для Vite 4 достаточно), распакован в `/opt/node16`:

```bash
sudo tar -xJf node-v16.20.2-linux-arm64.tar.xz -C /opt/node16 --strip-components=1
export PATH=/opt/node16/bin:$PATH   # системный Node 8 не тронут
```

Проверено: `node v16.20.2`, `npm 8.19.4`.

## 2. ROS-пакет `transbot_extra`

Отдельный catkin-воркспейс `ros/ws` (штатный `transbot_ws` не трогаем), симлинк на пакет —
относительный, чтобы репозиторий был переносимым.

**Что закрывает:**

| Узел | Проблема, которую решает |
|---|---|
| `base_link_to_laser` / `base_link_to_camera` | у `/scan` `frame_id=laser`, но трансформа в TF не было → лидар не привязан к роботу |
| `cmd_vel_watchdog` | у драйвера **нет таймаута**: пропала связь → робот едет дальше |

**Watchdog:** подписан на `/cmd_vel_web`, ретранслирует в `/cmd_vel` с частотой 10 Гц;
если 0.3 с нет новых команд — публикует два нулевых Twist и замолкает.
Проверено на безопасном топике `/cmd_vel_test` (робот не двигался):

```
t=0.02 linear=0.10     # команда пришла
t=0.12 linear=0.10     # ретрансляция 10 Гц
t=0.22 linear=0.10
t=0.32 linear=0.00     # таймаут → стоп
t=0.32 linear=0.00
всего сообщений: 5     # дальше тишина
```

### Грабли, которые пришлось обойти

1. **`tf2_ros/static_transform_publisher` не принял позиционные аргументы** — кадры съехали
   (`parent="100"`). Использован проверенный на этой машине `tf/static_transform_publisher`
   (он же в штатном `astra_bringup.launch`). Проверено: `base_link→laser` = (0.0484, 0, 0.104).
2. **`catkin_make` не создаёт симлинки скриптов в devel.** Собираем `catkin_make install`
   и работаем из `ros/ws/install` (юниты source-ят именно его).
3. Скрипт должен быть исполняемым до сборки, иначе `catkin_install_python` его не подхватывает.

## 3. rosbridge

```bash
roslaunch rosbridge_server rosbridge_websocket.launch address:=127.0.0.1 port:=9090
```

* Параметр `address` узел **игнорирует** — слушает `0.0.0.0`. Поэтому доступ ограничен iptables:
  `INPUT -p tcp --dport 9090 ! -i lo -j DROP` (юнит `transbot-firewall.service`).
* В окружение сервиса добавлены штатные воркспейсы — иначе rosbridge не видит
  `transbot_msgs` и `/voltage`, `/edition` не подписываются.
* Биндим именно localhost: наружу торчит только backend (решение D6).

## 4. Backend

`FastAPI 0.75.2 + uvicorn 0.15.0 + roslibpy 1.1.0 + pydantic 1.9.2` (последние версии с py3.6).

```
backend/app/
├── config.py          настройки из окружения
├── deps.py            клиент, состояние, проверка токена
├── ros/client.py      roslibpy: подписки/публикации/сервисы
├── domain/state.py    агрегатор: батарея, поза, IMU, лидар
├── api/rest.py        /api/health, /api/state, /api/scan
└── main.py            приложение + раздача SPA
```

### Главная грабля: переподключение

В roslibpy 1.1.0 `Ros.on_ready()` регистрируется как **`once('ready')`** — срабатывает один раз.
Первая версия клиента из-за этого после перезапуска rosbridge оставалась без подписок.
Решение: постоянный слушатель фабрики `ros.on('ready', handler)`, который на **каждое**
подключение пересоздаёт `Topic`-объекты. Плюс отдельный поток логирует переходы связи.

Проверено рестартом rosbridge под работающим backend:

```
WARNING связь с rosbridge потеряна — переподключаюсь
INFO    rosbridge готов (подключение #2), подписок: 5
INFO    связь с rosbridge установлена
```

Данные возобновились: `voltage 12.0`, счётчики `scan/odom/voltage/imu` продолжили расти.

## 5. Frontend

React 18 + Vite 4 + TypeScript, экран телеметрии (опрос `/api/state` раз в секунду).
Собирается в `frontend/dist` и раздаётся backend’ом на том же порту:

```
GET  /              -> 200 (SPA)
GET  /api/state     -> 200 (живые данные)
```

## 6. systemd

| Юнит | Что | Проверка |
|---|---|---|
| `rosbridge.service` | rosbridge на localhost | active |
| `transbot-extra.service` | TF лидара + watchdog | active, 3 узла в `rosnode list` |
| `transbot-firewall.service` | DROP на 9090 для не-lo | active |
| `transbot-backend.service` | FastAPI + SPA | active, API отвечает |

Все ждут `rosmaster` (штатный стек стартует после логина в GUI), поэтому в скриптах запуска
есть цикл ожидания.

## 7. Итог M0

| Критерий | Статус |
|---|---|
| Node 16 + npm работают, системный Node 8 не задет | ✅ |
| TF `base_link→laser` доступен (`tf2 lookup OK`) | ✅ |
| Watchdog гасит движение по таймауту | ✅ (на `/cmd_vel_test`) |
| rosbridge на localhost, порт закрыт снаружи | ✅ проверено из сетевого namespace (внешний клиент): `:8000` → 200, `:9090` → 000 |
| `/api/state` отдаёт живые данные (вольтаж, лидар, поза, IMU) | ✅ |
| SPA раздаётся и открывается | ✅ (HTTP 200) |
| Стек переживает перезапуск rosbridge | ✅ |
| Стек переживает перезагрузку робота | ✅ проверено 22:29: после ребута все 4 юнита `active`, 24 узла, `voltage 11.9`, `scan 6.83 Гц`, `GET / -> 200`, TF `base_link→laser` на месте |

## 8. Что осталось на потом

* **API_TOKEN** сейчас пуст (авторизация выключена). Включается через `/etc/transbot/backend.env`
  (`API_TOKEN=...`) — и тогда нужен ввод токена в UI (M1).
* Команды движения/руки/света — M2/M3 (в backend пока только чтение).
* Проверить закрытость 9090 с другой машины в сети.
* `anyio` поднялся до 3.6.2 (зависимость fastapi) — конфликт с `jupyter-server`, если Jupyter
  понадобится на борту: ставить в отдельный venv.

## 9. Доступ по сети (проверка с внешнего клиента)

Проверялось из отдельного netns с veth (пакеты приходят не на `lo`, значит проходят через
iptables INPUT/NAT — то есть имитируют чужую машину в сети):

| Адрес | Результат |
|---|---|
| `http://192.168.1.93/` (порт 80 → 8000) | **200** |
| `http://192.168.1.92/` (Ethernet) | **200** |
| `http://192.168.1.93:8000/api/health` | **200** |
| `http://192.168.1.93:9090/` (rosbridge) | **000** — закрыт, как задумано |

Дополнительно:

* добавлен юнит `transbot-web-redirect.service` — NAT-редирект `80 → 8000`, чтобы не писать порт в адресе;
* **mDNS**: `Transbot.local` начал отдавать `172.17.0.1` (docker0) — avahi публиковал адрес
  docker-моста. Исправлено `deny-interfaces=docker0,l4tbr0,rndis0,usb0,dummy0` в
  `/etc/avahi/avahi-daemon.conf` (скрипт `deploy/install-avahi-mdns.sh`). Теперь `Transbot.local → 192.168.1.93`.
