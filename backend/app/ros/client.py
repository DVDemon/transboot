"""Клиент rosbridge через roslibpy: подписки, публикации, сервисы.

Почему rosbridge, а не нативный rospy — см. docs/architecture.md, D1.

Переподключение — штатное средство roslibpy: фабрика наследует
twisted.ReconnectingClientFactory и сама переподключается, а событие
`on_ready` приходит на каждое (пере)подключение. Поэтому подписки
оформляются в этом обработчике, а не один раз при старте.
"""

import logging
import threading
import time

from roslibpy import Message, Ros, Service, Topic

log = logging.getLogger(__name__)


class RosClient(object):

    def __init__(self, host, port, connect_timeout=5.0):
        self._host = host
        self._port = port
        self._connect_timeout = connect_timeout

        self._lock = threading.RLock()
        self._ros = None
        self._subs = []          # [(topic, msg_type, callback)]
        self._active = []        # активные Topic-объекты
        self._publishers = {}    # (topic, msg_type, latch) -> Topic
        self._advertised = []    # [(topic, msg_type, latch)] — объявляем на каждом ready
        self._services = {}      # (name, srv_type) -> Service
        self._started = False
        self._ready_count = 0
        self._stop = threading.Event()

    # ------------------------------------------------------------------ API

    def start(self):
        """Создаёт соединение и запускает цикл событий (блокирует до первого ready)."""
        if self._started:
            return
        self._ros = Ros(self._host, self._port)
        # ВАЖНО: Ros.on_ready() — одноразовый (once('ready')), поэтому для
        # переподключений нужен постоянный слушатель фабрики.
        self._ros.on('ready', self._handle_ready)
        self._ros.run(timeout=self._connect_timeout)
        self._started = True
        log.info("rosbridge подключён: %s:%s", self._host, self._port)
        threading.Thread(target=self._watch, name="ros-watch", daemon=True).start()

    def _watch(self):
        """Логирует переходы «связь есть / нет». Переподключение делает roslibpy."""
        was = None
        while not self._stop.is_set():
            now = self.connected
            if now != was:
                if now:
                    log.info("связь с rosbridge установлена")
                else:
                    log.warning("связь с rosbridge потеряна — переподключаюсь")
                was = now
            time.sleep(1.0)

    def stop(self):
        self._stop.set()
        if self._ros is not None:
            try:
                self._ros.close()
            except Exception:  # noqa: BLE001
                pass

    @property
    def connected(self):
        return bool(self._ros is not None and self._ros.is_connected)

    @property
    def ready_count(self):
        return self._ready_count

    def subscribe(self, topic, msg_type, callback):
        """Регистрирует подписку. Если связь уже есть — подписывается сразу."""
        with self._lock:
            self._subs.append((topic, msg_type, callback))
            ready = self.connected
        if ready:
            self._subscribe_one(topic, msg_type, callback)

    def advertise(self, topic, msg_type, latch=False):
        """Объявить топик заранее, не дожидаясь первой публикации.

        Иначе подписчик (драйвер, watchdog) не может подключиться к rosbridge,
        пока backend ни разу не отправил сообщение, и первая команда теряется.
        """
        item = (topic, msg_type, bool(latch))
        with self._lock:
            if item not in self._advertised:
                self._advertised.append(item)
            ready = self.connected
        if ready:
            self._advertise_one(topic, msg_type, bool(latch))

    def _advertise_one(self, topic, msg_type, latch):
        key = (topic, msg_type, bool(latch))
        with self._lock:
            if key in self._publishers:
                return
            pub = Topic(self._ros, topic, msg_type, latch=bool(latch))
            self._publishers[key] = pub

    def publish(self, topic, msg_type, data, latch=False):
        """Публикация. RuntimeError, если моста нет — вызывающий решает, что делать.

        latch=True держит последнее сообщение на стороне rosbridge: подписчик,
        подключившийся позже (например, драйвер после перезапуска backend),
        сразу получит последнюю команду.
        """
        key = (topic, msg_type, bool(latch))
        with self._lock:
            if not self.connected:
                raise RuntimeError("rosbridge недоступен")
            pub = self._publishers.get(key)
            if pub is None:
                pub = Topic(self._ros, topic, msg_type, latch=bool(latch))
                self._publishers[key] = pub
        pub.publish(Message(data))

    def call(self, name, srv_type, request, timeout=3.0):
        """Синхронный вызов ROS-сервиса."""
        with self._lock:
            if not self.connected:
                raise RuntimeError("rosbridge недоступен")
            service = self._services.get((name, srv_type))
            if service is None:
                service = Service(self._ros, name, srv_type)
                self._services[(name, srv_type)] = service

        result = {}
        done = threading.Event()

        def _ok(response):
            result["value"] = response
            done.set()

        def _err(error):
            result["error"] = error
            done.set()

        service.call(request, _ok, _err)
        if not done.wait(timeout):
            # не кэшируем «мёртвый» Service: если сервис ещё не был готов
            # на старте, следующий вызов должен создать объект заново
            self._drop_service(name, srv_type)
            raise RuntimeError("таймаут вызова сервиса %s" % name)
        if "error" in result:
            self._drop_service(name, srv_type)
            raise RuntimeError("сервис %s: %s" % (name, result["error"]))
        return result.get("value")

    def _drop_service(self, name, srv_type):
        with self._lock:
            self._services.pop((name, srv_type), None)

    # --------------------------------------------------------- внутреннее

    def _handle_ready(self, _proto=None):
        """Вызывается на КАЖДОЕ подключение: пересоздаём подписки.
        Старые Topic-объекты привязаны к оборванному соединению, поэтому
        подписки оформляются заново."""
        with self._lock:
            self._ready_count += 1
            self._active = []
            self._publishers.clear()
            self._services.clear()
            subs = list(self._subs)
        log.info("rosbridge готов (подключение #%d), подписок: %d",
                 self._ready_count, len(subs))
        for topic, msg_type, callback in subs:
            self._subscribe_one(topic, msg_type, callback)
        with self._lock:
            advertised = list(self._advertised)
        for topic, msg_type, latch in advertised:
            self._advertise_one(topic, msg_type, latch)

    def _subscribe_one(self, topic, msg_type, callback):
        try:
            sub = Topic(self._ros, topic, msg_type)
            sub.subscribe(callback)
            with self._lock:
                self._active.append(sub)
        except Exception as exc:  # noqa: BLE001
            log.warning("не удалось подписаться на %s: %s", topic, exc)
