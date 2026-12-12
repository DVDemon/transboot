"""REST API. Фаза 1: здоровье и состояние. Команды добавятся в M2/M3."""

from fastapi import APIRouter, Depends

from app import deps
from app.config import settings

router = APIRouter()


@router.get("/health")
def health(_=Depends(deps.require_token)):
    snap = deps.state.snapshot()
    return {
        "ok": True,
        "rosbridge": {
            "host": settings.rosbridge_host,
            "port": settings.rosbridge_port,
            "connected": deps.client.connected,
        },
        "topics": snap["counters"],
        "scan_hz": snap["scan_hz"],
        "scan_age": snap["scan_age"],
    }


@router.get("/state")
def get_state(_=Depends(deps.require_token)):
    snap = deps.state.snapshot()
    snap["rosbridge_connected"] = deps.client.connected
    return snap


@router.get("/scan")
def get_scan(_=Depends(deps.require_token)):
    return deps.state.scan_frame()
