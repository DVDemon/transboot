# Поворот камеры (pan): ±45° от «прямо»

**Дата:** 13.12.2026 · **Хост:** `Transbot`

## Задача

Камера смотрит прямо; оператор должен поворачивать её на **−45…+45°** от этого
положения. Pan-серво (ID 1) не отдаёт фактическую позицию, поэтому за «прямо»
принят центр **90°**, а наружу отдаётся смещение.

## Как сделано

| Слой | Что |
|---|---|
| Backend | `AccessoriesController.camera_pan(offset)` — кламп в `±CAMERA_PAN_RANGE`, публикация `/PWMServo` (id 1) с углом `90 + offset`, хранение последнего смещения |
| API | `GET /api/camera/pan` → `{offset, angle, center, min, max}`; `POST /api/camera/pan {offset}` |
| UI | ползунок под видео (`CameraPanel`), шаг 1°, отправка через 200 мс после последнего движения; кнопка «Прямо»; при открытии страницы смещение подтягивается из backend |
| Настройки | `CAMERA_PAN_CENTER` (по умолчанию 90), `CAMERA_PAN_RANGE` (по умолчанию 45) |
| Вендорский драйвер | `transbot_driver.py`: кламп pan расширен с 60…120° до 45…135°, вынесен в `~pan_min` / `~pan_max` |

## Важно: вендорский кламп

Штатный `transbot_driver.py` при `CameraDevice == "astra"` жёстко резал pan в
**60…120°**, поэтому дальше ±30° от центра команда не доходила до сервопривода.
Патч:

```python
self.pan_min = int(rospy.get_param('~pan_min', 45))
self.pan_max = int(rospy.get_param('~pan_max', 135))
...
if PWMServo_angle <= self.pan_min: PWMServo_angle = self.pan_min
elif PWMServo_angle >= self.pan_max: PWMServo_angle = self.pan_max
```

Файл вне репозитория (`/home/jetson/transbot_ws/src/transbot_bringup/scripts/`),
поэтому патч сохранён в `ops/transbot-driver-pan.patch` и после переустановки
вендорского ПО применяется так:

```bash
cd ~/transbot_ws/src/transbot_bringup/scripts
patch -p1 < /home/jetson/src/ops/transbot-driver-pan.patch
```

**Изменение применяется после перезапуска ROS-стека** (перезагрузки робота):
работающий `transbot_node` держит старый код в памяти. До перезапуска физический
предел остаётся 60…120°, хотя UI и backend уже разрешают ±45°.

## Механика

Раньше pan был отключён: камера задевала лидар за пределами узкого сектора.
Если это повторится, сузить диапазон без правки кода:

```bash
# /etc/transbot/backend.env
CAMERA_PAN_RANGE=30
```

и перезапустить `transbot-backend`. Вендорский кламп при этом можно оставить
шире — backend всё равно не отправит больше.

## Проверка

```bash
curl -s localhost:8000/api/camera/pan
curl -s -X POST localhost:8000/api/camera/pan \
     -H 'Content-Type: application/json' -d '{"offset":5}'
curl -s -X POST localhost:8000/api/camera/pan \
     -H 'Content-Type: application/json' -d '{"offset":0}'

# команда уходит в ROS
source /opt/ros/melodic/setup.bash
source ~/transbot_ws/devel/setup.bash --extend
rostopic echo -n1 /PWMServo
```

Ожидаемо: `offset=5` → `/PWMServo` `id: 1, angle: 95`; `offset=0` → `angle: 90`.
