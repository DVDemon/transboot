# Платформа Transbot (Yahboom) — описание найденного оборудования

> Документ составлен по результатам обследования робота **12.12.2026** (живая система, ROS-стек был запущен).
> Все данные получены с самой машины (`lsusb`, `dmesg`, `/proc`, `i2cdetect`, `rostopic`, `rosservice`, логи узлов)
> либо из исходников ПО на роботе. Отдельно помечено, что измерено, а что взято из кода.
>
> Архитектура системы управления, построенной поверх этого железа — [architecture.md](architecture.md).

---

## 1. Паспорт платформы

| Параметр | Значение |
|---|---|
| Изделие | Yahboom **Transbot** — гусеничное шасси + 3-DOF роборука, версия ПО **V3.2.x** |
| Hostname | `Transbot` |
| Учётка | `jetson` / uid 1000, группы `sudo, dialout, video, i2c, gpio, tty` |
| Серийный номер камеры | `ACRZ53300ZR` (Orbbec Astra) |
| IP (Ethernet) | `192.168.1.92/24` — рабочий адрес, к нему подключена эта сессия |
| IP (Wi-Fi) | `192.168.1.93/24` — клиент сети **MTS** (5 ГГц, через встроенную Intel-карту), одновременно с eth0 |
| ROS Master | `http://192.168.1.92:11311` (порт 11311, `rosmaster` работает) |
| Версия от платы управления | `edition = 3.2` (топик `/edition`, читается `get_version()`) |
| Питание | **11.9 В** на момент замера (топик `/voltage`) → батарея **3S** (номинал 11.1 В, полный заряд 12.6 В) |

---

## 2. Вычислитель — NVIDIA Jetson Nano

| Параметр | Значение (измерено) |
|---|---|
| Плата | **NVIDIA Jetson Nano Developer Kit** (`/proc/device-tree/model`), платформа `t210ref` |
| CPU | 4 × ARM Cortex‑A57 (ARMv8, `aarch64`), текущая частота 1224 МГц |
| RAM | 3.9 ГБ (на момент обследования занято 1.9 ГБ, swap 1.9 ГБ, zram) |
| GPU | `nvgpu` (Maxwell, 128 CUDA) — драйвер в ядре, отдельного `/proc/driver/nvidia` нет |
| Режим питания | **MAXN** (`nvpmodel -q` → `NV Power Mode: MAXN`, id 0) |
| CUDA | **10.2.89** (`/usr/local/cuda-10.2`, в `PATH`/`LD_LIBRARY_PATH` из `.bashrc`) |
| Ядро | `4.9.201-tegra` (PREEMPT), сборка 19.02.2021 |
| L4T / JetPack | **R32.5.1** / JetPack **4.5.1** |
| ОС | Ubuntu **18.04.6 LTS** (bionic), aarch64 |
| Носитель | корень на **USB-накопителе** `/dev/sda1`: диск 119.5 ГБ, раздел **119.5 GiB** (из них 117.5 GiB — блоки под данные, ~2 ГБ служебные блоки ext4), занято 21 ГБ, **свободно 94 ГБ (18 %)**; расширено 12.12.2026 из 24.6 ГБ — см. `ops/disk-expand.md`; внутренняя SD не используется |
| Температуры | CPU 27 °C, GPU 27 °C, AO 34 °C — нагрев минимальный |
| Охлаждение | ⚠️ `NVPM WARN: fan mode is not set!` — вентилятор не настроен |
| Прочее | `jupyter-lab` (:8888), `docker` (active + enabled, bridge docker0 172.17.0.1), `jtop`, SSH (:22) |

---

## 3. Шасси: гусеничная база

| Параметр | Значение | Источник |
|---|---|---|
| Привод | **2 гусеничных мотора** (левый/правый), управление `set_motor(index, speed)`, `index = 1..2`, `speed = -100..100` | библиотека `Transbot_Lib` |
| Габариты корпуса | ≈ **330 × 239 × 221 мм** (Д × Ш × В) — bbox меша `base_link.STL` | URDF/STL |
| Масса | `base_link` 1.10 кг, сумма всех звеньев по URDF ≈ **1.52 кг** + АКБ | URDF |
| Ограничения скорости | линейная **0.4 м/с**, угловая **2.0 рад/с** (по умолчанию в драйвере; в `joy` — 0.45 м/с) | `transbot_driver.py` |
| Кинематический масштаб | `linear_scale = 1.2` в узле `base_node` (коррекция реального хода) | `bringup.launch` |
| Одометрия | интегрирование **скорости, отдаваемой платой управления** (`/transbot/get_vel` → `/odom_raw`), не по энкодерам; далее EKF с IMU → `/odom` | `base.cpp`, `robot_localization` |
| TF-ы | `odom → base_footprint → base_link` (проверено `tf_echo`, z = 0.080 м) | live TF |

---

## 4. Плата управления (MCU / expansion board)

Связь Jetson ↔ плата управления — **UART `/dev/ttyTHS1`, 115200 8N1** (не USB!). Устройство создаётся udev-правилом
`serial.rules` (группа `jetson`, `MODE=0666`).

> Важно: `/dev/ttyUSB0` — это **не** плата управления, а лидар (см. п. 6). Драйвер робота по умолчанию открывает `/dev/ttyTHS1`.

**Протокол (кадр):** `0xFF 0xFE <len> <func> <data…> <checksum>`, где `checksum = sum(байт, начиная с 3) & 0xFF`.

| Код | Функция | Назначение |
|---|---|---|
| `0x01` | `FUNC_SET_PID` | PID контуров движения |
| `0x02` | `FUNC_MOTION` | задание линейной/угловой скорости (из `/cmd_vel`) |
| `0x03` | `FUNC_PWM_SERVO` | PWM-серво (подвес камеры) |
| `0x04` | `FUNC_RGB` | адресная RGB-лента, цвет |
| `0x05` | `FUNC_RGB_EFFECT` | эффекты ленты (0…6) |
| `0x06` | `FUNC_BEEP` | зуммер |
| `0x07` | `FUNC_BIG_LED` | «фара»/прожектор, яркость 0…100 |
| `0x08` | `FUNC_AUTO_REPORT` | автоотчёт телеметрии (по умолчанию **каждые 40 мс**) |
| `0x09` | `FUNC_MOTOR` | прямой PWM на мотор 1/2 |
| `0x0B` | `FUNC_SPEED_LIMIT` | минимальные лимиты скорости (0…0.2 м/с, 0…1.0 рад/с) |
| `0x0C` | `FUNC_IMU_YAW` | коррекция/обнуление курса IMU |
| `0x0D` | `FUNC_CAR_RUN` | движение с заданной скоростью |
| `0x20` | `FUNC_UART_SERVO` | шина сервоприводов: импульс 900…3100 мкс |
| `0x21` | `FUNC_UART_SERVO_ID` | смена ID сервопривода |
| `0x22` | `FUNC_UART_SERVO_TORQUE` | момент сервоприводов вкл/выкл |
| `0x23` | `FUNC_ARM_CTRL` | групповая команда на 3 серво руки |
| `0x50` | `FUNC_REQUEST_DATA` | запрос данных |
| `0x51` | `FUNC_VERSION` | версия прошивки |
| `0xA0` | `FUNC_RESET_FLASH` | сброс сохранённых параметров |

**Что отдаёт плата в телеметрии:**

* углы/ускорения IMU → топик `/transbot/imu` (`sensor_msgs/Imu`, без ориентации), далее `imu_calib` + `imu_filter_madgwick` → `/imu/data`;
* текущую линейную и угловую скорость → `/transbot/get_vel` (`geometry_msgs/Twist`);
* напряжение АКБ → `/voltage` (`transbot_msgs/Battery`, сейчас **11.9 В**);
* версию прошивки → `/edition` (`transbot_msgs/Edition`, **3.2**).

---

## 5. Роборука (3 DOF + захват)

**Приводы — три UART bus-сервопривода с ID 7, 8, 9** (не PWM), импульсный диапазон **900…3100 мкс**,
время перемещения `run_time` 0…2000 мс.

| ID | Сервопривод | Рабочий диапазон углов | Роль |
|---|---|---|---|
| 7 | серво базы | **0…225°** | поворот руки вокруг вертикали |
| 8 | серво «локтя» | **30…270°** | наклон/высота |
| 9 | серво захвата | **30…180°** | раскрытие/сжатие клешни |

* Текущие углы на момент обследования: **7 → 209°, 8 → 60°, 9 → 89°** (сервис `/CurrentAngle`).
* Геометрия из URDF: звено `arm_link1` ≈ 107 мм, `arm_link2` ≈ 99 мм, габарит основания руки 80×84×64 мм → вылет порядка **200 мм**.
* В URDF активные шарниры: `arm_joint1` (−3.927…0 рад), `arm_joint2` (−0.262…3.927 рад), `Jaws_joint` (−1.6…0 рад);
  рычажная передача клешни описана пассивными звеньями `left_link1..3`, `right_link1..3`.
* Калибровочные смещения для «недожима» клешни — в `arm_transbot.py` (`offset_7/8/9`, сейчас 0).

**Интерфейсы ROS:**

* публикация `/TargetAngle` (`transbot_msgs/Arm` = массив `Joint{id, run_time, angle}`);
* сервис `/CurrentAngle` (`transbot_msgs/RobotArm`) — чтение текущих углов;
* `set_uart_servo_angle_array(7,8,9,run_time)` — групповая команда (одним кадром).

---

## 6. Лидар — RPLIDAR (серия A)

| Параметр | Значение (измерено) |
|---|---|
| Подключение | USB-UART **CP2102** (`10c4:ea60`), стабильный симлинк **`/dev/rplidar` → `/dev/ttyUSB0`** (udev `rplidar.rules`) |
| Скорость порта | **115200** бод (у RPLIDAR A3/S1 было бы 256000 → это A‑серия, A1/A2) |
| Топик | `/scan`, `sensor_msgs/LaserScan`, `frame_id: laser` |
| Точек в скане | **720** (`angle_increment` 0.0087145 рад ≈ 0.5°) |
| Поле зрения | −3.124 … +3.142 рад (±180°) |
| Частота | **6.79 Гц** (scan_time 0.159 с) — стабильно, std 0.9 мс |
| Диапазон | **0.15 … 12.0 м** |
| Узел | `rplidarNode` (пакет `rplidar_ros`), `angle_compensate=true`, `inverted=false` |

⚠️ **Проблема:** в текущем стеке (`bringup.launch`) **нет статического TF `base_link → laser`** — узлы публикуют кадры
`base_link`, `base_footprint`, `imu_link`, `astra_link`, `arm*`, а кадра `laser` в дереве TF нет вовсе. Сканы нельзя перевести в систему робота, пока не добавлен
`static_transform_publisher`. В `astra_bringup.launch` такой TF есть: `0.0484 0 0.10403` (и для `camera_link` — тот же).

---

## 7. Камера — Orbbec Astra (Pro / Pro Plus)

Физически это **два USB-устройства под одним хабом**:

| USB ID | Строка | Роль | Устройство |
|---|---|---|---|
| `2bc5:060f` | `ORBBEC Depth Sensor` / `Orbbec(R)` | сенсор глубины | `/dev/astradepth` → `bus/usb/001/007` |
| `2bc5:050f` | `USB 2.0 Camera`, SN `SN0001` (Sonix) | цветная UVC-камера | **`/dev/video0`** (`uvcvideo`), `/dev/astrauvc` → `bus/usb/001/008` |

* Драйверу соответствует запуск **`ros_astra_camera` / `astraproplus.launch`** (`uvc_product_id: 0x050f`) — проверено запуском:
  устройство опознано как **`name: Astra`, serial `ACRZ53300ZR`**, поток глубины открылся: **640×480@30 Гц, формат 1 мм**
  (в этом тесте цвет и ИК были отключены, чтобы не занимать `/dev/video0`).
* Цветная камера: `uvcvideo`, MJPEG/YUYV, поддерживаемые режимы до **2048×1536@30** и 1920×1080@30; рабочий режим в приложении — **640×480@30**.
* В штатном приложении Yahboom цвет камеры читается **напрямую через OpenCV** (`cv2.VideoCapture(0)`), глубина не используется.
* Узла `astra_camera` в автозапуске **нет** (он только в `astra_bringup.launch`, который не входит в `Transbot_Program.launch`).
* Файлы калибровки `~/.ros/camera_info/rgb_camera.yaml` и `ir_camera.yaml` **отсутствуют**.
* Сервис `/CamDevice` (`DeviceSrv.py`) определяет тип камеры перебором USB `idVendor == 0x2bc5` → сейчас отдаёт `"Astra"`.

**Топики при запуске узла:** группа `/camera/depth/*`, `/camera/rgb/*`, `/camera/ir/*` + `points` и `camera_info`
(по `astraproplus.launch`: 640×480@30, `enable_point_cloud=true`, `depth_align=true`). Точный список имён снимать
`rostopic list` после запуска — в штатном автозапуске этих топиков нет.

---

## 8. Прочая периферия

| Устройство | Интерфейс | Детали |
|---|---|---|
| RGB-лента | через MCU (`0x04`/`0x05`) | 16 адресуемых LED (`led_id 0…16`, `0xFF` — все), эффекты: 0 стоп, 1 бегущая, 2 бегущая, 3 дыхание, 4 градиент, 5 звезда, 6 индикация заряда |
| «Фара»/прожектор | через MCU (`0x07`) | яркость 0…100, сервис `/Headlight` |
| Зуммер | через MCU (`0x06`) | `0` — выкл, `1` — постоянно, `≥10` — n×10 мс, сервис `/Buzzer` |
| Подвес камеры | 2 × PWM-серво, ID 1 (pan) и 2 (tilt) | топик `/PWMServo`; при `CameraDevice == "astra"` pan ограничен **60…120°** (в нашем стеке кламп расширен до 45…135°, см. [../ops/camera-pan.md](../ops/camera-pan.md)), tilt ≤ **140°** |
| OLED-дисплей | **I²C, `/dev/i2c-1`, адрес 0x3C**, SSD1306 **128×32** | ⚠️ процесс `oled_transbot.py` держит `/dev/i2c-1`, но в `dmesg` постоянные **`no acknowledge from address 0x3c`** — дисплей не отвечает (не работает / не подключён) |
| Wi-Fi (основной) | **Intel Wireless 8265/8275** на PCIe `01:00.0` (`iwlwifi`, fw 22.391740.0) | **`wlan0`**, MAC `14:75:5b:0c:6b:01`; клиент сети MTS — `192.168.1.93` |
| Wi-Fi (доп.) | USB `2357:012d` Realtek **RTL8822BU** (`rtl88x2bu`) | **`wlan1`**, MAC `6c:4c:bc:77:f3:a6`; на нём — хотспот «Transbot» `192.168.4.1/24` (донгл снят 12.12.2026, профиль ждёт его возврата) |
| Bluetooth | USB `8087:0a2b` Intel | `btusb` |
| USB-накопитель | `090c:1000` (Silicon Motion) | диск, на котором стоит система |
| CSI-камеры Jetson | `imx219` на i2c-7/i2c-8 | разъёмы платы, не используются |
| Джойстик | `/dev/input/js*` через `joy_node` | `transbot_joy.py`, лимиты 0.45 м/с, 2.0 рад/с |

Доступные шины: `i2c-0…8`, `spidev0.0…1.1`, `gpiochip0/1`, `/dev/ttyS0…S3`, `/dev/ttyTHS1/2`.

---

## 9. Программный стек

### ROS

* **ROS Melodic** (`/opt/ros/melodic`, установлено 408 пакетов).
* Основной язык стека — **Python 2.7**; системный `python3` — 3.6.9 (в `.bashrc` есть `alias python=python3`).

**Воркспейсы (все в `~/.bashrc` через `source … --extend`):**

| Путь | Содержимое |
|---|---|
| `/home/jetson/transbot_ws` | `transbot_bringup, transbot_ctrl, transbot_nav, transbot_visual, transbot_laser, transbot_program, transbot_msgs, transbot_astra, transbot_mono, transbot_linefollow, transbot_mulity` |
| `/home/jetson/software/transbot_library` | `ros_astra_camera 1.2.3, astra_launch, rplidar_ros, robot_localization, imu_calib, imu_filter_madgwick, opencv_apps, rrt_exploration, transbot_description, transbot_config_astra, transbot_config_camera` |
| `/home/jetson/software/world_canvas` | `world_canvas_*`, `warehouse_ros_mongo` (сервер MongoDB не установлен — только клиентские библиотеки) |
| `/home/jetson/software/laser_app` | `laser_geometry, laserscan_to_point_publish, robot_pose_publisher, yahboom_app_save_map, yahboom_web_savemap_interfaces` |

### Что реально запущено (обнаружено живым)

```
roslaunch transbot_program Transbot_Program.launch   (pid 8308)
python3 /home/jetson/Transbot/transbot/transbot_main.pyc   (узел /BigTransbot, Flask+TCP)
python3 /home/jetson/Transbot/transbot/oled_transbot.py
```

Узлы: `/BigTransbot, /DeviceSrv, /transbot_node, /base_node, /ekf_localization, /apply_calib, /imu_filter_madgwick,
/joint_state_publisher, /robot_state_publisher, /joy_node, /transbot_joy, /rplidarNode, /web_video_server,
/msgToimg, /edge_detection, /contour_moments, /TransbotPatrol, /rosout`.

**Основные топики:**

| Топик | Тип | Кто публикует |
|---|---|---|
| `/cmd_vel` | `geometry_msgs/Twist` | внешние узлы → `transbot_node` |
| `/odom` | `nav_msgs/Odometry` | `ekf_localization` (вход: `/odom_raw` + `/imu/data`) |
| `/odom_raw` | `nav_msgs/Odometry` | `base_node` |
| `/scan` | `sensor_msgs/LaserScan` | `rplidarNode` |
| `/imu/data`, `/imu/data_raw` | `sensor_msgs/Imu` | `imu_filter_madgwick` → `apply_calib`; сырьё от MCU — `/transbot/imu` |
| `/image` | `sensor_msgs/Image` | `msgToimg` (из `/image_msg`, base64 → cv2) |
| `/image_msg` | `transbot_msgs/Image_Msg` | `/BigTransbot`, `/TransbotPatrol` |
| `/voltage`, `/edition` | `Battery`, `Edition` | `transbot_node` |
| `/TargetAngle` | `transbot_msgs/Arm` | команды руке |
| `/PWMServo` | `transbot_msgs/PWMServo` | подвес камеры |
| `/Adjust` | `transbot_msgs/Adjust` | калибровка IMU |
| `/joy`, `/JoyState` | `sensor_msgs/Joy`, `JoyState` | джойстик |
| `/tf`, `/tf_static` | — | `robot_state_publisher` |

**Сервисы:** `/CurrentAngle` (RobotArm), `/RGBLight`, `/Buzzer`, `/Headlight`, `/CamDevice` (все `transbot_msgs/*`).
**Сообщения:** `Adjust`, `Arm`, `Battery`, `Edition`, `General`, `Image_Msg`, `Joint`, `JoyState`, `LaserAvoid`,
`PatrolWarning`, `PointArray`, `Position`, `PWMServo`, `SensorState`.

**Web/сеть (проверено):**

| Порт | Что | Проверка |
|---|---|---|
| **6500** | штатное Flask-приложение Yahboom (`transbot_main.pyc`): маршруты `/`, `/init`, `/video_feed` (MJPEG из OpenCV) | HTTP 200 |
| **8080** | `web_video_server`: список ROS image-топиков (`/image`, `/edge_detection/image`, `/contour_moments/image`) | HTTP 200 |
| 11311 | ROS Master | `rosmaster` pid 8392 |
| 8888 | `jupyter-lab` | слушает |
| 22 | SSH | слушает |
| 6000 | сырой TCP-сервер штатного приложения (`init_tcp_socket` / `start_tcp_server`, backlog 1024) | **не запущен** |

**Установлено, но не запущено:** `rosbridge_server`, `rosapi`, `roslib`, `gmapping`, `amcl`, `move_base`, `map_server`,
`dwa_local_planner`, `navfn`, `rviz`, `rrt_exploration`, `cartographer`, `rtabmap` (карты лежат в `transbot_nav/maps/`).

### Версии библиотек (python3)

`opencv-contrib-python 3.4.13.47`, `numpy 1.19.4`, `Flask 2.0.1`, `pyserial 3.5`, `Adafruit-SSD1306 1.6.2`,
`pymongo 3.12.0`, `websocket-client 0.59.0`, `requests 2.25.1`; `Transbot_Lib 3.2.5` (установлен как egg).

---

## 10. Ограничения и риски для будущего приложения

1. **Python 2.7 — родной язык ROS Melodic.** В `python3` импортируются `rospy`, `std_msgs`, `sensor_msgs`, `nav_msgs`,
   `transbot_msgs`, `actionlib`, `message_filters`, `cv_bridge` (через `python2.7/dist-packages`), но **`tf.transformations`
   и `tf2_ros` падают** (`dynamic module does not define module export function (PyInit__tf2)`). Вывод: backend либо
   не должен зависеть от TF, либо TF-часть — в отдельном узле на python2.7, либо использовать `rosbridge`/C++.
2. **`/scan` без TF `laser`** — обязательный фикс перед любой навигацией/визуализацией в RViz.
3. **Нет калибровки камеры** (`camera_info`), нет запуска `astra_camera` в автозапуске → глубины в системе «из коробки» нет.
4. **Node.js 8.10.0, npm отсутствует.** Собрать современный React/Vite на борту нельзя — нужен либо prebuilt-бандл,
   либо установка Node 12+/18 (arm64) и сборка на роботе.
5. ~~Диск заполнен на 85 %~~ — **решено 12.12.2026**: корневой раздел расширен с 24.6 ГБ до **119.5 GiB** (свободно 94 ГБ, 18 %), загрузка проверена перезагрузкой, подробности в `ops/disk-expand.md`.
6. **Вентилятор не включён** (`NVPM WARN: fan mode is not set`) — при 100 % CPU (а обработка видео/глубины будет тяжёлой) риск троттлинга.
7. **OLED не отвечает** по I²C (0x3C) — не закладывать его в UI как обязательный индикатор.
8. **Одометрия не по энкодерам**, а интегрирование скорости от MCU с эмпирическим `linear_scale = 1.2` → для точной
   навигации нужна повторная калибровка (есть скрипты `calibrate_linear.py`, `calibrate_angular.py`).
9. **Двухсетевой режим** (eth0 `192.168.1.92` + WiFi `192.168.1.93`, одна подсеть) — `ROS_IP` в `.bashrc` теперь берётся
   от активного аплинка (исправлено 12.12.2026, см. `ops/wifi-setup.md`); но запущенный стек хранит адрес, с которым стартовал,
   поэтому после смены аплинка нужен перезапуск стека (или ребут).
10. **Доступ к железу** требует групп `dialout`, `video`, `i2c` — пользователь `jetson` уже в них; UART открыт на 0666.

---

## 11. Сводная таблица «устройство → интерфейс → программный узел»

| № | Устройство | Физический интерфейс | Узел/драйвер ROS | Топик/сервис |
|---|---|---|---|---|
| 1 | 2 гусеничных мотора | MCU, UART `/dev/ttyTHS1` 115200 | `transbot_driver.py` → `transbot_node` | `/cmd_vel`, `/odom_raw`, `/transbot/get_vel` |
| 2 | IMU (на плате MCU) | тот же UART | `imu_calib` + `imu_filter_madgwick` + `ekf_localization` | `/transbot/imu`, `/imu/data`, `/odom` |
| 3 | Питание/АКБ 3S | тот же UART | `transbot_node` | `/voltage` (11.9 В) |
| 4 | Роборука, 3 bus-серво (ID 7/8/9) | шина серво через MCU, 900…3100 мкс | `transbot_driver.py` | `/TargetAngle`, `/CurrentAngle` |
| 5 | Подвес камеры, 2 PWM-серво (ID 1/2) | MCU, `0x03` | `transbot_driver.py` | `/PWMServo` |
| 6 | RGB-лента 16 LED / фара / зуммер | MCU, `0x04`/`0x05`/`0x07`/`0x06` | `transbot_driver.py` | `/RGBLight`, `/Headlight`, `/Buzzer` |
| 7 | Лидар RPLIDAR A | USB-UART CP2102, `/dev/rplidar`, 115200 | `rplidarNode` | `/scan` |
| 8 | Orbbec Astra depth | USB `2bc5:060f`, `/dev/astradepth` | `ob_camera_node` (`astraproplus.launch`) | `/camera/depth/*` |
| 9 | Orbbec Astra RGB (UVC) | USB `2bc5:050f`, `/dev/video0` | `OpenCV VideoCapture` (штатно) / UVC-драйвер `astra_camera` | Flask-MJPEG **:6500**, `/image_msg` → `/image` |
| 10 | OLED SSD1306 128×32 | I²C `/dev/i2c-1`, 0x3C | `oled_transbot.py` | ⚠️ нет связи |
| 11 | Джойстик | USB HID | `joy_node` + `transbot_joy.py` | `/joy`, `/JoyState` |
| 12 | Wi-Fi / BT | Intel 8265 (PCIe) + RTL8822BU (USB) | NetworkManager | `wlan0 192.168.1.93` (MTS), `wlan1` — AP «Transbot» |
| 13 | Jetson Nano 4GB | — | ROS Melodic, JetPack 4.5.1 | Master :11311, Flask :6500, web_video :8080 |

---

## 12. Команды для повторной проверки

```bash
# железо и USB
lsusb; lsusb -t; dmesg | grep -iE "orbbec|uvcvideo|cp210x"
ls -l /dev/ttyTHS1 /dev/ttyUSB0 /dev/rplidar /dev/video0 /dev/astra*

# ROS-стек
source /opt/ros/melodic/setup.bash
source ~/software/transbot_library/devel/setup.bash
source ~/transbot_ws/devel/setup.bash
rosnode list; rostopic list
rostopic echo -n1 /voltage; rostopic echo -n1 /edition
rosservice call /CurrentAngle "apply: ''"
rostopic hz /scan

# камера глубины (в отдельном терминале, цвет отключён, чтобы не мешать приложению)
roslaunch astra_camera astraproplus.launch enable_color:=false enable_ir:=false

# I²C/I2C-периферия
i2cdetect -y -r 1        # ожидается 0x3C (OLED) — сейчас пусто
```
