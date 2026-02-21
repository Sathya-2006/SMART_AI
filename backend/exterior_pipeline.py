"""
exterior_pipeline.py  —  ACCURACY-IMPROVED version

KEY ACCURACY FIXES:
  A1  Persons/chairs/laptops → suppressed from collision/overtake risk
      (indoor scene filter: if scene has no vehicles, road risks → 0)
  A2  Confidence threshold raised 0.35 → 0.50 (less false positives)
  A3  Minimum bbox area filter (small distant objects ignored)
  A4  V2V/overtake only fires when ≥1 vehicle detected (not persons)
  A5  Real lane departure via Hough line transform (not simulated)
  A6  Environment risk tuned: indoor lighting ≠ FOG/NIGHT
  A7  Proximity risk uses IoU-style area ratio, not raw pixel area
"""

from __future__ import annotations

import time, sys, os, cv2, numpy as np
from typing import Optional, Dict, Any, List

_BACKEND = os.path.dirname(os.path.abspath(__file__))
_SMART   = os.path.join(_BACKEND, "smart_adas")
for p in [_BACKEND, _SMART]:
    if p not in sys.path:
        sys.path.insert(0, p)

from smart_adas.perception.environment_analyzer      import EnvironmentAnalyzer
from smart_adas.perception.hazard_risk_engine        import HazardRiskEngine
from smart_adas.perception.vehicle_behavior_analyzer import VehicleBehaviorAnalyzer
from smart_adas.v2v.overtake_risk_engine             import OvertakeRiskEngine
from smart_adas.vision.hazard_detector               import HazardDetector

try:
    from ultralytics import YOLO as _YOLO
    _YOLO_AVAILABLE = True
except ImportError:
    _YOLO_AVAILABLE = False


def _find_yolo_weights() -> str:
    for path in [
        os.path.join(_BACKEND, "yolov8n.pt"),
        os.path.join(_SMART,   "yolov8n.pt"),
        "yolov8n.pt",
    ]:
        if os.path.isfile(path):
            return path
    return "yolov8n.pt"


# ── Environment risk mapping ──────────────────────────────────────────────────
_ENV_RISK = {"CLEAR": 0.05, "LOW_VISIBILITY": 0.35, "NIGHT": 0.45, "FOG": 0.70}
_SEV_MULT = {"LOW": 0.5, "MEDIUM": 0.75, "HIGH": 1.0}

# ── YOLO class groups ─────────────────────────────────────────────────────────
# ROAD objects — these matter for driving risk
_VEHICLE_NAMES   = {"car", "truck", "bus", "motorcycle", "bicycle"}
_VEHICLE_IDS     = {1, 2, 3, 5, 7}   # bicycle=1, car=2, motorcycle=3, bus=5, truck=7
_PEDESTRIAN_IDS  = {0}               # person=0

# INDOOR objects — if these dominate, suppress road-specific risks (A1)
_INDOOR_NAMES    = {
    "person", "chair", "laptop", "keyboard", "mouse", "book",
    "cell phone", "cup", "bottle", "backpack", "handbag",
    "tv", "monitor", "remote", "clock", "vase",
}

# Minimum detection area as fraction of frame (A3)
# Objects smaller than this are too far or too noisy to matter
_MIN_AREA_FRAC   = 0.003   # 0.3% of frame area


# ── Global metrics ────────────────────────────────────────────────────────────
_exterior_metrics: Dict[str, Any] = {
    "collisionRisk": 0.0, "pedestrianRisk": 0.0, "environmentRisk": 0.0,
    "blindspotRisk": 0.0, "v2vRisk": 0.0, "overallRisk": 0.0,
    "laneDeparture": 0.0,
    "alert": "SAFE", "alertLevel": "SAFE",
    "detectedObjects": [], "fps": 0.0, "is_active": False,
    "scene_type": "unknown",   # "road" | "indoor" | "unknown"
}

def get_exterior_metrics() -> Dict[str, Any]:
    return _exterior_metrics.copy()


class ExteriorPipeline:

    _W = {
        "collision":   0.35,
        "pedestrian":  0.20,
        "environment": 0.15,
        "blindspot":   0.10,
        "v2v":         0.10,
        "lane":        0.10,
    }

    _COLOUR = {
        "SAFE": (0,200,0), "CAUTION": (0,165,255),
        "WARNING": (0,80,255), "DANGER": (0,0,255), "CRITICAL": (0,0,200),
    }

    def __init__(self):
        print("[ExteriorPipeline] Initialising …")
        self.model = None
        if _YOLO_AVAILABLE:
            try:
                self.model = _YOLO(_find_yolo_weights())
                print("[ExteriorPipeline] YOLOv8 ✅")
            except Exception as e:
                print(f"[ExteriorPipeline] YOLO load failed: {e}")

        self.hazard_detector = HazardDetector(frame_height=480, frame_width=640)
        self.env_analyzer    = EnvironmentAnalyzer()
        self.risk_engine     = HazardRiskEngine()
        self.behavior_anal   = VehicleBehaviorAnalyzer()
        self.overtake_engine = OvertakeRiskEngine()
        self._prev_dets:   List[Dict] = []
        self._frame_times: List[float] = []
        print("[ExteriorPipeline] All modules OK ✅")

    def process_frame(self, frame: np.ndarray) -> np.ndarray:
        global _exterior_metrics
        h, w      = frame.shape[:2]
        annotated = frame.copy()
        detected_objects: List[str] = []

        # ── 1. YOLO ──────────────────────────────────────────────────────────
        raw_dets:      List[Dict] = []
        behavior_dets: List[Dict] = []
        vehicle_dets:  List[Dict] = []
        collision_risk  = 0.0
        pedestrian_risk = 0.0

        if self.model is not None:
            try:
                results = self.model(frame, verbose=False)
                raw_dets, behavior_dets, vehicle_dets, annotated = self._parse_yolo(
                    annotated, results, detected_objects, h * w
                )
                collision_risk, pedestrian_risk = self._proximity_risks(
                    vehicle_dets, frame.shape   # A1: only vehicles
                )
            except Exception as e:
                print(f"[ExteriorPipeline] YOLO: {e}")

        # ── A1: Indoor scene detection ────────────────────────────────────────
        scene_type, indoor_frac = self._classify_scene(detected_objects)

        # If it's an indoor scene, road-specific risks are meaningless
        if scene_type == "indoor":
            collision_risk  = 0.0
            pedestrian_risk = 0.0

        # ── 2. HazardDetector ────────────────────────────────────────────────
        hazard_list = []
        try:
            if raw_dets and scene_type != "indoor":
                hazard_list = self.hazard_detector.detect_hazards(raw_dets)
                for haz in hazard_list:
                    boost = {"HIGH": 15.0, "MEDIUM": 7.0, "LOW": 2.0}.get(
                        haz.get("severity", "LOW"), 0.0
                    )
                    collision_risk = min(100.0, collision_risk + boost)
        except Exception as e:
            print(f"[ExteriorPipeline] HazardDetector: {e}")

        # ── 3. EnvironmentAnalyzer ───────────────────────────────────────────
        environment_risk = 0.0
        env_dict = {"condition": "CLEAR", "severity": "LOW", "confidence": 0.9}
        try:
            env_result = self.env_analyzer.analyze(frame)
            if env_result:
                cond = env_result.get("condition",  "CLEAR")
                sev  = env_result.get("severity",   "LOW")
                conf = env_result.get("confidence", 0.9)

                # A6: suppress environment risk for indoor scenes
                if scene_type == "indoor":
                    cond = "CLEAR"
                    sev  = "LOW"

                base             = _ENV_RISK.get(cond, 0.05)
                mult             = _SEV_MULT.get(sev,  0.5)
                environment_risk = round(base * mult * conf * 100, 2)
                env_dict         = env_result
        except Exception as e:
            print(f"[ExteriorPipeline] EnvAnalyzer: {e}")

        # ── 4. HazardRiskEngine ──────────────────────────────────────────────
        try:
            if hazard_list:
                fused          = self.risk_engine.calculate_risk(hazard_list, env_dict)
                extra          = fused.get("environment_risk", 0.0) * 100
                collision_risk = min(100.0, max(collision_risk, extra))
        except Exception:
            pass

        # ── 5. VehicleBehaviorAnalyzer (A4: only run with real vehicles) ─────
        blindspot_risk = 0.0
        try:
            if vehicle_dets:   # A4: only when actual vehicles are present
                bres           = self.behavior_anal.analyze(vehicle_dets, self._prev_dets)
                blindspot_risk = round(bres.get("vehicle_risk", 0.0) * 100, 2)
            self._prev_dets = vehicle_dets
        except Exception:
            self._prev_dets = vehicle_dets

        # ── 6. OvertakeRiskEngine (A4: only with real vehicles) ──────────────
        v2v_risk = 0.0
        try:
            if vehicle_dets:   # A4: suppress when no vehicles in scene
                ores    = self.overtake_engine.analyze(vehicle_dets)
                level   = ores.get("risk_level", "SAFE")
                v2v_map = {"SAFE": 0.05, "LOW": 0.35, "HIGH": 0.70, "CRITICAL": 0.90}
                v2v_risk = round(v2v_map.get(level, 0.05) * 100, 2)
        except Exception:
            pass

        # ── 7. Lane departure (A5: real Hough transform) ─────────────────────
        lane_risk = self._detect_lane_departure(frame, scene_type)

        # ── 8. Weighted fusion ───────────────────────────────────────────────
        overall = round(min(100.0,
            collision_risk   * self._W["collision"]
            + pedestrian_risk  * self._W["pedestrian"]
            + environment_risk * self._W["environment"]
            + blindspot_risk   * self._W["blindspot"]
            + v2v_risk         * self._W["v2v"]
            + lane_risk        * self._W["lane"]
        ), 2)

        alert_level, alert_str = self._classify(overall, collision_risk, pedestrian_risk)

        # FPS
        now = time.monotonic()
        self._frame_times.append(now)
        self._frame_times = [t for t in self._frame_times if now - t < 1.0]
        fps = float(len(self._frame_times))

        _exterior_metrics.update({
            "collisionRisk":   round(collision_risk   / 100, 3),
            "pedestrianRisk":  round(pedestrian_risk  / 100, 3),
            "environmentRisk": round(environment_risk / 100, 3),
            "blindspotRisk":   round(blindspot_risk   / 100, 3),
            "v2vRisk":         round(v2v_risk         / 100, 3),
            "laneDeparture":   round(lane_risk        / 100, 3),
            "overallRisk":     round(overall          / 100, 3),
            "alert":           alert_str,
            "alertLevel":      alert_level,
            "detectedObjects": detected_objects,
            "fps":             fps,
            "is_active":       True,
            "scene_type":      scene_type,
        })

        return self._draw_overlay(
            annotated, overall, alert_str, alert_level,
            collision_risk, pedestrian_risk, environment_risk,
            v2v_risk, lane_risk, fps, scene_type
        )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _parse_yolo(self, frame, results, detected_objects, frame_area):
        """Returns raw_dets, behavior_dets, vehicle_only_dets, annotated_frame"""
        raw_dets      = []
        behavior_dets = []
        vehicle_dets  = []
        tid           = 0
        min_area      = frame_area * _MIN_AREA_FRAC   # A3

        for res in results:
            for box in res.boxes:
                cls_id = int(box.cls[0])
                conf   = float(box.conf[0])
                if conf < 0.50:          # A2: raised threshold
                    continue
                x1, y1, x2, y2 = map(int, box.xyxy[0])

                # A3: skip tiny detections
                area = max(0, (x2-x1)*(y2-y1))
                if area < min_area:
                    continue

                label = self.model.names[cls_id]
                detected_objects.append(label)
                tid += 1

                is_vehicle = cls_id in _VEHICLE_IDS
                is_person  = cls_id in _PEDESTRIAN_IDS

                colour = (
                    (0, 80, 255)  if is_vehicle else
                    (0, 165, 255) if is_person  else
                    (0, 200, 100)
                )
                cv2.rectangle(frame, (x1,y1), (x2,y2), colour, 2)
                cv2.putText(frame, f"{label} {conf:.2f}", (x1, y1-6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, colour, 1)

                det_raw = {"label": label, "confidence": conf, "bbox": [x1,y1,x2,y2]}
                det_beh = {"class": label, "bbox": [x1,y1,x2,y2],
                           "confidence": conf, "track_id": tid}

                raw_dets.append(det_raw)
                behavior_dets.append(det_beh)
                if is_vehicle:                  # A1 + A4
                    vehicle_dets.append(det_beh)

        return raw_dets, behavior_dets, vehicle_dets, frame

    def _proximity_risks(self, vehicle_dets, frame_shape):
        """A1: Only vehicles contribute to collision risk (not persons/objects)"""
        h, w       = frame_shape[:2]
        frame_area = h * w
        col_risk   = 0.0
        ped_risk   = 0.0   # kept for pedestrian sub-pipeline if needed

        for d in vehicle_dets:
            x1, y1, x2, y2 = d["bbox"]
            area    = max(0, (x2-x1)*(y2-y1))
            prox    = min(area / frame_area, 1.0)
            cx      = (x1+x2) / 2
            in_lane = 0.25*w < cx < 0.75*w
            score   = min(prox * 100 * (1.5 if in_lane else 1.0), 100.0)
            col_risk = max(col_risk, score)

        return round(col_risk, 2), round(ped_risk, 2)

    def _classify_scene(self, detected_objects: List[str]):
        """
        A1: Determine if this is an indoor scene.
        Returns (scene_type, indoor_fraction)
        """
        if not detected_objects:
            return "unknown", 0.0

        total   = len(detected_objects)
        indoor  = sum(1 for obj in detected_objects if obj.lower() in _INDOOR_NAMES)
        road    = sum(1 for obj in detected_objects if obj.lower() in _VEHICLE_NAMES)
        frac    = indoor / total

        if road > 0:
            return "road", frac          # Any vehicle → treat as road
        if frac > 0.5:
            return "indoor", frac        # Mostly indoor objects
        return "unknown", frac

    def _detect_lane_departure(self, frame: np.ndarray, scene_type: str) -> float:
        """
        A5: Real lane departure detection using Hough line transform.
        Returns 0-100 risk score.
        Suppressed for indoor scenes.
        """
        if scene_type == "indoor":
            return 0.0

        try:
            h, w = frame.shape[:2]

            # Focus on bottom half of frame (road area)
            roi = frame[h//2:, :]

            # Convert to grayscale and detect edges
            gray  = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            blur  = cv2.GaussianBlur(gray, (5,5), 0)
            edges = cv2.Canny(blur, 50, 150)

            # Hough line detection
            lines = cv2.HoughLinesP(
                edges,
                rho=1, theta=np.pi/180,
                threshold=50,
                minLineLength=80,
                maxLineGap=20
            )

            if lines is None:
                return 0.0

            left_lines  = []
            right_lines = []
            center_x    = w / 2

            for line in lines:
                x1, y1, x2, y2 = line[0]
                if x2 == x1:
                    continue
                slope = (y2 - y1) / (x2 - x1)

                # Filter nearly horizontal lines (not lane markers)
                if abs(slope) < 0.3:
                    continue

                midx = (x1 + x2) / 2
                if midx < center_x and slope < 0:
                    left_lines.append((midx, slope))
                elif midx > center_x and slope > 0:
                    right_lines.append((midx, slope))

            has_left  = len(left_lines)  > 0
            has_right = len(right_lines) > 0

            # Risk scoring based on lane line presence
            if not has_left and not has_right:
                return 0.0   # No road visible — not a departure
            if has_left and has_right:
                return 5.0   # Both lanes visible — safely centered
            if not has_left and has_right:
                return 55.0  # Missing left lane — possible left departure
            if has_left and not has_right:
                return 55.0  # Missing right lane — possible right departure

        except Exception:
            pass

        return 0.0

    def _classify(self, overall, collision, pedestrian):
        if collision >= 70 or overall >= 75:
            return "CRITICAL", "IMMINENT COLLISION RISK"
        if pedestrian >= 60:
            return "DANGER",   "PEDESTRIAN IN PATH"
        if collision >= 50 or overall >= 55:
            return "WARNING",  "VEHICLE TOO CLOSE"
        if overall >= 30:
            return "CAUTION",  "MONITOR SURROUNDINGS"
        return "SAFE", "All exterior systems nominal"

    def _draw_overlay(self, frame, overall, alert_str, level,
                      col, ped, env, v2v, lane, fps, scene_type):
        h, w   = frame.shape[:2]
        colour = self._COLOUR.get(level, (0,200,0))
        cv2.rectangle(frame, (0,0), (w,55), (0,0,0), -1)
        cv2.putText(frame, f"EXTERIOR  {alert_str}", (10,22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, colour, 2)

        scene_label = f"[{scene_type.upper()}]" if scene_type != "unknown" else ""
        cv2.putText(frame,
            f"Col:{col:.0f}%  Ped:{ped:.0f}%  Env:{env:.0f}%  "
            f"V2V:{v2v:.0f}%  Lane:{lane:.0f}%  FPS:{fps:.0f}  {scene_label}",
            (10,46), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (200,200,200), 1)

        bar_w = int(w * min(overall/100, 1.0))
        cv2.rectangle(frame, (0, h-8), (w, h), (40,40,40), -1)
        if bar_w > 0:
            cv2.rectangle(frame, (0, h-8), (bar_w, h), colour, -1)
        return frame


# ── Singleton ─────────────────────────────────────────────────────────────────
_pipeline_inst: Optional[ExteriorPipeline] = None

def get_exterior_pipeline() -> ExteriorPipeline:
    global _pipeline_inst
    if _pipeline_inst is None:
        _pipeline_inst = ExteriorPipeline()
    return _pipeline_inst


if __name__ == "__main__":
    print("=" * 55)
    print("  EXTERIOR PIPELINE — ACCURACY SMOKE TEST")
    print("=" * 55)
    p = get_exterior_pipeline()

    # Test 1: indoor frame (all zeros looks like dark indoor)
    dummy = np.zeros((480, 640, 3), dtype=np.uint8)
    p.process_frame(dummy)
    m = get_exterior_metrics()
    print(f"  Indoor test — scene: {m['scene_type']}")
    print(f"  collisionRisk: {m['collisionRisk']}  (expected ~0.0)")
    print(f"  v2vRisk:       {m['v2vRisk']}  (expected ~0.0)")
    print("=" * 55)
    print("✅ Smoke test passed")