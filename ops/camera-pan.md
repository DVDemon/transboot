# Поворот камеры (pan): ±45° от «прямо», канал 2

**Дата:** 13.12.2026 · **Хост:** `Transbot`

## Задача

Камера смотрит прямо; оператор должен поворачивать её на **−45…+45°** от этого
положения. Pan-серво не отдаёт фактическую позицию, поэтому за «прямо» принят
центр **90°**, а наружу отдаётся смещение.

## Диагностика канала

Штатная документация говорит «id 1 = pan, id 2 = tilt», но на этом экземпляре
**pan физически подключён к каналу 2**. Проверено прямыми командами
`set_pwm_servo` (в обход ROS-драйвера) с одновременной съёмкой кадра:

| Команда | Сдвиг кадра (гомография, центр) |
|---|---|
| `id=2, 90 → 100` | **dx ≈ +66 px**, dy ≈ −1.5 px — горизонтальный поворот |
| `id=2, 90 → 80` | **dx ≈ −74 px**, dy ≈ +0.7 px |
| `id=2, 120` | dx ≈ +216 px |
| `id=1, 90 → 100/60` | dx = dy = 0 — канал не отвечает |
| `id=0,3,4,5,6` | реакции нет |

Вывод: **pan = id 2**, канал `id 1` (tilt) не подключён/не отвечает.
Поэтому в backend:

```python
PAN_SERVO_ID = 2
TILT_SERVO_ID = 1
TILT_CONNECTED = False
```

## Как сделано

| Слой | Что |
|---|---|
| Backend | `AccessoriesController.camera_pan(offset)` — кламп в `±CAMERA_PAN_RANGE`, публикация `/PWMServo` **id 2** с углом `90 + offset`, хранение последнего смещения |
| API | `GET /api/camera/pan` → `{offset, angle, center, min, max}`; `POST /api/camera/pan {offset}` |
| UI | ползунок под видео (`CameraPanel`), шаг 1°, отправка через 200 мс после последнего движения; кнопка «Прямо»; смещение подтягивается из backend |
| Настройки | `CAMERA_PAN_CENTER` (90), `CAMERA_PAN_RANGE` (45) |
| Tilt | `POST /api/cmd/gimbal` возвращает `409`: канал id 1 не подключён |

Штатный драйвер считает id 2 каналом tilt и клампит его в 140° — наш диапазон
45…135° проходит, поэтому патч вендорского драйвера **не нужен** (ранее
сделанный патч откатан).

## Перезапуск

После правки нужен перезапуск backend. Кроме того, во время диагностики прямыми
командами был занят UART и вендорский `transbot_node` перестал отвечать на
`/CurrentAngle` (таймаут сервиса). Поэтому нужен **перезапуск ROS-стека** —
проще всего перезагрузка робота; стек поднимается сам.

После перезагрузки проверить:

```bash
curl -s localhost:8000/api/camera/pan
curl -s -X POST localhost:8000/api/camera/pan \
     -H 'Content-Type: application/json' -d '{"offset":10}'
curl -s -X POST localhost:8000/api/camera/pan \
     -H 'Content-Type: application/json' -d '{"offset":0}'

source /opt/ros/melodic/setup.bash
source ~/transbot_ws/devel/setup.bash --extend
rostopic echo -n1 /PWMServo
```

Ожидаемо: `offset=10` → `/PWMServo` `id: 2, angle: 100`; `offset=-45` →
`id: 2, angle: 45`; `offset=+45` → `angle: 135`.

## Механика

Раньше pan отключали, потому что камера задевала лидар. Если упрётся — сузить
диапазон без правки кода:

```bash
# /etc/transbot/backend.env
CAMERA_PAN_RANGE=30
```

и перезапустить `transbot-backend`.
