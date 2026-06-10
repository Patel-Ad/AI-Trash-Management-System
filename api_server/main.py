"""
api_server/main.py — Central FastAPI server
Python 3.14 | FastAPI 0.115 | uvicorn

Receives detection events from camera agents,
persists to MySQL, broadcasts via WebSocket,
and exposes REST + WebSocket endpoints for the dashboard.

Run:
    uvicorn api_server.main:app --host 0.0.0.0 --port 8000 --reload
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, date, timezone, timedelta
from typing import Annotated, Any, AsyncGenerator

import uvicorn
from dotenv import load_dotenv
from fastapi import (
    FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect,
    Header, BackgroundTasks, Query, status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from jose import jwt, JWTError
from passlib.context import CryptContext

load_dotenv()
logger = logging.getLogger(__name__)

# ─── Lazy DB import (avoids circular at module load) ──────
from database.db import fetchall, fetchone, execute, get_db

# ─── Auth config ──────────────────────────────────────────
SECRET_KEY      = os.getenv("SECRET_KEY", "CHANGE_THIS_IN_PRODUCTION_32chars!")
ALGORITHM       = "HS256"
TOKEN_EXPIRE_H  = int(os.getenv("TOKEN_EXPIRE_H", "8"))
API_KEY_HASH    = os.getenv("API_KEY_HASH", "")  # sha256 of your camera API key
pwd_ctx         = CryptContext(schemes=["bcrypt"])

# ─── WebSocket manager ────────────────────────────────────
class ConnectionManager:
    def __init__(self) -> None:
        self._conns: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._conns.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._conns.remove(ws)

    async def broadcast(self, data: dict[str, Any]) -> None:
        dead = []
        for ws in self._conns:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._conns.remove(ws)

ws_manager = ConnectionManager()

# ─── Pydantic models ──────────────────────────────────────

class EventIn(BaseModel):
    camera_id:   int
    cam_code:    str
    event_type:  str
    confidence:  float = Field(ge=0.0, le=1.0)
    label:       str
    bbox_x:      float | None = None
    bbox_y:      float | None = None
    bbox_w:      float | None = None
    bbox_h:      float | None = None
    severity:    str = "medium"
    frame_b64:   str | None = None
    detected_at: str | None = None
    request_id:  str | None = None

    @field_validator("event_type")
    @classmethod
    def valid_event(cls, v: str) -> str:
        valid = {"trash", "littering", "bin_overflow", "illegal_dumping"}
        if v not in valid:
            raise ValueError(f"event_type must be one of {valid}")
        return v


class LoginIn(BaseModel):
    username: str
    password: str


class AlertAck(BaseModel):
    acknowledged_by: str


class CameraUpdate(BaseModel):
    status:      str | None = None
    description: str | None = None


# ─── Auth helpers ─────────────────────────────────────────

def verify_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
    if not API_KEY_HASH:
        return   # dev mode: no key required
    if not x_api_key:
        raise HTTPException(status_code=401, detail="API key required")
    hashed = hashlib.sha256(x_api_key.encode()).hexdigest()
    if hashed != API_KEY_HASH:
        raise HTTPException(status_code=403, detail="Invalid API key")


def create_token(data: dict[str, Any]) -> str:
    payload = data | {"exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRE_H)}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc


def verify_jwt(authorization: Annotated[str | None, Header()] = None) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authorization header required")
    return decode_token(authorization[7:])


# ─── App lifecycle ────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Trash Management API starting …")
    yield
    logger.info("Trash Management API shutting down.")


app = FastAPI(
    title="Campus Trash Management API",
    version="1.0.0",
    description="Distributed trash detection central server — Python 3.14",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Auth routes ──────────────────────────────────────────

@app.post("/api/v1/auth/login")
def login(body: LoginIn) -> dict[str, str]:
    user = fetchone("SELECT * FROM users WHERE username=%s AND is_active=1", (body.username,))
    if not user or not pwd_ctx.verify(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    execute("UPDATE users SET last_login=%s WHERE id=%s",
            (datetime.now(timezone.utc), user["id"]))
    token = create_token({"sub": user["username"], "role": user["role"], "uid": user["id"]})
    return {"access_token": token, "token_type": "bearer"}


# ─── Event routes ─────────────────────────────────────────

@app.post("/api/v1/events/", status_code=status.HTTP_201_CREATED)
async def create_event(
    event: EventIn,
    background: BackgroundTasks,
    x_api_key: Annotated[str | None, Header()] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    # Accept either API key (camera agents) or JWT (dashboard)
    authed = False
    if authorization and authorization.startswith("Bearer "):
        try:
            decode_token(authorization[7:])
            authed = True
        except Exception:
            pass
    if not authed and x_api_key:
        import hashlib
        if not API_KEY_HASH or hashlib.sha256(x_api_key.encode()).hexdigest() == API_KEY_HASH:
            authed = True
    if not authed and not API_KEY_HASH:
        authed = True   # dev mode — no key required
    if not authed:
        raise HTTPException(status_code=403, detail="Invalid credentials")
    detected_at = event.detected_at or datetime.now(timezone.utc).isoformat()
    raw = event.model_dump(exclude={"frame_b64"})

    event_id = execute(
        """INSERT INTO detection_events
           (camera_id, event_type, confidence, label,
            bbox_x, bbox_y, bbox_w, bbox_h,
            severity, frame_path, raw_json, detected_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (event.camera_id, event.event_type, event.confidence, event.label,
         event.bbox_x, event.bbox_y, event.bbox_w, event.bbox_h,
         event.severity, None, json.dumps(raw), detected_at),
    )

    # Auto-create alert for high/critical
    if event.severity in ("high", "critical"):
        execute(
            """INSERT INTO alerts (event_id, camera_id, message)
               VALUES (%s,%s,%s)""",
            (event_id, event.camera_id,
             f"[{event.severity.upper()}] {event.label} detected at {event.cam_code} "
             f"(conf={event.confidence:.0%})"),
        )

    # Look up location name for richer WS payload
    cam_info = fetchone("SELECT location_name FROM cameras WHERE id=%s", (event.camera_id,))
    location_name = cam_info["location_name"] if cam_info else ""

    # Broadcast to all dashboard WebSocket clients
    payload = {
        "type": "new_event",
        "event_id": event_id,
        "camera_id": event.camera_id,
        "cam_code": event.cam_code,
        "location_name": location_name,
        "event_type": event.event_type,
        "label": event.label,
        "confidence": event.confidence,
        "severity": event.severity,
        "detected_at": detected_at,
        "frame_b64": event.frame_b64,
    }
    background.add_task(ws_manager.broadcast, payload)

    return {"event_id": event_id, "status": "created"}


@app.get("/api/v1/events/", dependencies=[Depends(verify_jwt)])
def list_events(
    camera_id: int | None = Query(None),
    severity:  str | None = Query(None),
    limit:     int        = Query(100, le=500),
    offset:    int        = Query(0),
) -> list[dict[str, Any]]:
    wheres, params = ["1=1"], []
    if camera_id:
        wheres.append("e.camera_id=%s"); params.append(camera_id)
    if severity:
        wheres.append("e.severity=%s"); params.append(severity)
    params += [limit, offset]
    return fetchall(
        f"""SELECT e.*, c.cam_code, c.location_name
            FROM detection_events e
            JOIN cameras c ON c.id=e.camera_id
            WHERE {' AND '.join(wheres)}
            ORDER BY e.detected_at DESC
            LIMIT %s OFFSET %s""",
        tuple(params),
    )


@app.get("/api/v1/events/stats", dependencies=[Depends(verify_jwt)])
def event_stats() -> dict[str, Any]:
    today = date.today().isoformat()
    total_today   = fetchone("SELECT COUNT(*) AS n FROM detection_events WHERE DATE(detected_at)=%s", (today,))
    by_severity   = fetchall("SELECT severity, COUNT(*) AS n FROM detection_events WHERE DATE(detected_at)=%s GROUP BY severity", (today,))
    by_hour       = fetchall(
        "SELECT HOUR(detected_at) AS hr, COUNT(*) AS n FROM detection_events "
        "WHERE DATE(detected_at)=%s GROUP BY hr ORDER BY hr", (today,)
    )
    top_cameras   = fetchall(
        "SELECT c.cam_code, c.location_name, COUNT(*) AS n "
        "FROM detection_events e JOIN cameras c ON c.id=e.camera_id "
        "WHERE DATE(e.detected_at)=%s GROUP BY e.camera_id ORDER BY n DESC LIMIT 5",
        (today,),
    )
    # 7-day trend (last 7 days event counts)
    weekly_trend = fetchall(
        "SELECT DATE(detected_at) AS d, COUNT(*) AS n "
        "FROM detection_events "
        "WHERE detected_at >= CURDATE() - INTERVAL 6 DAY "
        "GROUP BY DATE(detected_at) ORDER BY d ASC"
    )
    # Fill missing days with 0
    import datetime as _dt
    today_d = _dt.date.today()
    day_map = {r["d"].isoformat() if hasattr(r["d"],"isoformat") else str(r["d"]): r["n"]
               for r in weekly_trend}
    trend_vals = []
    for i in range(6, -1, -1):
        d = (today_d - _dt.timedelta(days=i)).isoformat()
        trend_vals.append(day_map.get(d, 0))

    return {
        "total_today": total_today["n"] if total_today else 0,
        "by_severity": {r["severity"]: r["n"] for r in by_severity},
        "by_hour": by_hour,
        "top_cameras": top_cameras,
        "weekly_trend": trend_vals,
    }


# ─── Alert routes ─────────────────────────────────────────

@app.get("/api/v1/alerts/", dependencies=[Depends(verify_jwt)])
def list_alerts(
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(50, le=200),
) -> list[dict[str, Any]]:
    wheres, params = ["1=1"], []
    if status_filter:
        wheres.append("a.status=%s"); params.append(status_filter)
    params.append(limit)
    return fetchall(
        f"""SELECT a.*, c.cam_code, c.location_name
            FROM alerts a JOIN cameras c ON c.id=a.camera_id
            WHERE {' AND '.join(wheres)}
            ORDER BY a.created_at DESC LIMIT %s""",
        tuple(params),
    )


@app.patch("/api/v1/alerts/{alert_id}/acknowledge", dependencies=[Depends(verify_jwt)])
def acknowledge_alert(alert_id: int, body: AlertAck) -> dict[str, str]:
    alert = fetchone("SELECT id FROM alerts WHERE id=%s", (alert_id,))
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    execute(
        "UPDATE alerts SET status='acknowledged', acknowledged_by=%s, acknowledged_at=NOW() WHERE id=%s",
        (body.acknowledged_by, alert_id),
    )
    return {"status": "acknowledged"}


@app.patch("/api/v1/alerts/{alert_id}/resolve", dependencies=[Depends(verify_jwt)])
def resolve_alert(alert_id: int) -> dict[str, str]:
    execute(
        "UPDATE alerts SET status='resolved', resolved_at=NOW() WHERE id=%s",
        (alert_id,),
    )
    return {"status": "resolved"}


# ─── Camera routes ────────────────────────────────────────

@app.get("/api/v1/cameras/", dependencies=[Depends(verify_jwt)])
def list_cameras() -> list[dict[str, Any]]:
    return fetchall("SELECT * FROM cameras ORDER BY cam_code")


@app.patch("/api/v1/cameras/{camera_id}/ping",
           dependencies=[Depends(verify_api_key)])
def ping_camera(camera_id: int) -> dict[str, str]:
    execute(
        "UPDATE cameras SET status='online', last_ping=NOW() WHERE id=%s",
        (camera_id,),
    )
    return {"status": "ok"}


@app.patch("/api/v1/cameras/{camera_id}", dependencies=[Depends(verify_jwt)])
def update_camera(camera_id: int, body: CameraUpdate) -> dict[str, str]:
    if body.status:
        execute("UPDATE cameras SET status=%s WHERE id=%s", (body.status, camera_id))
    if body.description:
        execute("UPDATE cameras SET description=%s WHERE id=%s", (body.description, camera_id))
    return {"status": "updated"}


# ─── Dashboard summary ────────────────────────────────────

@app.get("/api/v1/dashboard/summary", dependencies=[Depends(verify_jwt)])
def dashboard_summary() -> dict[str, Any]:
    cameras    = fetchone("SELECT COUNT(*) AS total, SUM(status='online') AS online FROM cameras")
    pending    = fetchone("SELECT COUNT(*) AS n FROM alerts WHERE status='pending'")
    today_evt  = fetchone("SELECT COUNT(*) AS n FROM detection_events WHERE DATE(detected_at)=CURDATE()")
    score      = fetchone(
        "SELECT AVG(score) AS avg_score FROM cleanliness_scores WHERE score_date=CURDATE()"
    )
    return {
        "cameras_total":  cameras["total"] if cameras else 0,
        "cameras_online": cameras["online"] if cameras else 0,
        "pending_alerts": pending["n"] if pending else 0,
        "events_today":   today_evt["n"] if today_evt else 0,
        "cleanliness_score": round(score["avg_score"] or 0, 1),
    }


# ─── WebSocket endpoint ───────────────────────────────────

@app.websocket("/ws/events")
async def websocket_events(ws: WebSocket) -> None:
    await ws_manager.connect(ws)
    logger.info("WebSocket client connected. Total: %d", len(ws_manager._conns))
    try:
        while True:
            # Keep-alive: discard any pings from client
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
        logger.info("WebSocket client disconnected.")


# ─── Health check ─────────────────────────────────────────

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": "1.0.0", "python": "3.14"}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(
        "api_server.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=bool(os.getenv("DEV", "0") == "1"),
    )