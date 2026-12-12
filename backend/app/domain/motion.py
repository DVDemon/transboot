"""Управление движением: валидация, лимиты, «мёртвая рука».

Команды публикуются не напрямую в /cmd_vel, а в /cmd_vel_web — вход узла
cmd_vel_watchdog. Тот ретранслирует их в /cmd_vel с частотой 10 Гц и
гарантированно тормозит робота, если команды перестали приходить
(см. ros/transbot_extra/scripts/cmd_vel_watchdog.py).

Дополнительно здесь есть свой сторож: если оператор пропал (закрыл вкладку,
оборвалась сеть), через TTL уйдёт стоп — даже если watchdog по какой-то
причине не сработал.
"""

import logging
import threading
import time

log = logging.getLogger(__name__)

VEL_TOPIC = '/cmd_vel_web'
STOP_TOPIC_TYPE = 'geometry_msgs/Twist'


def _twist(linear, angular):
    return {
        'linear': {'x': float(linear), 'y': 0.0, 'z': 0.0},
        'angular': {'x': 0.0, 'y': 0.0, 'z': float(angular)},
    }


class MotionController(object):

    def __init__(self, client, max_linear=0.4, max_angular=2.0,
                 default_ttl_ms=500, hard_ttl_ms=1500):
        self._client = client
        self.max_linear = float(max_linear)
        self.max_angular = float(max_angular)
        self.default_ttl_ms = int(default_ttl_ms)
        self.hard_ttl_ms = int(hard_ttl_ms)

        self._lock = threading.Lock()
        self._last_cmd_ts = 0.0
        self._last_linear = 0.0
        self._last_angular = 0.0
        self._moving = False
        self._stop_event = threading.Event()
        self._thread = None

    # ------------------------------------------------------------- API

    def start(self):
        self._thread = threading.Thread(target=self._guard, name='motion-guard')
        self._thread.daemon = True
        self._thread.start()

    def stop_guard(self):
        self._stop_event.set()

    def set_velocity(self, linear, angular, ttl_ms=None):
        """Принять команду. Значения клампятся, TTL ограничивается сверху."""
        ttl = self.default_ttl_ms if ttl_ms is None else int(ttl_ms)
        ttl = max(100, min(ttl, self.hard_ttl_ms))

        linear = _clamp(linear, -self.max_linear, self.max_linear)
        angular = _clamp(angular, -self.max_angular, self.max_angular)

        with self._lock:
            self._last_cmd_ts = time.time()
            self._last_linear = linear
            self._last_angular = angular
            self._moving = abs(linear) > 1e-4 or abs(angular) > 1e-4

        self._publish(linear, angular)
        return {'linear': linear, 'angular': angular, 'ttl_ms': ttl}

    def stop(self, reason='manual'):
        with self._lock:
            self._moving = False
            self._last_linear = 0.0
            self._last_angular = 0.0
        self._publish(0.0, 0.0)
        log.info('стоп: %s', reason)
        return {'stopped': True}

    def snapshot(self):
        with self._lock:
            return {
                'moving': self._moving,
                'linear': round(self._last_linear, 3),
                'angular': round(self._last_angular, 3),
                'age_ms': int((time.time() - self._last_cmd_ts) * 1000) if self._last_cmd_ts else None,
            }

    # ------------------------------------------------------- внутреннее

    def _publish(self, linear, angular):
        try:
            self._client.publish(VEL_TOPIC, 'geometry_msgs/Twist', _twist(linear, angular))
        except RuntimeError as exc:
            # rosbridge недоступен — робот и так остановится по таймауту watchdog'а
            log.warning('не удалось отправить скорость: %s', exc)
            raise

    def _guard(self):
        """Гасим движение, если команды давно не приходили."""
        while not self._stop_event.is_set():
            time.sleep(0.1)
            with self._lock:
                moving = self._moving
                age_ms = (time.time() - self._last_cmd_ts) * 1000 if self._last_cmd_ts else None
            if moving and age_ms is not None and age_ms > self.default_ttl_ms:
                log.warning('нет команд %d мс — стоп по сторожу', int(age_ms))
                try:
                    self.stop('watchdog ttl')
                except RuntimeError:
                    pass


def _clamp(value, low, high):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    if value != value:          # NaN
        return 0.0
    return max(low, min(high, value))
