"""
v2v_broadcaster.py  —  Vehicle A: V2V Risk Alert Broadcaster

Monitors exterior pipeline metrics and broadcasts structured risk alerts
to all connected Vehicle B clients when risk exceeds threshold.

Drop this file into: backend/v2v_broadcaster.py
Add to run_server.py:  from v2v_broadcaster import V2VBroadcaster, get_v2v_broadcaster
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
import os
from typing import Set, Dict, Any, Optional
from fastapi import WebSocket, WebSocketDisconnect


# ── Configuration ─────────────────────────────────────────────────────────────

VEHICLE_ID        = os.environ.get("VEHICLE_ID", "Vehicle_A")
RISK_THRESHOLD    = float(os.environ.get("V2V_THRESHOLD", "0.70"))   # 70%
BROADCAST_COOLDOWN = 3.0   # seconds between broadcasts of same event type


# ── Alert Templates ───────────────────────────────────────────────────────────

EVENT_LABELS = {
    "collision":   "High Collision Risk",
    "pedestrian":  "Pedestrian Detected",
    "overtake":    "Unsafe Overtake",
    "environment": "Poor Visibility / Environmental Hazard",
    "blindspot":   "Blind Spot Risk",
    "v2v":         "V2V Risk Detected",
    "overall":     "High Overall Risk",
    "lane":        "Lane Departure Warning",
    "pothole":     "Road Hazard / Pothole Detected",
}


def _build_alert(event_type: str,
                 risk_score: float,
                 metrics:    Dict[str, Any],
                 gps:        Optional[Dict] = None) -> Dict[str, Any]:
    """Build a structured V2V alert packet."""
    return {
        "type":          "v2v_alert",
        "alert_id":      str(uuid.uuid4())[:8].upper(),
        "vehicle_id":    VEHICLE_ID,
        "event_type":    event_type,
        "event_label":   EVENT_LABELS.get(event_type, event_type),
        "risk_score":    round(risk_score * 100, 1),        # percent
        "risk_fraction": round(risk_score, 3),              # 0-1
        "timestamp":     time.time(),
        "timestamp_iso": time.strftime("%H:%M:%S"),
        "gps": gps or {
            "latitude":  metrics.get("latitude",  None),
            "longitude": metrics.get("longitude", None),
            "speed_kmh": metrics.get("speed",     None),
        },
        "details": {
            "collisionRisk":   round(metrics.get("collisionRisk",   0) * 100, 1),
            "pedestrianRisk":  round(metrics.get("pedestrianRisk",  0) * 100, 1),
            "environmentRisk": round(metrics.get("environmentRisk", 0) * 100, 1),
            "v2vRisk":         round(metrics.get("v2vRisk",         0) * 100, 1),
            "blindspotRisk":   round(metrics.get("blindspotRisk",   0) * 100, 1),
            "overallRisk":     round(metrics.get("overallRisk",     0) * 100, 1),
            "detectedObjects": metrics.get("detectedObjects", []),
        }
    }


# ── Broadcaster Class ─────────────────────────────────────────────────────────

class V2VBroadcaster:
    """
    Manages connected Vehicle B WebSocket clients and broadcasts
    risk alerts when thresholds are exceeded.

    Usage in run_server.py:
        broadcaster = V2VBroadcaster()
        app.include_router(broadcaster.router)

        # In your frame loop, after getting metrics:
        await broadcaster.evaluate_and_broadcast(metrics)
    """

    def __init__(self, threshold: float = RISK_THRESHOLD):
        self.threshold       = threshold
        self._clients:  Set[WebSocket]      = set()
        self._last_sent: Dict[str, float]   = {}   # event_type → last broadcast time
        self._alert_log: list               = []   # recent alerts for /v2v/history

    # ── WebSocket endpoint (register Vehicle B clients) ───────────────────────

    async def handle_client(self, websocket: WebSocket):
        """FastAPI WebSocket handler — register as @app.websocket('/v2v/ws')"""
        await websocket.accept()
        self._clients.add(websocket)
        print(f"[V2V] Client connected ({len(self._clients)} total): {websocket.client}")

        # Send welcome + current status
        await websocket.send_text(json.dumps({
            "type":       "v2v_connected",
            "vehicle_id": VEHICLE_ID,
            "threshold":  self.threshold * 100,
            "message":    f"Connected to {VEHICLE_ID} V2V alert stream",
            "timestamp":  time.strftime("%H:%M:%S"),
        }))

        try:
            while True:
                # Keep alive — accept pings from client
                data = await websocket.receive_text()
                try:
                    msg = json.loads(data)
                    if msg.get("type") == "ping":
                        await websocket.send_text(json.dumps({"type": "pong"}))
                except Exception:
                    pass
        except WebSocketDisconnect:
            self._clients.discard(websocket)
            print(f"[V2V] Client disconnected ({len(self._clients)} remaining)")
        except Exception as e:
            self._clients.discard(websocket)
            print(f"[V2V] Client error: {e}")

    # ── Evaluate metrics and broadcast if needed ──────────────────────────────

    async def evaluate_and_broadcast(self, metrics: Dict[str, Any],
                                      gps: Optional[Dict] = None):
        """
        Call this every frame with the latest exterior metrics dict.
        Broadcasts a V2V alert if any risk field exceeds self.threshold.
        """
        if not self._clients:
            return  # No one listening — skip

        now          = time.monotonic()
        alerts_sent  = []

        # Priority order — most severe first
        checks = [
            # (event_type,     risk_value,                              threshold_override)
            ("collision",   metrics.get("collisionRisk",   0),   self.threshold),
            ("pedestrian",  metrics.get("pedestrianRisk",  0),   self.threshold),
            ("environment", metrics.get("environmentRisk", 0),   0.30),  # lower threshold for poor visibility
            ("lane",        metrics.get("laneDeparture",   0),   0.40),  # lane departure
            ("blindspot",   metrics.get("blindspotRisk",   0),   self.threshold),
            ("v2v",         metrics.get("v2vRisk",         0),   self.threshold),
            ("overtake",    metrics.get("overtakeRisk",    metrics.get("blindspotRisk", 0)), self.threshold),
            ("overall",     metrics.get("overallRisk",     0),   self.threshold),
            ("pothole",     metrics.get("hazardRisk",      metrics.get("collisionRisk", 0)), 0.50),
        ]

        for event_type, risk, threshold in checks:
            if risk < threshold:
                continue

            # Cooldown — don't spam same event type
            last = self._last_sent.get(event_type, 0)
            if now - last < BROADCAST_COOLDOWN:
                continue

            alert = _build_alert(event_type, risk, metrics, gps)
            await self._broadcast(alert)
            self._last_sent[event_type] = now
            self._alert_log.append(alert)
            if len(self._alert_log) > 50:
                self._alert_log.pop(0)
            alerts_sent.append(event_type)
            # NOTE: No break — ALL triggered events fire, not just highest priority

        return alerts_sent

    # ── Broadcast to all connected clients ────────────────────────────────────

    async def _broadcast(self, alert: Dict[str, Any]):
        payload   = json.dumps(alert)
        dead      = set()

        for ws in self._clients.copy():
            try:
                await ws.send_text(payload)
            except Exception:
                dead.add(ws)

        self._clients -= dead
        if dead:
            print(f"[V2V] Removed {len(dead)} dead client(s)")

        print(f"[V2V] 📡 Broadcast: {alert['event_label']} "
              f"({alert['risk_score']}%) → {len(self._clients)} client(s)")

    # ── REST endpoint: alert history ─────────────────────────────────────────

    def get_alert_history(self) -> list:
        return list(reversed(self._alert_log[-20:]))

    @property
    def connected_count(self) -> int:
        return len(self._clients)


# ── Singleton ─────────────────────────────────────────────────────────────────
_broadcaster_inst: Optional[V2VBroadcaster] = None

def get_v2v_broadcaster() -> V2VBroadcaster:
    global _broadcaster_inst
    if _broadcaster_inst is None:
        _broadcaster_inst = V2VBroadcaster()
    return _broadcaster_inst