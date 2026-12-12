"""Общие объекты приложения: клиент rosbridge, состояние, проверка токена."""

import logging

from fastapi import Header, HTTPException

from app.config import settings
from app.domain.accessories import AccessoriesController
from app.domain.arm import ArmController
from app.domain.motion import MotionController
from app.domain.state import RobotState
from app.ros.client import RosClient

log = logging.getLogger(__name__)

client = RosClient(settings.rosbridge_host, settings.rosbridge_port)
state = RobotState()
motion = MotionController(client,
                          max_linear=settings.max_linear,
                          max_angular=settings.max_angular)
arm = ArmController(client)
accessories = AccessoriesController(
    client,
    pan_center=settings.camera_pan_center,
    pan_range=settings.camera_pan_range,
    pan_invert=settings.camera_pan_invert,
)


def wire_subscriptions():
    """Подписки на топики, из которых собирается состояние."""
    client.subscribe("/voltage", "transbot_msgs/Battery", state.on_voltage)
    client.subscribe("/edition", "transbot_msgs/Edition", state.on_edition)
    client.subscribe("/odom", "nav_msgs/Odometry", state.on_odom)
    # /imu/data намеренно не подписываем: в UI он не используется, а поток
    # 30 Гц через rosbridge заметно грузит CPU Jetson.
    client.subscribe("/scan", "sensor_msgs/LaserScan", state.on_scan)
    # командные топики объявляем сразу: иначе драйвер и watchdog не могут
    # подписаться, пока backend не отправит первую команду
    client.advertise("/TargetAngle", "transbot_msgs/Arm")
    client.advertise("/cmd_vel_web", "geometry_msgs/Twist")
    client.advertise("/media/active", "std_msgs/String")
    client.advertise("/PWMServo", "transbot_msgs/PWMServo", latch=True)


def require_token(authorization: str = Header(default="")):
    """Bearer-токен. Пустой API_TOKEN в конфиге = авторизация выключена (только для отладки)."""
    if not settings.api_token:
        return True
    expected = "Bearer %s" % settings.api_token
    if authorization != expected:
        raise HTTPException(status_code=401, detail="неверный токен")
    return True
