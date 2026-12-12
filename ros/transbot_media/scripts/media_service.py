#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Медиа-сервис Transbot: ROS-изображения -> GStreamer -> RTSP -> MediaMTX -> WebRTC.

Схема и почему так — docs/architecture.md, раздел 10.4.

Режим экономии: кодируется только тот поток, который сейчас смотрит оператор.
Переключение приходит по топику /media/active (std_msgs/String: "rgb" | "depth"),
backend публикует его при смене вкладки в UI. Неактивный пайплайн переводится
в NULL — освобождаются аппаратный энкодер, nvvidconv и копии кадров.

Потоки:
  rgb   — MJPEG штатного приложения (http://127.0.0.1:6500/video_feed)
  depth — /camera/depth/image_raw (16UC1, раскрашивается в JET)

Запуск:
  rosrun transbot_media media_service.py
"""

import threading
import time
import urllib2

import cv2
import gi
import numpy as np
import rospy
from sensor_msgs.msg import Image
from std_msgs.msg import String

gi.require_version('Gst', '1.0')
from gi.repository import Gst  # noqa: E402

Gst.init(None)

PIPELINE_TEMPLATE = """
appsrc name=src is-live=true format=time do-timestamp=true max-bytes=2000000
    caps=video/x-raw,format=BGRx,width={width},height={height},framerate={fps}/1
! nvvidconv
! video/x-raw(memory:NVMM),format=NV12
! nvv4l2h264enc bitrate={bitrate} preset-level=1 insert-sps-pps=true iframeinterval=15
! h264parse config-interval=1
! rtspclientsink location={rtsp_url} protocols=tcp+udp-mcast+udp latency=0
"""


def _encode_depth(msg, width, height):
    """16UC1 (мм) -> цветная карта. 0 = нет данных (чёрный), 0.3..3 м -> JET."""
    raw = np.frombuffer(msg.data, dtype=np.uint16).reshape((msg.height, msg.width))
    if (msg.width, msg.height) != (width, height):
        raw = cv2.resize(raw, (width, height), interpolation=cv2.INTER_NEAREST)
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
                        continue    # кадр не нужен — не тратим CPU на JPEG
                    frame = cv2.imdecode(np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if frame is not None:
                        if (frame.shape[1], frame.shape[0]) != (publisher.width, publisher.height):
                            frame = cv2.resize(frame, (publisher.width, publisher.height),
                                               interpolation=cv2.INTER_AREA)
                        publisher.push(frame)
        except Exception as exc:  # noqa: BLE001
            rospy.logwarn_throttle(10.0, '[media] MJPEG %s: %s', url, exc)
            time.sleep(2.0)


class Publisher(object):
    """Один поток: appsrc -> аппаратный H.264 -> RTSP в MediaMTX."""

    def __init__(self, name, source, width, height, fps, bitrate, rtsp_base,
                 enabled=False):
        self.name = name
        self.source = source
        self.width = width
        self.height = height
        self.fps = fps
        self.bitrate = bitrate
        self.rtsp_url = rtsp_base.rstrip('/') + '/' + name
        self.pipeline = None
        self.appsrc = None
        self._lock = threading.Lock()
        self._last_push = 0.0
        self._frames = 0
        self._bus_thread = None
        self._stop = threading.Event()
        if enabled:
            self.enable()

    # ------------------------------------------------------------ жизнь

    def enable(self):
        if self.pipeline is not None:
            return
        desc = PIPELINE_TEMPLATE.format(width=self.width, height=self.height,
                                        fps=self.fps, bitrate=self.bitrate,
                                        rtsp_url=self.rtsp_url)
        try:
            pipeline = Gst.parse_launch(desc)
        except Exception as exc:  # noqa: BLE001
            rospy.logerr('[media] %s: не удалось собрать pipeline: %s', self.name, exc)
            return
        self.pipeline = pipeline
        self.appsrc = pipeline.get_by_name('src')
        pipeline.set_state(Gst.State.PLAYING)
        bus = pipeline.get_bus()
        self._bus_thread = threading.Thread(target=self._watch_bus, args=(bus,),
                                            name='bus-' + self.name)
        self._bus_thread.daemon = True
        self._bus_thread.start()
        rospy.loginfo('[media] %s включён (%dx%d@%d -> %s)', self.name,
                      self.width, self.height, self.fps, self.rtsp_url)

    def disable(self):
        if self.pipeline is None:
            return
        self._stop.set()
        self.pipeline.set_state(Gst.State.NULL)
        self.pipeline = None
        self.appsrc = None
        self._stop = threading.Event()
        rospy.loginfo('[media] %s выключен (экономия CPU)', self.name)

    def _watch_bus(self, bus):
        while not self._stop.is_set():
            msg = bus.timed_pop_filtered(500 * Gst.MSECOND,
                                         Gst.MessageType.ERROR | Gst.MessageType.EOS)
            if msg is None:
                continue
            if msg.type == Gst.MessageType.ERROR:
                err, _dbg = msg.parse_error()
                rospy.logerr('[media] %s: ошибка конвейера: %s', self.name, err)
            break
        if not self._stop.is_set():
            # конвейер упал — пересоберём через пару секунд
            time.sleep(2.0)
            if not self._stop.is_set():
                self.pipeline = None
                self.appsrc = None
                self.enable()

    # --------------------------------------------------------------- кадры

    def due(self):
        """Пора ли обрабатывать следующий кадр (и включён ли поток вообще)."""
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

    rtsp_base = rospy.get_param('~rtsp_base', 'rtsp://127.0.0.1:8554')
    mjpeg_url = rospy.get_param('~mjpeg_url', 'http://127.0.0.1:6500/video_feed')
    depth_topic = rospy.get_param('~depth_topic', '/camera/depth/image_raw')

    rgb = Publisher('rgb', mjpeg_url,
                    width=int(rospy.get_param('~rgb_width', 480)),
                    height=int(rospy.get_param('~rgb_height', 360)),
                    fps=int(rospy.get_param('~rgb_fps', 10)),
                    bitrate=int(rospy.get_param('~rgb_bitrate', 1200000)),
                    rtsp_base=rtsp_base, enabled=True)

    depth = Publisher('depth', depth_topic,
                      width=int(rospy.get_param('~depth_width', 320)),
                      height=int(rospy.get_param('~depth_height', 240)),
                      fps=int(rospy.get_param('~depth_fps', 5)),
                      bitrate=int(rospy.get_param('~depth_bitrate', 600000)),
                      rtsp_base=rtsp_base, enabled=False)

    default = rospy.get_param('~active_stream', 'rgb')
    if default == 'depth':
        rgb.disable()
        depth.enable()

    stop = threading.Event()

    mjpeg_thread = threading.Thread(target=_mjpeg_frames, args=(mjpeg_url, rgb, stop),
                                    name='mjpeg-rgb')
    mjpeg_thread.daemon = True
    mjpeg_thread.start()

    def _depth_cb(msg):
        if not depth.due():
            return
        try:
            depth.push(_encode_depth(msg, depth.width, depth.height))
        except Exception as exc:  # noqa: BLE001
            rospy.logwarn_throttle(10.0, '[media] depth decode: %s', exc)

    rospy.Subscriber(depth_topic, Image, _depth_cb, queue_size=1, buff_size=2 ** 24)

    def _on_active(msg):
        """Переключение активного потока: кодируем только то, что смотрят."""
        name = (msg.data or '').strip()
        if name == 'rgb':
            depth.disable()
            rgb.enable()
        elif name == 'depth':
            rgb.disable()
            depth.enable()
        else:
            rospy.logwarn('[media] неизвестный поток: %r', name)

    rospy.Subscriber('/media/active', String, _on_active, queue_size=1)

    rospy.loginfo('[media] готово; активен поток «%s»', default)
    rospy.spin()
    stop.set()


if __name__ == '__main__':
    main()
