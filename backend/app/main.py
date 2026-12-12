"""Transbot backend — HTTP/WS-фасад над ROS.

Запуск (разработка):
    cd backend && python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000

Архитектура: docs/architecture.md
"""

import logging
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import deps
from app.api.rest import router as rest_router
from app.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("transbot")

app = FastAPI(title="Transbot API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # фаза 1: SPA раздаётся с этого же хоста
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(rest_router, prefix="/api")


@app.middleware("http")
async def no_store_index(request, call_next):
    """index.html не кешируем: после пересборки фронта имя бандла меняется,
    и закешированный HTML ссылался бы на несуществующий файл."""
    response = await call_next(request)
    if request.url.path in ("/", "/index.html"):
        response.headers["Cache-Control"] = "no-store, must-revalidate"
    return response


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.on_event("startup")
def _startup():
    if not settings.api_token:
        log.warning("API_TOKEN не задан — авторизация выключена (только для отладки)")
    deps.wire_subscriptions()
    deps.client.start()
    deps.motion.start()
    log.info("backend стартовал, rosbridge %s:%s",
             settings.rosbridge_host, settings.rosbridge_port)


@app.on_event("shutdown")
def _shutdown():
    # при выключении backend робот не должен продолжать ехать
    try:
        deps.motion.stop('backend shutdown')
    except Exception:  # noqa: BLE001
        pass
    deps.motion.stop_guard()
    deps.client.stop()


@app.get("/healthz")
def root():
    return {"name": "transbot-backend", "version": app.version,
            "docs": "/docs", "api": "/api/state"}


# Собранная SPA раздаётся тем же процессом (см. docs/architecture.md, D4).
_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_dist), html=True), name="ui")
    log.info("SPA подключена из %s", _dist)
else:
    log.warning("frontend/dist не найден — SPA не раздаётся")
