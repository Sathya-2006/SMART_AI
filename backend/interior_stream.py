"""
interior_stream.py  —  FIXED + PHASE 1 COMPLETE

FIXES:
  BUG #1 FIXED: drowsiness_detector.process() → .analyze()
                (DrowsinessDetector only has .analyze(), not .process())

PHASE 1 ADDITIONS:
  ✅ DriverFeatures  → converts dms raw scores to driver_state_engine format
  ✅ DriverStateEngine → classifies ALERT / DROWSY / DISTRACTED / INATTENTIVE / CRITICAL
  ✅ metrics_ws push → HTTP POST to port 8002 every second (driverDrowsiness etc.)
  ✅ alerts_ws push  → HTTP POST to port 8003 when risk level changes

HOW THE DATA FLOWS:
  camera frame
    ├─ DrowsinessDetector.analyze(frame)      → drowsy_risk   int 0-80
    ├─ HandsMonitor.process(frame)            → hands_risk    int 0-70
    └─ YOLODetector.detect(frame)
         └─ .get_distraction_score(result)    → distract_risk int 0-100
              │
              ▼
         InteriorRiskFusion.fuse(d, di, h)
              → overallInteriorRisk  float 0-100
              → interiorAlert        str   "DRIVER DROWSY" etc.
              │
              ├─ _build_state_features()
              │     converts raw scores to DriverStateEngine format
              │     → eye_closure_ratio, gaze_off_road_time,
              │       head_yaw, hands_on_wheel
              │
              ├─ DriverStateEngine.assess(features)
              │     → driver_state: ALERT/DROWSY/DISTRACTED/INATTENTIVE/CRITICAL
              │
              ├─ HTTP POST → metrics_ws :8002/metrics/update
              │     driverDrowsiness = drowsy_risk / 80  (0-1 float)
              │
              └─ HTTP POST → alerts_ws  :8003/alerts/trigger
                    level = WARNING / DANGER when risk elevated
"""

import asyncio
import cv2
import numpy as np
from typing import AsyncGenerator, Dict, Optional, Tuple
import time
from datetime import datetime

from dms.yolo_detector  import YOLODetector
from dms.Drowsiness     import DrowsinessDetector
from dms.hands_monitor  import HandsMonitor
from dms.risk_fusion    import InteriorRiskFusion

# ── Phase 1 additions ──────────────────────────────────────────────────────────
import sys, os
_SMART = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smart_adas")
if _SMART not in sys.path:
    sys.path.insert(0, _SMART)

from decision.driver_state_engine import DriverStateEngine

try:
    import httpx
    _HTTPX_OK = True
except ImportError:
    _HTTPX_OK = False
    print("[interior_stream] httpx not installed – dashboard push disabled")
    print("  Fix: pip install httpx")

METRICS_URL = "http://localhost:8002/metrics/update"
ALERTS_URL  = "http://localhost:8003/alerts/trigger"

# ── Global metrics ─────────────────────────────────────────────────────────────
interior_metrics: Dict[str, object] = {
    "drowsiness":   0,
    "distraction":  0,
    "handsOff":     0,
    "overallRisk":  0.0,
    "alert":        "INITIALIZING",
    "driverState":  "ALERT",
    "fps":          0.0,
    "last_update":  None,
    "frame_count":  0,
    "is_active":    False,
}

# ── Dashboard push helpers ─────────────────────────────────────────────────────

_last_push_time  = 0.0
_last_alert_level = "SAFE"

async def _push_to_metrics_ws(drowsy: int, distraction: int, hands: int) -> None:
    """POST real detection values to metrics_ws (port 8002)."""
    if not _HTTPX_OK:
        return
    try:
        async with httpx.AsyncClient(timeout=0.5) as client:
            await client.post(METRICS_URL, params={
                "driverDrowsiness": round(drowsy      / 80,  3),
                "collisionRisk":    round(distraction / 100, 3),   # phone → distraction proxy
            })
    except Exception:
        pass   # server might not be running yet — silent fail


async def _push_to_alerts_ws(alert_str: str, overall_risk: float) -> None:
    """POST alert to alerts_ws (port 8003) only when level changes."""
    global _last_alert_level
    if not _HTTPX_OK:
        return

    # Map alert string → WARNING / DANGER / SAFE
    if "CRITICAL" in alert_str or overall_risk >= 75:
        level = "DANGER"
    elif alert_str != "SAFE" or overall_risk >= 40:
        level = "WARNING"
    else:
        level = "SAFE"

    if level == _last_alert_level:
        return   # no change, skip push
    _last_alert_level = level

    try:
        async with httpx.AsyncClient(timeout=0.5) as client:
            await client.post(ALERTS_URL, params={
                "level":      level,
                "message":    alert_str,
                "alert_type": "driver_fatigue",
            })
    except Exception:
        pass


# ── State engine feature builder ──────────────────────────────────────────────

def _build_state_features(
    drowsy_risk: int,       # 0-80
    distraction_risk: int,  # 0-100
    hands_risk: int,        # 0-70
) -> Dict:
    """
    Convert dms raw scores into the exact dict DriverStateEngine.assess() needs:
        eye_closure_ratio  float 0-1
        gaze_off_road_time float seconds
        head_yaw           float degrees
        hands_on_wheel     bool
    """
    eye_closure_ratio  = round(drowsy_risk       / 80,  3)   # 0-1
    gaze_off_road_time = round((distraction_risk / 100) * 4.0, 2)  # map 0-100 → 0-4 sec
    head_yaw           = round((distraction_risk / 100) * 45.0, 1) # map 0-100 → 0-45 deg
    hands_on_wheel     = hands_risk < 35   # hands_risk 0-70; below 35 = hands on

    return {
        "eye_closure_ratio":  eye_closure_ratio,
        "gaze_off_road_time": gaze_off_road_time,
        "head_yaw":           head_yaw,
        "hands_on_wheel":     hands_on_wheel,
    }


# ── Overlay renderer (unchanged from original) ─────────────────────────────────

class InteriorStreamRenderer:
    COLOR_SAFE     = (0, 255, 0)
    COLOR_CAUTION  = (0, 255, 255)
    COLOR_WARNING  = (0, 165, 255)
    COLOR_CRITICAL = (0, 0, 255)
    COLOR_TEXT     = (255, 255, 255)
    COLOR_OVERLAY  = (40, 40, 40)

    @staticmethod
    def get_risk_color(risk: float, max_risk: float = 100) -> Tuple[int, int, int]:
        pct = (risk / max_risk) * 100
        if   pct >= 75: return InteriorStreamRenderer.COLOR_CRITICAL
        elif pct >= 50: return InteriorStreamRenderer.COLOR_WARNING
        elif pct >= 25: return InteriorStreamRenderer.COLOR_CAUTION
        else:           return InteriorStreamRenderer.COLOR_SAFE

    @staticmethod
    def get_alert_color(alert: str) -> Tuple[int, int, int]:
        colours = {
            "DRIVER DROWSY":      InteriorStreamRenderer.COLOR_CRITICAL,
            "DISTRACTED DRIVING": InteriorStreamRenderer.COLOR_WARNING,
            "HANDS OFF WHEEL":    InteriorStreamRenderer.COLOR_WARNING,
            "HIGH RISK":          InteriorStreamRenderer.COLOR_WARNING,
            "CRITICAL":           InteriorStreamRenderer.COLOR_CRITICAL,
            "SAFE":               InteriorStreamRenderer.COLOR_SAFE,
            "INITIALIZING":       InteriorStreamRenderer.COLOR_CAUTION,
        }
        return colours.get(alert, InteriorStreamRenderer.COLOR_TEXT)

    @staticmethod
    def draw_header(frame: np.ndarray, alert: str, overall_risk: float,
                    driver_state: str) -> None:
        h, w = frame.shape[:2]
        cv2.rectangle(frame, (0, 0), (w, 90), InteriorStreamRenderer.COLOR_OVERLAY, -1)
        cv2.rectangle(frame, (0, 0), (w, 90), InteriorStreamRenderer.COLOR_TEXT, 2)

        alert_color = InteriorStreamRenderer.get_alert_color(alert)
        text_size   = cv2.getTextSize(alert, cv2.FONT_HERSHEY_DUPLEX, 1.2, 3)[0]
        cv2.putText(frame, alert, ((w - text_size[0]) // 2, 35),
                    cv2.FONT_HERSHEY_DUPLEX, 1.2, alert_color, 3)

        risk_text = f"Overall: {overall_risk:.1f}%   State: {driver_state}"
        risk_color = InteriorStreamRenderer.get_risk_color(overall_risk)
        ts = cv2.getTextSize(risk_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
        cv2.putText(frame, risk_text, ((w - ts[0]) // 2, 68),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, risk_color, 2)

    @staticmethod
    def draw_risk_panel(frame: np.ndarray, drowsy: int, distraction: int,
                        hands: int, fps: float) -> None:
        h, w = frame.shape[:2]
        px, py, pw = w - 290, 100, 280

        cv2.rectangle(frame, (px, py), (px + pw, py + 210),
                      InteriorStreamRenderer.COLOR_OVERLAY, -1)
        cv2.rectangle(frame, (px, py), (px + pw, py + 210),
                      InteriorStreamRenderer.COLOR_TEXT, 2)

        items = [("Drowsiness", drowsy, 80), ("Distraction", distraction, 100),
                 ("Hands Off",  hands,  70)]
        yo = py + 30
        for label, val, mx in items:
            vc = InteriorStreamRenderer.get_risk_color(val, mx)
            cv2.putText(frame, f"{label}:", (px + 12, yo),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.58, InteriorStreamRenderer.COLOR_TEXT, 1)
            cv2.putText(frame, f"{val}/{mx}", (px + 175, yo),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.58, vc, 2)
            bw = int((val / mx) * 256)
            cv2.rectangle(frame, (px + 12, yo + 8), (px + 268, yo + 18), (60,60,60), -1)
            if bw > 0:
                cv2.rectangle(frame, (px + 12, yo + 8), (px + 12 + bw, yo + 18), vc, -1)
            yo += 52

        cv2.putText(frame, f"FPS: {fps:.1f}", (px + 12, yo + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, InteriorStreamRenderer.COLOR_TEXT, 1)

    @staticmethod
    def draw_timestamp(frame: np.ndarray) -> None:
        cv2.putText(frame, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    (10, frame.shape[0] - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, InteriorStreamRenderer.COLOR_TEXT, 1)

    @staticmethod
    def render_overlay(frame, drowsy, distraction, hands,
                       overall_risk, alert, driver_state, fps) -> np.ndarray:
        out = frame.copy()
        InteriorStreamRenderer.draw_header(out, alert, overall_risk, driver_state)
        InteriorStreamRenderer.draw_risk_panel(out, drowsy, distraction, hands, fps)
        InteriorStreamRenderer.draw_timestamp(out)
        return out


# ── Main stream generator ──────────────────────────────────────────────────────

async def generate_interior_stream(
    camera: cv2.VideoCapture,
    target_fps: int = 30,
    jpeg_quality: int = 85,
) -> AsyncGenerator[bytes, None]:
    """
    MJPEG stream with real-time DMS detection + driver state + dashboard push.

    FIX:  uses drowsiness_detector.analyze() (not .process() which doesn't exist)
    NEW:  runs DriverStateEngine every frame
    NEW:  pushes metrics to port 8002 and alerts to port 8003
    """
    global interior_metrics

    # ── init detectors ───────────────────────────────────────────────────────
    yolo_detector      = YOLODetector()
    drowsiness_detector = DrowsinessDetector()
    hands_monitor      = HandsMonitor()
    fusion             = InteriorRiskFusion()
    state_engine       = DriverStateEngine()   # Phase 1 addition

    # ── warm-up (discard first 5 frames) ────────────────────────────────────
    print("[interior_stream] Warming up detectors…")
    for _ in range(5):
        ret, wf = camera.read()
        if ret:
            try:
                drowsiness_detector.analyze(wf)   # FIX: .analyze() not .process()
                yolo_detector.detect(wf)
                hands_monitor.process(wf)
            except Exception:
                pass
    print("[interior_stream] ✅ Detectors ready")

    frame_count   = 0
    fps_start     = time.time()
    current_fps   = 0.0
    frame_interval = 1.0 / target_fps
    last_dashboard_push = 0.0

    interior_metrics["is_active"] = True
    interior_metrics["alert"]     = "INITIALIZING"

    try:
        while True:
            loop_start = time.time()

            ret, frame = camera.read()
            if not ret:
                interior_metrics["alert"]     = "CAMERA ERROR"
                interior_metrics["is_active"] = False
                await asyncio.sleep(0.1)
                continue

            # ── run detectors in thread executor ────────────────────────────
            try:
                loop = asyncio.get_running_loop()

                # BUG FIX: .analyze() not .process()  ← KEY FIX
                drowsy_future = loop.run_in_executor(
                    None, drowsiness_detector.analyze, frame)
                yolo_future   = loop.run_in_executor(
                    None, yolo_detector.detect, frame)
                hands_future  = loop.run_in_executor(
                    None, hands_monitor.process, frame)

                drowsy_risk, yolo_result, hands_risk = await asyncio.gather(
                    drowsy_future, yolo_future, hands_future
                )

                distraction_risk = yolo_detector.get_distraction_score(yolo_result)

                # ── fuse risks ───────────────────────────────────────────────
                fusion_result = fusion.fuse(drowsy_risk, distraction_risk, hands_risk)
                overall_risk  = fusion_result["overallInteriorRisk"]
                alert_str     = fusion_result["interiorAlert"]

                # ── driver state engine (Phase 1) ────────────────────────────
                driver_state = "ALERT"
                try:
                    state_features = _build_state_features(
                        drowsy_risk, distraction_risk, hands_risk
                    )
                    state_result = state_engine.assess(state_features)
                    driver_state = state_result.get("driver_state", "ALERT")
                except Exception as se:
                    pass   # non-critical

                # ── update global metrics ────────────────────────────────────
                interior_metrics.update({
                    "drowsiness":  drowsy_risk,
                    "distraction": distraction_risk,
                    "handsOff":    hands_risk,
                    "overallRisk": overall_risk,
                    "alert":       alert_str,
                    "driverState": driver_state,
                    "fps":         current_fps,
                    "last_update": datetime.now().isoformat(),
                    "frame_count": frame_count,
                    "is_active":   True,
                })

                # ── push to dashboard (max once per second) ──────────────────
                now = time.time()
                if now - last_dashboard_push >= 1.0:
                    last_dashboard_push = now
                    asyncio.create_task(_push_to_metrics_ws(
                        drowsy_risk, distraction_risk, hands_risk))
                    asyncio.create_task(_push_to_alerts_ws(alert_str, overall_risk))

            except Exception as e:
                print(f"[interior_stream] Detection error: {e}")
                interior_metrics["alert"] = "DETECTION ERROR"

            # ── FPS ──────────────────────────────────────────────────────────
            frame_count += 1
            if frame_count % 30 == 0:
                elapsed     = time.time() - fps_start
                current_fps = 30 / elapsed if elapsed > 0 else 0
                fps_start   = time.time()

            # ── render overlay ───────────────────────────────────────────────
            display_frame = InteriorStreamRenderer.render_overlay(
                frame,
                interior_metrics["drowsiness"],
                interior_metrics["distraction"],
                interior_metrics["handsOff"],
                interior_metrics["overallRisk"],
                interior_metrics["alert"],
                interior_metrics["driverState"],
                current_fps,
            )

            # ── encode + yield MJPEG ─────────────────────────────────────────
            ret, buffer = cv2.imencode(
                '.jpg', display_frame, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
            if ret:
                yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
                       + buffer.tobytes() + b'\r\n')

            # ── FPS control ──────────────────────────────────────────────────
            sleep_time = max(0, frame_interval - (time.time() - loop_start))
            await asyncio.sleep(sleep_time if sleep_time > 0 else 0)

            del frame, display_frame
            if 'buffer' in locals(): del buffer

    except asyncio.CancelledError:
        interior_metrics["is_active"] = False
        interior_metrics["alert"]     = "STREAM STOPPED"
        raise
    except Exception as e:
        print(f"[interior_stream] Stream error: {e}")
        interior_metrics["is_active"] = False
        interior_metrics["alert"]     = "STREAM ERROR"
        raise
    finally:
        interior_metrics["is_active"] = False


# ── helpers ────────────────────────────────────────────────────────────────────

def get_interior_metrics() -> Dict:
    return interior_metrics.copy()


def reset_interior_detectors() -> None:
    interior_metrics.update({
        "drowsiness": 0, "distraction": 0, "handsOff": 0,
        "overallRisk": 0.0, "alert": "SAFE",
        "driverState": "ALERT", "frame_count": 0,
    })


async def interior_stream_response(camera: cv2.VideoCapture):
    async for frame in generate_interior_stream(camera):
        yield frame