"""REST API: состояние, телеметрия и команды управления."""

from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from app import deps
from app.config import settings

router = APIRouter()


class VelRequest(BaseModel):
    linear: float = 0.0
    angular: float = 0.0
    ttl_ms: int = 500


class JointRequest(BaseModel):
    id: int
    angle: float
    run_time: int = 800


class ArmRequest(BaseModel):
    joints: List[dict]


class GimbalRequest(BaseModel):
    tilt: Optional[float] = None


class PanRequest(BaseModel):
    offset: float


class LightRequest(BaseModel):
    effect: int
    speed: int = 5


class HeadlightRequest(BaseModel):
    level: int


class BuzzerRequest(BaseModel):
    ms: int = 200


class MediaActiveRequest(BaseModel):
    stream: str


_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"


@router.get("/version")
def get_version():
    """Идентификатор собранного фронтенда — чтобы UI замечал, что устарел."""
    try:
        build = (_DIST / "build-id.txt").read_text().strip()
    except OSError:
        build = None
    return {"build": build}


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
    # готовый JSON, сериализованный в момент прихода кадра
    return Response(content=deps.state.scan_json, media_type="application/json")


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


# ---------------------------------------------------------------- рука

ARM_LIMITS = {"7": [0, 225], "8": [30, 270], "9": [30, 180]}


@router.get("/arm")
def arm_state(_=Depends(deps.require_token)):
    """Кэш последних углов. ROS-сервис не вызывается: опрос /CurrentAngle
    через rosbridge блокирует очередь команд (включая поворот камеры)."""
    return {"joints": deps.arm.read_cached(), "limits": ARM_LIMITS, "cached": True}


@router.post("/arm/read")
def arm_read(_=Depends(deps.require_token)):
    """Один явный вызов /CurrentAngle — по кнопке в UI."""
    try:
        return {"joints": deps.arm.read(), "limits": ARM_LIMITS, "cached": False}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/cmd/arm")
def cmd_arm(req: ArmRequest, _=Depends(deps.require_token)):
    if not deps.client.connected:
        raise HTTPException(status_code=503, detail="rosbridge недоступен")
    try:
        applied = deps.arm.apply(req.joints)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return {"accepted": True, "joints": applied}


@router.post("/cmd/arm/home")
def cmd_arm_home(_=Depends(deps.require_token)):
    try:
        return {"accepted": True, "joints": deps.arm.home()}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc))


# ------------------------------------------------------------- периферия

@router.post("/cmd/gimbal")
def cmd_gimbal(req: GimbalRequest, _=Depends(deps.require_token)):
    try:
        return deps.accessories.gimbal(req.tilt)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


# ------------------------------------------------------------- камера

@router.get("/camera/pan")
def camera_pan_state(_=Depends(deps.require_token)):
    """Текущее смещение камеры от положения «прямо» (−45…+45°)."""
    return deps.accessories.pan_state()


@router.post("/camera/pan")
def camera_pan(req: PanRequest, _=Depends(deps.require_token)):
    """Повернуть камеру на offset градусов от «прямо» (отрицательно — влево)."""
    try:
        return deps.accessories.camera_pan(req.offset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/cmd/light")
def cmd_light(req: LightRequest, _=Depends(deps.require_token)):
    try:
        return deps.accessories.light_effect(req.effect, req.speed)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/cmd/headlight")
def cmd_headlight(req: HeadlightRequest, _=Depends(deps.require_token)):
    try:
        return deps.accessories.headlight(req.level)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/cmd/buzzer")
def cmd_buzzer(req: BuzzerRequest, _=Depends(deps.require_token)):
    try:
        return deps.accessories.buzzer(req.ms)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/media/active")
def media_active(req: MediaActiveRequest, _=Depends(deps.require_token)):
    """Какой поток кодировать: второй пайплайн гасится, экономим CPU."""
    if req.stream not in ("rgb", "depth"):
        raise HTTPException(status_code=400, detail="stream должен быть rgb или depth")
    try:
        deps.client.publish("/media/active", "std_msgs/String", {"data": req.stream})
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return {"active": req.stream}
