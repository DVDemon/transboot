"""Transbot backend — HTTP/WS-фасад над ROS.

Запуск (разработка):
    cd backend && python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000

Архитектура: docs/architecture.md
"""

import logging
from pathlib import Path

from fastapi import FastAPI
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


@app.on_event("startup")
def _startup():
    if not settings.api_token:
        log.warning("API_TOKEN не задан — авторизация выключена (только для отладки)")
    deps.wire_subscriptions()
    deps.client.start()
    log.info("backend стартовал, rosbridge %s:%s",
             settings.rosbridge_host, settings.rosbridge_port)


@app.on_event("shutdown")
def _shutdown():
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
