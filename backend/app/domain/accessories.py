"""Периферия: подвес камеры, RGB-лента, фара, зуммер.

Все команды идут в штатный драйвер transbot_node — он единственный, кто
держит UART платы управления (свой процесс лезть в порт не может).

  подвес    — топик /PWMServo (id 1 = pan, id 2 = tilt)
  лента     — сервис /RGBLight (эффекты 0…6 + скорость)
  фара      — сервис /Headlight (0…100)
  зуммер    — сервис /Buzzer (0 = выкл, 1 = постоянно, >=10 = мс)
"""

import logging

log = logging.getLogger(__name__)

GIMBAL_TOPIC = '/PWMServo'
GIMBAL_TOPIC_TYPE = 'transbot_msgs/PWMServo'

# Драйвер сам клампит pan в 60…120 (для Orbbec) и tilt в 140, но проверим и мы.
# ВАЖНО: на этом роботе камера физически задевает лидар за пределами узкого
# сектора — сервопривод упирается и жужжит, поэтому рабочий диапазон сужен.
GIMBAL_LIMITS = {1: (0, 180), 2: (0, 140)}
GIMBAL_ASTRA_PAN = (82, 98)

# Мотор поворота камеры ОТКЛЮЧЁН: камера физически задевает лидар и упирается,
# сервопривод жужжит и греется. Камеру выставляют руками, команды pan не уходят
# на железо вообще (чтобы не было борьбы с оператором).
CAMERA_PAN_ENABLED = False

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

    def __init__(self, client, camera_is_astra=True):
        self._client = client
        self._astra = bool(camera_is_astra)

    # ----------------------------------------------------------- подвес

    def gimbal(self, pan=None, tilt=None):
        """Поворот/наклон камеры. Меняются только переданные оси."""
        applied = {}
        if pan is not None:
            if not CAMERA_PAN_ENABLED:
                raise ValueError('мотор камеры отключён — выставьте камеру вручную')
            pan = _clamp(pan, *GIMBAL_LIMITS[1])
            if self._astra:
                pan = _clamp(pan, *GIMBAL_ASTRA_PAN)
            self._publish_gimbal(1, pan)
            applied['pan'] = pan
        if tilt is not None:
            tilt = _clamp(tilt, *GIMBAL_LIMITS[2])
            self._publish_gimbal(2, tilt)
            applied['tilt'] = tilt
        if not applied:
            raise ValueError('нужно передать pan и/или tilt')
        return applied

    def _publish_gimbal(self, servo_id, angle):
        self._client.publish(GIMBAL_TOPIC, GIMBAL_TOPIC_TYPE,
                             {'id': servo_id, 'angle': int(round(angle))})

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
