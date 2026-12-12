#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Watchdog команд движения.

Подписывается на входной топик (по умолчанию /cmd_vel_web), ретранслирует
команды в /cmd_vel с заданной частотой. Если за `timeout` секунд новых команд
не было — публикует нулевую скорость и замолкает, чтобы робот не продолжал
ехать после обрыва связи с оператором.

Важно: у штатного драйвера transbot_node НЕТ собственного таймаута, поэтому
этот узел — единственная защита от «убежавшего» робота.
"""

import rospy
from geometry_msgs.msg import Twist


class CmdVelWatchdog(object):

    def __init__(self):
        self.timeout = float(rospy.get_param('~timeout', 0.3))
        self.rate_hz = float(rospy.get_param('~rate', 10.0))
        in_topic = rospy.get_param('~in_topic', '/cmd_vel_web')
        out_topic = rospy.get_param('~out_topic', '/cmd_vel')

        self._cmd = Twist()
        self._stamp = rospy.Time(0)
        self._active = False
        self._stopped = True

        self._pub = rospy.Publisher(out_topic, Twist, queue_size=10)
        self._sub = rospy.Subscriber(in_topic, Twist, self._on_cmd, queue_size=10)

        period = 1.0 / self.rate_hz if self.rate_hz > 0 else 0.1
        rospy.Timer(rospy.Duration(period), self._tick)

        rospy.loginfo("[watchdog] %s -> %s | timeout=%.2fs rate=%.1fHz",
                      in_topic, out_topic, self.timeout, self.rate_hz)

    def _on_cmd(self, msg):
        self._cmd = msg
        self._stamp = rospy.Time.now()
        self._active = True
        self._stopped = False

    def _tick(self, _event):
        if not self._active:
            return

        age = (rospy.Time.now() - self._stamp).to_sec()
        if age <= self.timeout:
            self._pub.publish(self._cmd)
            return

        if not self._stopped:
            stop = Twist()
            self._pub.publish(stop)
            self._pub.publish(stop)
            self._stopped = True
            self._active = False
            rospy.logwarn("[watchdog] команд нет %.2fs — аварийный стоп", age)


if __name__ == '__main__':
    rospy.init_node('cmd_vel_watchdog', anonymous=False)
    CmdVelWatchdog()
    rospy.spin()
