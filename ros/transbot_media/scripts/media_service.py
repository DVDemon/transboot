#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Медиа-сервис Transbot: ROS-изображения -> GStreamer -> RTSP -> MediaMTX -> WebRTC.

Почему так:
  * изображения берутся из ROS напрямую: Python 3 на этой машине не получает
    большие Image-сообщения (проверено), а Python 2.7 + rospy работает штатно;
  * кодирование — аппаратный H.264 (nvv4l2h264enc), без нагрузки на CPU;
  * вещание идёт в MediaMTX по RTSP, а MediaMTX отдаёт браузеру уже WebRTC (WHEP).
    Так поток кодируется ОДИН раз, сколько бы ни было зрителей
    (webrtcbin в GStreamer 1.14 на этой сборке не даёт создать пады).

Потоки:
  rgb   — MJPEG штатного приложения (http://127.0.0.1:6500/video_feed).
          Топик /image использовать нельзя: /image_msg штатное приложение
          публикует только по запросу, и тот не идёт.
  depth — /camera/depth/image_raw   (16UC1, раскрашивается в JET)

Запуск:
  rosrun transbot_media media_service.py
"""

import threading
import time
import urllib2

import cv2
import numpy as np
import rospy
from sensor_msgs.msg import Image

import gi

gi.require_version('Gst', '1.0')
from gi.repository import Gst  # noqa: E402

Gst.init(None)

PIPELINE_TEMPLATE = """
appsrc name=src is-live=true format=time do-timestamp=true max-bytes=3000000
    caps=video/x-raw,format=BGRx,width={width},height={height},framerate={fps}/1
! nvvidconv
! video/x-raw(memory:NVMM),format=NV12
! nvv4l2h264enc bitrate={bitrate} preset-level=1 insert-sps-pps=true iframeinterval=15
! h264parse config-interval=1
! rtspclientsink location={rtsp_url} protocols=tcp+udp-mcast+udp latency=0
"""


def _encode_depth(msg):
    """16UC1 (мм) -> цветная карта. 0 = нет данных (чёрный), 0.3..3 м -> JET."""
    raw = np.frombuffer(msg.data, dtype=np.uint16).reshape((msg.height, msg.width))
    near, far = 300, 3000
    scaled = np.clip((raw.astype(np.int32) - near) * 255 // (far - near), 0, 255)
    colored = cv2.applyColorMap(scaled.astype(np.uint8), cv2.COLORMAP_JET)
    colored[raw < 200] = (0, 0, 0)          # нет данных -> чёрный
    return colored


def _mjpeg_frames(url, publisher, stop):
    """Читает multipart MJPEG и отдаёт кадры. Кадры вырезаем по маркерам JPEG."""
    while not stop.is_set():
        try:
            resp = urllib2.urlopen(url, timeout=5)
            buf = b''
            while not stop.is_set():
                chunk = resp.read(8192)
                if not chunk:
                    break
                buf += chunk
                if len(buf) > 4000000:
                    buf = buf[-1000000:]
                while True:
                    start = buf.find(b'\xff\xd8')
                    if start < 0:
                        break
                    end = buf.find(b'\xff\xd9', start + 2)
                    if end < 0:
                        break
                    jpg = buf[start:end + 2]
                    buf = buf[end + 2:]
                    if not publisher.due():
                        continue        # кадр не нужен — не тратим CPU на JPEG
                    frame = cv2.imdecode(np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if frame is not None:
                        publisher.push(frame)
        except Exception as exc:  # noqa: BLE001
            rospy.logwarn_throttle(10.0, '[media] MJPEG %s: %s', url, exc)
            time.sleep(2.0)


class Publisher(object):
    """Один поток: appsrc -> аппаратный H.264 -> RTSP в MediaMTX."""

    def __init__(self, name, source, fps, bitrate, rtsp_base):
        self.name = name
        self.source = source
        self.fps = fps
        self.bitrate = bitrate
        self.rtsp_url = rtsp_base.rstrip('/') + '/' + name
        self.pipeline = None
        self.appsrc = None
        self._lock = threading.Lock()
        self._last_push = 0.0
        self._frames = 0
        self._bus = None
        self._stop = threading.Event()

    # ------------------------------------------------------------ pipeline

    def start(self):
        desc = PIPELINE_TEMPLATE.format(width=640, height=480, fps=self.fps,
                                        bitrate=self.bitrate, rtsp_url=self.rtsp_url)
        try:
            self.pipeline = Gst.parse_launch(desc)
        except Exception as exc:  # noqa: BLE001
            rospy.logerr('[media] %s: не удалось собрать pipeline: %s', self.name, exc)
            return False
        self.appsrc = self.pipeline.get_by_name('src')
        self.pipeline.set_state(Gst.State.PLAYING)
        self._bus = self.pipeline.get_bus()
        threading.Thread(target=self._watch_bus, name='bus-' + self.name).start()
        rospy.loginfo('[media] %s: публикация в %s', self.name, self.rtsp_url)
        return True

    def _watch_bus(self):
        while not self._stop.is_set():
            msg = self._bus.timed_pop_filtered(
                500 * Gst.MSECOND, Gst.MessageType.ERROR | Gst.MessageType.EOS)
            if msg is None:
                continue
            if msg.type == Gst.MessageType.ERROR:
                err, dbg = msg.parse_error()
                rospy.logerr('[media] %s: ошибка конвейера: %s', self.name, err)
                self._restart()
            else:
                rospy.logwarn('[media] %s: EOS, перезапуск', self.name)
                self._restart()

    def _restart(self):
        time.sleep(2.0)
        self.stop()
        self.start()

    def stop(self):
        if self.pipeline is not None:
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None

    # --------------------------------------------------------------- кадры

    def due(self):
        """Пора ли обрабатывать следующий кадр. Экономит CPU: декодируем
        и раскрашиваем только те кадры, что реально уйдут в энкодер."""
        if self.appsrc is None:
            return False
        return (time.time() - self._last_push) >= (1.0 / float(self.fps))

    def push(self, frame):
        if self.appsrc is None:
            return
        now = time.time()
        if now - self._last_push < (1.0 / float(self.fps)):
            return                      # не гоняем энкодер чаще нужного
        try:
            # BGRx отдаём напрямую в nvvidconv: конвертация цвета идёт на VIC,
            # а не в программном videoconvert (экономия CPU на Nano)
            if frame.ndim == 3 and frame.shape[2] == 3:
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
            buf = Gst.Buffer.new_wrapped(frame.tobytes())
            with self._lock:
                self.appsrc.emit('push-buffer', buf)
            self._last_push = now
            self._frames += 1
        except Exception as exc:  # noqa: BLE001
            rospy.logwarn_throttle(10.0, '[media] %s: push-buffer: %s', self.name, exc)


def main():
    rospy.init_node('transbot_media', anonymous=False)

    fps = int(rospy.get_param('~fps', 15))
    rgb_bitrate = int(rospy.get_param('~rgb_bitrate', 2500000))
    depth_bitrate = int(rospy.get_param('~depth_bitrate', 1500000))
    rtsp_base = rospy.get_param('~rtsp_base', 'rtsp://127.0.0.1:8554')
    mjpeg_url = rospy.get_param('~mjpeg_url', 'http://127.0.0.1:6500/video_feed')
    depth_topic = rospy.get_param('~depth_topic', '/camera/depth/image_raw')

    rgb = Publisher('rgb', mjpeg_url, fps, rgb_bitrate, rtsp_base)
    depth = Publisher('depth', depth_topic, fps, depth_bitrate, rtsp_base)
    active = [p for p in (rgb, depth) if p.start()]
    if not active:
        rospy.logerr('[media] ни одного активного потока')
        return

    stop = threading.Event()

    if rgb in active:
        t = threading.Thread(target=_mjpeg_frames, args=(mjpeg_url, rgb, stop),
                             name='mjpeg-rgb')
        t.daemon = True
        t.start()
        rospy.loginfo('[media] rgb <- %s', mjpeg_url)

    if depth in active:
        def _depth_cb(msg):
            if not depth.due():
                return                  # лишние 30 Гц нам не нужны
            try:
                frame = _encode_depth(msg)
            except Exception as exc:  # noqa: BLE001
                rospy.logwarn_throttle(10.0, '[media] depth decode: %s', exc)
                return
            depth.push(frame)

        rospy.Subscriber(depth_topic, Image, _depth_cb, queue_size=1, buff_size=2 ** 24)
        rospy.loginfo('[media] depth <- %s', depth_topic)

    rospy.loginfo('[media] готово: %s',
                  ', '.join('%s@%dfps' % (p.name, p.fps) for p in active))
    rospy.spin()
    stop.set()
    for p in active:
        p.stop()


if __name__ == '__main__':
    main()
