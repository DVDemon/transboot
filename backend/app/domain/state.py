"""Агрегированное состояние робота.

Все обработчики rosbridge пишут сюда под локом; HTTP/WS-слой читает снапшот.
Никакой бизнес-логики — только накопление и минимальные производные величины.
"""

import json
import math
import threading
import time
from collections import deque

from app.domain.battery import describe as describe_battery


class RobotState(object):

    def __init__(self, scan_hz_window=20):
        self._lock = threading.Lock()
        self._scan_stamps = deque(maxlen=scan_hz_window)
        self._clear()

    def reset(self):
        with self._lock:
            self._scan_stamps.clear()
            self._clear()

    def _clear(self):
        """Обнуление полей. Вызывать только под self._lock."""
        self.voltage = None
        self.edition = None
        self.pose = {"x": 0.0, "y": 0.0, "yaw": 0.0}
        self.vel = {"linear": 0.0, "angular": 0.0}
        self.imu = {"ax": 0.0, "ay": 0.0, "az": 0.0,
                    "gx": 0.0, "gy": 0.0, "gz": 0.0}
        self.scan = {"angle_min": 0.0, "angle_max": 0.0,
                     "angle_increment": 0.0, "ranges": []}
        self.scan_hz = 0.0
        self.scan_json = json.dumps({"ts": None, "angle_min": 0.0,
                                     "angle_increment": 0.0, "ranges": []})
        self.last_scan_ts = None
        self.counters = {"scan": 0, "odom": 0, "voltage": 0, "imu": 0}

    # ---------------------------------------------------------- обработчики

    def on_voltage(self, msg):
        with self._lock:
            self.voltage = float(msg.get("Voltage", 0.0))
            self.counters["voltage"] += 1

    def on_edition(self, msg):
        with self._lock:
            self.edition = float(msg.get("edition", 0.0))

    def on_odom(self, msg):
        pose = msg.get("pose", {}).get("pose", {})
        pos = pose.get("position", {})
        quat = pose.get("orientation", {})
        yaw = _yaw_from_quat(quat)
        twist = msg.get("twist", {}).get("twist", {})
        with self._lock:
            self.pose = {"x": round(float(pos.get("x", 0.0)), 4),
                         "y": round(float(pos.get("y", 0.0)), 4),
                         "yaw": round(yaw, 4)}
            self.vel = {"linear": round(float(twist.get("linear", {}).get("x", 0.0)), 4),
                        "angular": round(float(twist.get("angular", {}).get("z", 0.0)), 4)}
            self.counters["odom"] += 1

    def on_imu(self, msg):
        lin = msg.get("linear_acceleration", {})
        ang = msg.get("angular_velocity", {})
        with self._lock:
            self.imu = {"ax": round(float(lin.get("x", 0.0)), 3),
                        "ay": round(float(lin.get("y", 0.0)), 3),
                        "az": round(float(lin.get("z", 0.0)), 3),
                        "gx": round(float(ang.get("x", 0.0)), 4),
                        "gy": round(float(ang.get("y", 0.0)), 4),
                        "gz": round(float(ang.get("z", 0.0)), 4)}
            self.counters["imu"] += 1

    def on_scan(self, msg):
        now = time.time()
        ranges = msg.get("ranges", []) or []
        step = max(1, int(math.ceil(len(ranges) / 360.0))) if ranges else 1
        with self._lock:
            self._scan_stamps.append(now)
            self.last_scan_ts = now
            if len(self._scan_stamps) >= 2:
                span = self._scan_stamps[-1] - self._scan_stamps[0]
                if span > 0:
                    self.scan_hz = round((len(self._scan_stamps) - 1) / span, 2)
            frame = {
                "ts": round(now, 3),
                "angle_min": round(float(msg.get("angle_min", 0.0)), 4),
                "angle_increment": round(float(msg.get("angle_increment", 0.0)) * step, 5),
                # inf в JSON не сериализуется -> заменяем на null
                "ranges": [None if _is_bad(v) else round(v, 2) for v in ranges[::step]],
            }
            self.scan = frame
            # сериализуем ОДИН раз на кадр, а не на каждый HTTP-запрос
            self.scan_json = json.dumps(frame)
            self.counters["scan"] += 1

    # ------------------------------------------------------------- чтение

    def snapshot(self):
        with self._lock:
            now = time.time()
            return {
                "ts": now,
                "battery": describe_battery(self.voltage),
                "edition": self.edition,
                "pose": dict(self.pose),
                "vel": dict(self.vel),
                "imu": dict(self.imu),
                "scan_hz": self.scan_hz,
                "scan_age": None if self.last_scan_ts is None else round(now - self.last_scan_ts, 2),
                "counters": dict(self.counters),
            }

    def scan_frame(self):
        with self._lock:
            return {
                "ts": self.last_scan_ts,
                "angle_min": self.scan["angle_min"],
                "angle_increment": self.scan["angle_increment"],
                "ranges": list(self.scan["ranges"]),
            }


def _is_bad(value):
    """rosbridge отдаёт inf как null — такие значения в JSON не сериализуются."""
    if value is None:
        return True
    try:
        num = float(value)
    except (TypeError, ValueError):
        return True
    return num != num or num in (float("inf"), float("-inf"))


def _yaw_from_quat(quat):
    x = float(quat.get("x", 0.0))
    y = float(quat.get("y", 0.0))
    z = float(quat.get("z", 0.0))
    w = float(quat.get("w", 1.0))
    siny = 2.0 * (w * z + x * y)
    cosy = 1.0 - 2.0 * (y * y + z * z)
    return math.atan2(siny, cosy)
