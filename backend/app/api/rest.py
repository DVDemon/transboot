"""REST API: состояние, телеметрия и команды управления."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import deps
from app.config import settings

router = APIRouter()


class VelRequest(BaseModel):
    linear: float = 0.0
    angular: float = 0.0
    ttl_ms: int = 500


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


@router.get("/motion")
def motion_state(_=Depends(deps.require_token)):
    return deps.motion.snapshot()


@router.post("/cmd/vel")
def cmd_vel(req: VelRequest, _=Depends(deps.require_token)):
    if not deps.client.connected:
        raise HTTPException(status_code=503, detail="rosbridge недоступен")
    try:
        applied = deps.motion.set_velocity(req.linear, req.angular, req.ttl_ms)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return {"accepted": True, **applied}


@router.post("/cmd/stop")
def cmd_stop(_=Depends(deps.require_token)):
    try:
        return deps.motion.stop('api stop')
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
