"""
run_server.py  —  ADAS Backend Server  (Phase 2 + Exterior Pipeline + V2V)
"""

from __future__ import annotations

import asyncio
import sys
import os
import random
import time
import cv2
import numpy as np
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles          # ← ADDED
import uvicorn

# ── path setup ────────────────────────────────────────────────────────────────
_BACKEND = os.path.dirname(os.path.abspath(__file__))
_SMART   = os.path.join(_BACKEND, "smart_adas")
for p in [_BACKEND, _SMART]:
    if p not in sys.path:
        sys.path.insert(0, p)

# ── interior stream ───────────────────────────────────────────────────────────
from interior_stream import generate_interior_stream, get_interior_metrics

# ── exterior pipeline ─────────────────────────────────────────────────────────
from exterior_pipeline import get_exterior_pipeline, get_exterior_metrics

# ── V2V broadcaster ───────────────────────────────────────────────────────────
from v2v_broadcaster import get_v2v_broadcaster      # ← ADDED

# ── FastAPI ───────────────────────────────────────────────────────────────────
app = FastAPI(title="ADAS Backend Server")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# ── Serve frontend files ──────────────────────────────────────────────────────
# Serves everything in SMART_AI/frontend/ at /static/                 ← ADDED
_frontend_dir = os.path.join(_BACKEND, "..", "frontend")
app.mount("/static", StaticFiles(directory=_frontend_dir), name="static")

# ── camera setup ─────────────────────────────────────────────────────────────
interior_camera = cv2.VideoCapture(0)

_latest_raw_frame: Optional[np.ndarray] = None
_latest_annotated_frame: Optional[np.ndarray] = None


# ── background task: exterior pipeline ───────────────────────────────────────
async def _exterior_frame_loop():
    global _latest_raw_frame, _latest_annotated_frame

    await asyncio.sleep(2.0)

    pipeline    = get_exterior_pipeline()
    broadcaster = get_v2v_broadcaster()              # ← ADDED
    cap         = cv2.VideoCapture(0)
    interval    = 1.0 / 10

    if not cap.isOpened():
        print("[Server] Exterior loop: cannot open camera 0")
        while True:
            dummy = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(dummy, "EXTERIOR", (220, 240),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 180, 60), 2)
            _latest_annotated_frame = dummy
            await asyncio.sleep(interval)
        return

    print("[Server] Exterior frame loop started ✅")
    loop = asyncio.get_running_loop()

    while True:
        t0 = time.monotonic()
        ret, frame = cap.read()
        if ret:
            _latest_raw_frame = frame
            annotated = await loop.run_in_executor(
                None, pipeline.process_frame, frame
            )
            _latest_annotated_frame = annotated

            # ── V2V broadcast ─────────────────────────────────────────────
            metrics = get_exterior_metrics()
            await broadcaster.evaluate_and_broadcast(metrics)   # ← ADDED

        elapsed = time.monotonic() - t0
        await asyncio.sleep(max(0, interval - elapsed))


# ── exterior MJPEG stream ─────────────────────────────────────────────────────
async def _generate_exterior_stream(target_fps: int = 15):
    interval = 1.0 / target_fps
    while True:
        t0    = time.monotonic()
        frame = _latest_annotated_frame
        if frame is None:
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(frame, "EXTERIOR CAMERA", (140, 200),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 200, 80), 2)
            cv2.putText(frame, "Initialising...", (190, 260),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (80, 80, 80), 1)
        ret, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ret:
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                   + buf.tobytes() + b"\r\n")
        await asyncio.sleep(max(0, interval - (time.monotonic() - t0)))


# ── HTTP routes ───────────────────────────────────────────────────────────────
@app.get("/interior_feed")
async def interior_feed():
    if not interior_camera.isOpened():
        return {"error": "Interior camera not available"}
    return StreamingResponse(
        generate_interior_stream(interior_camera, target_fps=15, jpeg_quality=82),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/exterior_feed")
async def exterior_feed():
    return StreamingResponse(
        _generate_exterior_stream(target_fps=15),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/health")
async def health():
    im = get_interior_metrics()
    em = get_exterior_metrics()
    return {
        "status":          "ok",
        "interior_active": im.get("is_active", False),
        "exterior_active": em.get("is_active", False),
        "interior_alert":  im.get("alert",     "UNKNOWN"),
        "exterior_alert":  em.get("alert",      "SAFE"),
        "driver_state":    im.get("driverState","UNKNOWN"),
        "overall_risk":    em.get("overallRisk", 0.0),
    }


# ── V2V routes ────────────────────────────────────────────────────────────────
@app.websocket("/v2v/ws")
async def v2v_websocket(websocket: WebSocket):
    """Laptop 2 (Vehicle B) connects here to receive alerts."""
    await get_v2v_broadcaster().handle_client(websocket)


@app.get("/v2v/status")
async def v2v_status():
    b = get_v2v_broadcaster()
    return {"connected_clients": b.connected_count,
            "threshold_pct":     b.threshold * 100}


@app.get("/v2v/test")
async def v2v_test():
    """
    Visit http://localhost:8000/v2v/test to instantly trigger
    a test alert on Laptop 2 — useful for demo.
    """
    b = get_v2v_broadcaster()
    original      = b.threshold
    b.threshold   = 0.0
    await b.evaluate_and_broadcast({
        "collisionRisk":   0.85,
        "pedestrianRisk":  0.0,
        "environmentRisk": 0.1,
        "v2vRisk":         0.3,
        "blindspotRisk":   0.2,
        "overallRisk":     0.80,
    })
    b.threshold = original
    return {"status": "test alert sent",
            "clients": b.connected_count}


# ── WebSocket ─────────────────────────────────────────────────────────────────
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("[Server] WebSocket client connected")

    gps_lat = 11.0168
    gps_lng = 76.9558

    try:
        while True:
            await asyncio.sleep(0.1)

            im = get_interior_metrics()
            drowsy_raw   = im.get("drowsiness",  0)
            distract_raw = im.get("distraction", 0)
            int_risk     = im.get("overallRisk", 0.0)
            alert_str    = im.get("alert",       "SAFE")
            driver_state = im.get("driverState", "ALERT")

            drowsiness_01 = round(drowsy_raw   / 80,  3)
            int_risk_01   = round(int_risk     / 100, 3)

            em = get_exterior_metrics()
            collision   = em.get("collisionRisk",   0.0)
            pedestrian  = em.get("pedestrianRisk",  0.0)
            environment = em.get("environmentRisk", 0.0)
            blindspot   = em.get("blindspotRisk",   0.0)
            v2v         = em.get("v2vRisk",         0.0)
            ext_overall = em.get("overallRisk",     0.0)
            ext_alert   = em.get("alert",           "SAFE")

            lane    = round(random.uniform(0.0, 0.08), 3)
            overtake = round(v2v * 0.7 + collision * 0.3, 3)
            combined = round(int_risk_01 * 0.50 + ext_overall * 0.50, 3)

            gps_lat += random.uniform(-0.0001, 0.0001)
            gps_lng += random.uniform(-0.0001, 0.0001)
            speed    = round(40 + combined * 60 + random.uniform(-5, 5), 1)

            alerts = []
            if alert_str not in ("SAFE", "INITIALIZING", ""):
                lvl = "DANGER" if int_risk >= 60 else "WARNING"
                alerts.append({"level": lvl, "message": alert_str})
            if ext_alert not in ("SAFE", "All exterior systems nominal", ""):
                ext_lvl = "DANGER" if ext_overall >= 0.6 else "WARNING"
                alerts.append({"level": ext_lvl, "message": ext_alert})
            if collision > 0.65:
                alerts.append({"level": "DANGER",  "message": "High collision risk detected"})
            elif collision > 0.40:
                alerts.append({"level": "WARNING", "message": "Moderate collision risk"})
            if not alerts:
                alerts.append({"level": "SAFE", "message": "All systems nominal"})

            if combined >= 0.70 or driver_state == "CRITICAL":
                mode = "EMERGENCY"
            elif combined >= 0.45 or driver_state in ("DROWSY", "DISTRACTED"):
                mode = "ASSIST"
            else:
                mode = "SAFE"

            await websocket.send_json({
                "gps": {
                    "lat":   round(gps_lat, 6),
                    "lng":   round(gps_lng, 6),
                    "speed": speed,
                },
                "metrics": {
                    "drowsiness":      drowsiness_01,
                    "driverDrowsiness": drowsiness_01,
                    "laneDeparture":   lane,
                    "collisionRisk":   collision,
                    "environmentRisk": environment,
                    "v2vRisk":         v2v,
                    "overtakeRisk":    overtake,
                    "blindspotRisk":   blindspot,
                    "overallRisk":     combined,
                    "speed":           speed,
                },
                "alerts": {
                    "alerts":     alerts,
                    "alertLevel": mode,
                    "alert":      alerts[0]["message"] if alerts else "SAFE",
                },
                "system": {
                    "cameraStatus": "ACTIVE" if im.get("is_active") else "STANDBY",
                    "adasStatus":   "ON",
                    "gpsStatus":    "CONNECTED",
                    "latency":      random.randint(18, 45),
                    "mode":         mode,
                    "driverState":  driver_state,
                },
            })

    except WebSocketDisconnect:
        print("[Server] WebSocket client disconnected")
    except Exception as e:
        print(f"[Server] WebSocket error: {e}")


# ── startup / shutdown ────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    asyncio.create_task(_exterior_frame_loop())

    print("=" * 60)
    print("  ADAS Backend Server — Phase 2 + Exterior + V2V")
    print("=" * 60)
    print(f"  Camera 0        : {'✅ OPEN' if interior_camera.isOpened() else '❌ NOT FOUND'}")
    print("  Interior feed   : http://localhost:8000/interior_feed")
    print("  Exterior feed   : http://localhost:8000/exterior_feed")
    print("  WebSocket       : ws://localhost:8000/ws")
    print("  Health          : http://localhost:8000/health")
    print()
    print("  V2V:")
    print("  Vehicle B WS    : ws://localhost:8000/v2v/ws")
    print("  Test alert      : http://localhost:8000/v2v/test")
    print("  V2V status      : http://localhost:8000/v2v/status")
    print()
    print("  Frontend pages  : http://localhost:8000/static/index.html")
    print("  Vehicle B page  : http://localhost:8000/static/vehicle_b.html")
    print("=" * 60)


@app.on_event("shutdown")
async def shutdown():
    interior_camera.release()
    print("[Server] Camera released.")


# ── entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "run_server:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="warning",
    )