"""Периферия: подвес камеры, RGB-лента, фара, зуммер.

Все команды идут в штатный драйвер transbot_node — он единственный, кто
держит UART платы управления (свой процесс лезть в порт не может).

  подвес    — топик /PWMServo (на этом роботе id 2 = pan, id 1 не отвечает)
  лента     — сервис /RGBLight (эффекты 0…6 + скорость)
  фара      — сервис /Headlight (0…100)
  зуммер    — сервис /Buzzer (0 = выкл, 1 = постоянно, >=10 = мс)

Pan задаётся не абсолютным углом, а смещением от положения «прямо»:
серво не отдаёт позицию, поэтому центром считаем 90°, а оператору
показываем −45…+45°.

Важно: на этом экземпляре сервопривод поворота камеры подключён к
каналу 2 (проверено прямой командой: id=2 двигает кадр по горизонтали,
id=1 не двигает вообще). Штатный драйвер считает id 2 каналом tilt и
клампит его в 140° — наш диапазон 45…135° проходит.
"""

import logging
import threading

log = logging.getLogger(__name__)

GIMBAL_TOPIC = '/PWMServo'
GIMBAL_TOPIC_TYPE = 'transbot_msgs/PWMServo'

# Каналы PWM-серво на этом роботе: 2 — поворот (pan), 1 — не отвечает.
PAN_SERVO_ID = 2
TILT_SERVO_ID = 1
TILT_CONNECTED = False

# Tilt ограничен 140° (драйвер и механика). Pan считается относительно центра.
GIMBAL_LIMITS = {2: (0, 140)}

EFFECTS = {
    0: 'выключено',
    1: 'бегущая',
    2: 'бегущая (обратная)',
    3: 'дыхание',
    4: 'градиент',
    5: 'звёзды',
    6: 'индикация заряда',
}


class AccessoriesController(object):

    def __init__(self, client, pan_center=90, pan_range=45, pan_invert=True):
        self._client = client
        self.pan_center = int(pan_center)
        self.pan_range = max(0, int(pan_range))
        # физический канал 2 крутит камеру против знака offset — инвертируем
        self.pan_invert = bool(pan_invert)
        self._pan_offset = 0.0
        self._pan_lock = threading.Lock()

    # ----------------------------------------------------------- подвес

    def gimbal(self, tilt=None):
        """Наклон камеры. На этом экземпляре канал tilt (id 1) не отвечает."""
        if tilt is None:
            raise ValueError('нужно передать tilt')
        if not TILT_CONNECTED:
            raise ValueError('наклон камеры (id 1) на этом роботе не подключён')
        tilt = _clamp(tilt, *GIMBAL_LIMITS[2])
        self._publish_gimbal(TILT_SERVO_ID, tilt)
        return {'tilt': tilt}

    # ------------------------------------------------------- поворот камеры

    def camera_pan(self, offset):
        """Поворот камеры: offset — смещение в градусах от положения «прямо»."""
        offset = _clamp(offset, -self.pan_range, self.pan_range)
        with self._pan_lock:
            angle = self._angle_for(offset)
            # сначала команда на железо: если rosbridge недоступен, состояние
            # не должно сделать вид, что камера уже повернулась
            self._publish_gimbal(PAN_SERVO_ID, angle)
            self._pan_offset = offset
        log.info('камера: поворот %+.0f° (angle=%.0f°)', offset, angle)
        # После рестарта backend драйвер может переподписаться на /PWMServo
        # позже первого сообщения. Повторяем команду, но только если она
        # всё ещё актуальна (иначе быстрые движения ползунка откатывались бы).
        for delay in (0.3, 1.0, 2.0):
            timer = threading.Timer(delay, self._retry_pan, args=(angle, offset))
            timer.daemon = True
            timer.start()
        return self.pan_state()

    def pan_state(self):
        with self._pan_lock:
            offset = self._pan_offset
        return {
            'offset': round(offset, 1),
            'angle': round(self._angle_for(offset), 1),
            'center': self.pan_center,
            'min': -self.pan_range,
            'max': self.pan_range,
        }

    def _retry_pan(self, angle, offset):
        with self._pan_lock:
            if self._pan_offset != offset:
                return
        try:
            self._publish_gimbal(PAN_SERVO_ID, angle)
        except RuntimeError:
            pass

    def _angle_for(self, offset):
        direction = -1 if self.pan_invert else 1
        return self.pan_center + direction * offset

    def _publish_gimbal(self, servo_id, angle):
        # latch: драйвер, переподключившийся к rosbridge после рестарта backend,
        # сразу получит последнюю команду поворота
        self._client.publish(GIMBAL_TOPIC, GIMBAL_TOPIC_TYPE,
                             {'id': servo_id, 'angle': int(round(angle))},
                             latch=True)

    # ------------------------------------------------------------ лента

    def light_effect(self, effect, speed=5):
        effect = int(effect)
        if effect not in EFFECTS:
            raise ValueError('эффект должен быть 0…6')
        speed = _clamp(speed, 1, 10)
        self._client.call('/RGBLight', 'transbot_msgs/RGBLight',
                          {'effect': effect, 'speed': int(round(speed))})
        return {'effect': effect, 'speed': int(round(speed)), 'name': EFFECTS[effect]}

    # ------------------------------------------------------------- фара

    def headlight(self, level):
        level = _clamp(level, 0, 100)
        self._client.call('/Headlight', 'transbot_msgs/Headlight',
                          {'Headlight': int(round(level))})
        return {'level': int(round(level))}

    # ----------------------------------------------------------- зуммер

    def buzzer(self, ms=200):
        """0 — выключить, 1 — непрерывно, >=10 — длительность в мс."""
        ms = int(ms)
        if ms < 0:
            raise ValueError('ms должно быть >= 0')
        if ms == 1:
            value = 1
        elif ms == 0:
            value = 0
        else:
            value = max(10, ms - ms % 10)
        self._client.call('/Buzzer', 'transbot_msgs/Buzzer', {'buzzer': value})
        return {'ms': value}


def _clamp(value, low, high):
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError('ожидалось число')
    if value != value:
        raise ValueError('NaN')
    return max(low, min(high, value))
