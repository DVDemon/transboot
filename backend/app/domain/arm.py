"""Роборука: три шинных сервопривода (ID 7/8/9) + чтение текущих углов.

Особенности платформы (см. docs/hardware.md):
  * ID 7 — поворот базы,      рабочий диапазон 0…225°
  * ID 8 — «локоть»,          рабочий диапазон 30…270°
  * ID 9 — захват,            рабочий диапазон 30…180°
  * run_time (мс) задаёт скорость перемещения; драйвер ИГНОРИРУЕТ joint с
    run_time == 0, поэтому минимальное значение здесь — 50 мс.

Сервис /CurrentAngle отдаёт фактические углы — их и показываем оператору.
"""

import logging
import threading
import time

log = logging.getLogger(__name__)

ARM_TOPIC = '/TargetAngle'
ARM_TOPIC_TYPE = 'transbot_msgs/Arm'
ARM_SERVICE = '/CurrentAngle'
ARM_SERVICE_TYPE = 'transbot_msgs/RobotArm'

# id -> (мин, макс, имя по-человечески)
JOINTS = {
    7: (0, 225, 'поворот'),
    8: (30, 270, 'наклон'),
    9: (30, 180, 'захват'),
}

MIN_RUN_TIME = 50
MAX_RUN_TIME = 2000

# Поза «по умолчанию»: рука поднята, захват открыт
HOME_POSE = [
    {'id': 7, 'angle': 180.0, 'run_time': 900},
    {'id': 8, 'angle': 180.0, 'run_time': 900},
    {'id': 9, 'angle': 90.0, 'run_time': 700},
]


class ArmController(object):

    def __init__(self, client):
        self._client = client
        # после таймаута /CurrentAngle не дёргаем сервис несколько секунд:
        # иначе опрос UI (раз в секунду) наслаивает запросы и забивает rosbridge
        self._fail_until = 0.0
        self._last = []
        self._seq = 0
        self._seq_lock = threading.Lock()

    def validate(self, joint):
        joint_id = int(joint.get('id', 0))
        if joint_id not in JOINTS:
            raise ValueError('неизвестный сустав %s (допустимы 7, 8, 9)' % joint_id)
        low, high, name = JOINTS[joint_id]
        angle = float(joint.get('angle', 0))
        if not (low <= angle <= high):
            raise ValueError('сустав %d (%s): угол %.1f вне диапазона %d…%d'
                             % (joint_id, name, angle, low, high))
        run_time = int(joint.get('run_time', 800))
        run_time = max(MIN_RUN_TIME, min(MAX_RUN_TIME, run_time))
        return {'id': joint_id, 'angle': round(angle, 1), 'run_time': run_time}

    def apply(self, joints):
        """Отправить позу. Возвращает то, что реально ушло в ROS."""
        if not joints:
            raise ValueError('пустой список суставов')
        validated = [self.validate(j) for j in joints]

        # драйвер ждёт массив Joint[] в поле joint
        message = {'joint': [
            {'id': j['id'], 'angle': j['angle'], 'run_time': j['run_time']}
            for j in validated
        ]}
        with self._seq_lock:
            self._seq += 1
            seq = self._seq
        self._client.publish(ARM_TOPIC, ARM_TOPIC_TYPE, message)
        # после рестарта backend драйвер может подключиться к /TargetAngle
        # позже первого сообщения — повторяем, пока команда актуальна
        for delay in (0.3, 1.0, 2.0):
            timer = threading.Timer(delay, self._retry_apply, args=(message, seq))
            timer.daemon = True
            timer.start()
        log.info('рука: %s', validated)
        return validated

    def _retry_apply(self, message, seq):
        with self._seq_lock:
            if seq != self._seq:
                return
        try:
            self._client.publish(ARM_TOPIC, ARM_TOPIC_TYPE, message)
        except RuntimeError:
            pass

    def home(self):
        return self.apply(HOME_POSE)

    def read(self):
        """Фактические углы через /CurrentAngle."""
        if time.time() < self._fail_until:
            raise RuntimeError('чтение углов руки временно недоступно')
        try:
            response = self._client.call(ARM_SERVICE, ARM_SERVICE_TYPE, {'apply': ''})
        except RuntimeError:
            self._fail_until = time.time() + 5.0
            raise
        result = []
        for joint in (response or {}).get('RobotArm', {}).get('joint', []) or []:
            result.append({
                'id': int(joint.get('id', 0)),
                'angle': round(float(joint.get('angle', 0)), 1),
            })
        result.sort(key=lambda item: item['id'])
        self._last = result
        return result

    def read_cached(self):
        """Последние успешно прочитанные углы — без обращения к ROS."""
        return list(self._last)
