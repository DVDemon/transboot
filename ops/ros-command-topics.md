# Командные топики ROS: объявление на старте и зависание /TargetAngle

**Дата:** 13.12.2026

## Симптом

После перезапуска backend переставали работать рука (и иногда первая команда
камеры): сообщения `/TargetAngle` публиковались (видно в `rostopic echo`), но
драйвер их не применял. `/CurrentAngle` при этом отвечал.

## Что выяснено

* rosbridge и `transbot_node` живы, `/cmd_vel`, `/scan`, `/voltage` идут;
* rosbridge писал `Could not process inbound connection: [/rosbridge_websocket]
  is not a publisher of [/TargetAngle]` — командные топики объявлялись только
  при первой публикации, поэтому подписка драйвера какое-то время не могла
  установиться;
* после серии рестартов backend и вызовов `/CurrentAngle` подписка драйвера на
  `/TargetAngle` может остаться нерабочей до перезапуска ROS-стека;
* прямая команда в обход ROS (`set_uart_servo_torque(1)` +
  `set_uart_servo_angle_array(105,179,90,800)`) **удерживает** руку — сервы,
  момент и питание исправны.

## Что сделано в backend

* `RosClient.advertise()` — `/TargetAngle`, `/cmd_vel_web`, `/media/active`,
  `/PWMServo` (latched) объявляются сразу при подключении к rosbridge;
* arm-команды и pan-команды повторяются через 0.3/1.0/2.0 с, если команда
  всё ещё актуальна;
* `GET /api/arm` не вызывает `/CurrentAngle` (только кэш), живое чтение —
  `POST /api/arm/read`.

## Джойстик

`/dev/input/js*` отсутствует, в `lsusb` нет USB-приёмника, `/joy` не публикует
сообщения. `joy_node` и `transbot_joy` запущены, но устройства нет. Нужно
подключить USB-приёмник; после этого `joy_node` (respawn=false) перезапустить:

```bash
source /opt/ros/melodic/setup.bash
rosnode kill /joy_node
rosrun joy joy_node __name:=joy_node &
```

## Что осталось

После перезагрузки проверить `/TargetAngle` без предварительных вызовов
`/CurrentAngle`. Если подписка снова зависнет — вынести arm-команды и чтение
углов в отдельный py2-узел с HTTP-интерфейсом, чтобы не зависеть от rosbridge.
