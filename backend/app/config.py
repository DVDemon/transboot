"""Конфигурация backend'а. Всё, что может отличаться между запусками, — из окружения."""

import os


def _env(name, default=""):
    return os.environ.get(name, default)


class Settings(object):

    def __init__(self):
        # rosbridge (только localhost — см. docs/architecture.md, D6)
        self.rosbridge_host = _env("ROSBRIDGE_HOST", "127.0.0.1")
        self.rosbridge_port = int(_env("ROSBRIDGE_PORT", "9090"))

        # HTTP API
        self.api_host = _env("API_HOST", "0.0.0.0")
        self.api_port = int(_env("API_PORT", "8000"))
        # Пусто = без авторизации (только для отладки на борту).
        self.api_token = _env("API_TOKEN", "")

        # Источник MJPEG (штатный web_video_server)
        self.video_base_url = _env("VIDEO_BASE_URL", "http://127.0.0.1:8080")

        # Сколько точек лидара отдавать в браузер
        self.scan_points_out = int(_env("SCAN_POINTS_OUT", "360"))

        # Пределы управления (дублируют драйвер, см. docs/architecture.md, D6)
        self.max_linear = float(_env("MAX_LINEAR", "0.4"))
        self.max_angular = float(_env("MAX_ANGULAR", "2.0"))

        # Камера: pan — смещение от «прямо» (центр 90°), а не абсолютный угол.
        # Диапазон ±CAMERA_PAN_RANGE; при механических ограничениях сузить.
        self.camera_pan_center = int(_env("CAMERA_PAN_CENTER", "90"))
        self.camera_pan_range = int(_env("CAMERA_PAN_RANGE", "45"))
        # На этом роботе канал 2 крутит камеру в сторону, противоположную
        # знаку offset. CAMERA_PAN_INVERT=0 вернёт прямое направление.
        self.camera_pan_invert = _env("CAMERA_PAN_INVERT", "1") not in ("0", "false", "False", "")


settings = Settings()
