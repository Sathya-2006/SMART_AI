"""
interior_pipeline.py

Complete Interior Camera Pipeline for SMART ADAS.
Connects ALL existing dms/ modules → fuses risks → pushes to WebSocket servers.

Data Flow:
    camera frame
        → DrowsinessDetector.analyze(frame)     → drowsy_risk   int  0-80
        → HandsMonitor.process(frame)            → hands_risk    int  0-70
        → YOLODetector.detect(frame)             → yolo_results
          YOLODetector.get_distraction_score()   → distraction   int  0-100
        → InteriorRiskFusion.fuse(d,dist,h)      → fusion dict
              .overallInteriorRisk               → float 0-100
              .interiorAlert                     → AlertLevel str
        → DriverStateEngine.assess(features)     → driver_state dict
        → metrics_ws  POST /metrics/update       → dashboard metrics cards
        → alerts_ws   POST /alerts/trigger       → dashboard alerts panel

Known return types (from reading each file):
    DrowsinessDetector.analyze()       → int   (0–80)
    HandsMonitor.process()             → int   (0–70)
    YOLODetector.detect()              → YOLO Results object (results[0])
    YOLODetector.get_distraction_score(results) → int (0–100)
    InteriorRiskFusion.fuse(d,dist,h)  → dict  keys: overallInteriorRisk,
                                                      interiorAlert (AlertLevel.value str),
                                                      breakdown, triggered_alerts
    DriverStateEngine.assess(features) → dict  keys: driver_state, confidence, reasons

AlertLevel values in risk_fusion.py  →  "LOW","MEDIUM","HIGH","CRITICAL"
  (but _determine_alert returns DRIVER_DROWSY etc — those are missing enum values,
   so we guard against that and map raw strings safely)

metrics_ws expects (0.0–1.0 floats):
    collisionRisk, laneDeparture, driverDrowsiness, environmentRisk, v2vRisk

alerts_ws /alerts/trigger expects:
    level: str  (SAFE | WARNING | DANGER)
    message: str
    alert_type: str
"""

import asyncio
import cv2
import httpx
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any, Optional

# ── Path setup ─────────────────────────────────────────────────────────────────
BACKEND_DIR   = os.path.dirname(os.path.abspath(__file__))
SMART_ADAS    = os.path.join(BACKEND_DIR, "smart_adas")
DMS_DIR       = os.path.join(BACKEND_DIR, "dms")

for path in [BACKEND_DIR, SMART_ADAS, DMS_DIR]:
    if path not in sys.path:
        sys.path.insert(0, path)

# ── Import existing dms/ modules ───────────────────────────────────────────────
from dms.Drowsiness    import DrowsinessDetector
from dms.hands_monitor import HandsMonitor
from dms.yolo_detector import YOLODetector
from dms.risk_fusion   import InteriorRiskFusion

# ── Import decision layer ──────────────────────────────────────────────────────
from smart_adas.decision.driver_state_engine import DriverStateEngine

# ── WebSocket service URLs ─────────────────────────────────────────────────────
METRICS_URL = "http://localhost:8002"
ALERTS_URL  = "http://localhost:8003"

# ── Global metrics (read by camera_stream.py via get_interior_metrics()) ───────
interior_metrics: Dict[str, Any] = {
    "drowsiness":    0,
    "distraction":   0,
    "handsOff":      0,
    "overallRisk":   0.0,
    "alert":         "INITIALIZING",
    "driverState":   "ALERT",
    "fps":           0.0,
    "last_update":   None,
    "frame_count":   0,
    "is_active":     False,
}


# ── Alert level mapping ────────────────────────────────────────────────────────
# InteriorRiskFusion._determine_alert() was supposed to return AlertLevel enum
# but the file has DRIVER_DROWSY, DISTRACTED_DRIVING, HANDS_OFF_WHEEL, SAFE
# which are NOT defined in AlertLevel enum.  We map all possible strings safely.

def _fusion_alert_to_ws_level(alert_str: str) -> str:
    """
    Map any interiorAlert string → alerts_ws AlertLevel (SAFE|WARNING|DANGER).
    Handles both correct AlertLevel values (LOW/MEDIUM/HIGH/CRITICAL)
    and the intended-but-missing ones (DRIVER_DROWSY etc.)
    """
    mapping = {
        # Intended values from risk_fusion.py logic
        "DRIVER DROWSY":       "DANGER",
        "DRIVER_DROWSY":       "DANGER",
        "DISTRACTED DRIVING":  "WARNING",
        "DISTRACTED_DRIVING":  "WARNING",
        "HANDS OFF WHEEL":     "WARNING",
        "HANDS_OFF_WHEEL":     "WARNING",
        "SAFE":                "SAFE",
        # Actual AlertLevel enum values
        "LOW":                 "SAFE",
        "MEDIUM":              "WARNING",
        "HIGH":                "DANGER",
        "CRITICAL":            "DANGER",
        # Fallback
        "INITIALIZING":        "SAFE",
        "DETECTION ERROR":     "SAFE",
    }
    return mapping.get(str(alert_str).upper().strip(), "WARNING")


def _fusion_alert_to_message(alert_str: str) -> str:
    """Convert interiorAlert → human-readable dashboard message."""
    mapping = {
        "DRIVER DROWSY":       "😴 DRIVER FATIGUE DETECTED – Pull over safely",
        "DRIVER_DROWSY":       "😴 DRIVER FATIGUE DETECTED – Pull over safely",
        "DISTRACTED DRIVING":  "⚠️ DISTRACTED DRIVING – Focus on the road",
        "DISTRACTED_DRIVING":  "⚠️ DISTRACTED DRIVING – Focus on the road",
        "HANDS OFF WHEEL":     "🚨 HANDS OFF WHEEL – Return hands to steering",
        "HANDS_OFF_WHEEL":     "🚨 HANDS OFF WHEEL – Return hands to steering",
        "SAFE":                "✓ Driver monitoring nominal",
        "LOW":                 "✓ Driver monitoring nominal",
        "MEDIUM":              "⚠️ Elevated interior risk",
        "HIGH":                "🚨 High interior risk detected",
        "CRITICAL":            "🚨 CRITICAL – Multiple driver alerts",
    }
    return mapping.get(str(alert_str).upper().strip(),
                       f"⚠️ Interior alert: {alert_str}")


# ── HTTP push helpers (fire-and-forget) ───────────────────────────────────────
async def _push_metrics(client: httpx.AsyncClient, fusion_result: Dict) -> None:
    """
    POST real interior metrics to metrics_ws /metrics/update.
    metrics_ws expects 0.0–1.0 floats.
    """
    overall = fusion_result.get("overallInteriorRisk", 0.0)
    drowsy  = interior_metrics["drowsiness"]
    dist    = interior_metrics["distraction"]
    hands   = interior_metrics["handsOff"]

    payload = {
        # driverDrowsiness card ← drowsy risk normalised 0→1
        "driverDrowsiness": round(drowsy  / 80.0,  3),
        # collisionRisk card ← distraction as proxy (phone = collision risk)
        "collisionRisk":    round(dist    / 100.0, 3),
        # laneDeparture card ← hands-off as proxy (no hands = drift risk)
        "laneDeparture":    round(hands   / 70.0,  3),
        # environmentRisk and v2vRisk are exterior – leave unchanged
    }

    try:
        await client.post(
            f"{METRICS_URL}/metrics/update",
            params=payload,
            timeout=1.0
        )
    except Exception:
        pass   # WebSocket server not running – silent fail


async def _push_alert(client: httpx.AsyncClient,
                      alert_str: str, alert_type: str = "driver_fatigue") -> None:
    """POST alert to alerts_ws /alerts/trigger."""
    level   = _fusion_alert_to_ws_level(alert_str)
    message = _fusion_alert_to_message(alert_str)

    try:
        await client.post(
            f"{ALERTS_URL}/alerts/trigger",
            params={"level": level, "message": message, "alert_type": alert_type},
            timeout=1.0
        )
    except Exception:
        pass


# ── Main pipeline ─────────────────────────────────────────────────────────────
class InteriorPipeline:
    """
    Orchestrates all dms/ modules into a single per-frame pipeline.

    Usage (from camera_stream.py):
        pipeline = InteriorPipeline()
        async for frame_bytes in pipeline.run(camera):
            yield frame_bytes
    """

    def __init__(self):
        # Initialise all dms/ detectors
        self.drowsiness  = DrowsinessDetector(
            ear_threshold=0.25,
            time_threshold_sec=1.0,
            frame_rate=30.0,
            high_risk_score=80
        )
        self.hands       = HandsMonitor(
            time_threshold_sec=2.0,
            frame_rate=30.0,
            high_risk_score=70
        )
        self.yolo        = YOLODetector(model_path="yolov8n.pt")
        self.fusion      = InteriorRiskFusion(
            drowsy_weight=0.4,
            distraction_weight=0.3,
            hands_weight=0.3,
            drowsy_threshold=75,
            distraction_threshold=60,
            hands_threshold=60
        )
        self.state_engine = DriverStateEngine(
            drowsy_threshold=0.6,
            gaze_time_threshold=2.0,
            head_yaw_threshold=30.0
        )

        self._http_client: Optional[httpx.AsyncClient] = None
        self._frame_count  = 0
        self._fps_start    = time.time()
        self._current_fps  = 0.0
        self._last_alert   = "SAFE"

        print("[InteriorPipeline] All dms/ modules initialised ✅")

    async def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient()
        return self._http_client

    async def close(self):
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()

    # ── Per-frame processing ───────────────────────────────────────────────────
    async def process_frame(self, frame) -> Dict[str, Any]:
        """
        Run all detectors on one frame and return fused metrics.
        Called by generate_interior_stream() in interior_stream.py.

        Returns
        -------
        {
            "drowsiness":   int,    0-80
            "distraction":  int,    0-100
            "handsOff":     int,    0-70
            "overallRisk":  float,  0-100
            "alert":        str,
            "driverState":  str,
            "fps":          float,
        }
        """
        global interior_metrics

        self._frame_count += 1
        loop = asyncio.get_running_loop()

        # ── Run detectors concurrently ─────────────────────────────────────────
        try:
            drowsy_fut = loop.run_in_executor(
                None, self.drowsiness.analyze, frame)
            hands_fut  = loop.run_in_executor(
                None, self.hands.process, frame)
            yolo_fut   = loop.run_in_executor(
                None, self.yolo.detect, frame)

            drowsy_risk, hands_risk, yolo_results = await asyncio.gather(
                drowsy_fut, hands_fut, yolo_fut
            )

            # get_distraction_score is CPU-light – run inline
            distraction_risk = self.yolo.get_distraction_score(yolo_results)

        except Exception as e:
            print(f"[InteriorPipeline] Detector error: {e}")
            drowsy_risk, hands_risk, distraction_risk = 0, 0, 0

        # ── Risk fusion ────────────────────────────────────────────────────────
        try:
            # Normalise to 0-100 range before fusion
            # drowsy  max=80, hands max=70, distraction max=100
            fusion_result = self.fusion.fuse(
                drowsy      = float(drowsy_risk),
                distraction = float(distraction_risk),
                hands       = float(hands_risk)
            )
            overall_risk = fusion_result.get("overallInteriorRisk", 0.0)
            alert_str    = fusion_result.get("interiorAlert", "SAFE")

        except Exception as e:
            print(f"[InteriorPipeline] Fusion error: {e}")
            overall_risk = 0.0
            alert_str    = "SAFE"

        # ── DriverStateEngine ─────────────────────────────────────────────────
        # Build the feature dict it expects
        driver_state_str = "ALERT"
        try:
            features = {
                # eye_closure_ratio: normalise drowsy (0-80) → (0-1)
                "eye_closure_ratio":   min(1.0, drowsy_risk / 80.0),
                # gaze_off_road_time: distraction score → seconds proxy
                "gaze_off_road_time":  (distraction_risk / 100.0) * 4.0,
                # head_yaw: not directly available → derive from distraction
                "head_yaw":            (distraction_risk / 100.0) * 45.0,
                # hands_on_wheel: True when hands risk is low
                "hands_on_wheel":      hands_risk < 35,
            }
            state_result     = self.state_engine.assess(features)
            driver_state_str = state_result.get("driver_state", "ALERT")

        except Exception as e:
            print(f"[InteriorPipeline] StateEngine error: {e}")

        # ── FPS calculation ────────────────────────────────────────────────────
        if self._frame_count % 30 == 0:
            elapsed           = time.time() - self._fps_start
            self._current_fps = 30.0 / max(elapsed, 0.001)
            self._fps_start   = time.time()

        # ── Update global metrics ──────────────────────────────────────────────
        interior_metrics.update({
            "drowsiness":   int(drowsy_risk),
            "distraction":  int(distraction_risk),
            "handsOff":     int(hands_risk),
            "overallRisk":  round(overall_risk, 2),
            "alert":        str(alert_str),
            "driverState":  driver_state_str,
            "fps":          round(self._current_fps, 1),
            "last_update":  datetime.now().isoformat(),
            "frame_count":  self._frame_count,
            "is_active":    True,
        })

        # ── Push to WebSocket services (every 30 frames ~ 1 s) ────────────────
        if self._frame_count % 30 == 0:
            client = await self._get_client()

            await _push_metrics(client, fusion_result)

            # Only push alert when level changes (avoid spam)
            if str(alert_str) != self._last_alert:
                alert_type = self._alert_type(driver_state_str)
                await _push_alert(client, str(alert_str), alert_type)
                self._last_alert = str(alert_str)

        return interior_metrics.copy()

    @staticmethod
    def _alert_type(driver_state: str) -> str:
        mapping = {
            "DROWSY":      "driver_fatigue",
            "DISTRACTED":  "driver_fatigue",
            "INATTENTIVE": "driver_fatigue",
            "CRITICAL":    "driver_fatigue",
            "ALERT":       "system",
        }
        return mapping.get(driver_state, "driver_fatigue")


# ── Module-level singleton ─────────────────────────────────────────────────────
_pipeline: Optional[InteriorPipeline] = None


def get_pipeline() -> InteriorPipeline:
    """Return the shared InteriorPipeline instance (created on first call)."""
    global _pipeline
    if _pipeline is None:
        _pipeline = InteriorPipeline()
    return _pipeline


def get_interior_metrics() -> Dict[str, Any]:
    """Thread-safe snapshot – called by camera_stream.py and master_fusion_engine."""
    return interior_metrics.copy()


# ── Warm-up helper ─────────────────────────────────────────────────────────────
async def warmup(camera: cv2.VideoCapture, n_frames: int = 5) -> None:
    """
    Read n_frames from camera and run all detectors to pre-load models.
    Call this once before starting the stream.
    """
    pipeline = get_pipeline()
    print(f"[InteriorPipeline] Warming up with {n_frames} frames …")
    for _ in range(n_frames):
        ret, frame = camera.read()
        if ret:
            try:
                await pipeline.process_frame(frame)
            except Exception:
                pass
    print("[InteriorPipeline] ✅ Warm-up complete")


# ── Quick smoke-test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import numpy as np

    async def smoke_test():
        pipeline = get_pipeline()
        dummy    = np.zeros((480, 640, 3), dtype=np.uint8)

        print("\n" + "=" * 55)
        print("INTERIOR PIPELINE – SMOKE TEST (dummy frame)")
        print("=" * 55)

        result = await pipeline.process_frame(dummy)

        print(f"  Drowsiness  : {result['drowsiness']}")
        print(f"  Distraction : {result['distraction']}")
        print(f"  Hands Off   : {result['handsOff']}")
        print(f"  Overall Risk: {result['overallRisk']}%")
        print(f"  Alert       : {result['alert']}")
        print(f"  Driver State: {result['driverState']}")
        print(f"  FPS         : {result['fps']}")
        print("=" * 55)

        await pipeline.close()

    asyncio.run(smoke_test())