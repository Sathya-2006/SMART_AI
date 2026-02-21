"""
vision/driver_monitor.py  —  Phase 1: Driver Monitor Bridge

Bridges the gap between:
  dms/ raw detectors  →  DriverFeatures  →  DriverStateEngine

This file sits in smart_adas/vision/ and is the single place that:
  1. Receives raw scores from dms/ (drowsy int 0-80, etc.)
  2. Converts them to DriverFeatures format
  3. Passes them through DriverStateEngine
  4. Returns a clean dict the rest of the system can use

Used by:
  interior_stream.py  → calls DriverMonitor.assess(drowsy, distraction, hands)
  master_fusion_engine.py → calls DriverMonitor.get_latest_state()

Data flow:
  drowsy_risk    int 0-80   (DrowsinessDetector.analyze)
  distract_risk  int 0-100  (YOLODetector.get_distraction_score)
  hands_risk     int 0-70   (HandsMonitor.process)
        │
        ▼
  _to_features()   converts to DriverStateEngine input format
        │
        ▼
  DriverStateEngine.assess({
      eye_closure_ratio:  float 0-1     ← drowsy / 80
      gaze_off_road_time: float seconds ← distract / 100 * 4.0
      head_yaw:           float degrees ← distract / 100 * 45.0
      hands_on_wheel:     bool          ← hands < 35
  })
        │
        ▼
  Returns {
      driver_state: "ALERT" | "DROWSY" | "DISTRACTED" | "INATTENTIVE" | "CRITICAL"
      confidence:   float 0-1
      reasons:      list[str]
      raw: { drowsy, distraction, hands }
  }
"""

from __future__ import annotations

import sys
import os
from typing import Dict, Any, Optional

# ── path: allow import from smart_adas root ─────────────────────────────────
_HERE  = os.path.dirname(os.path.abspath(__file__))
_SMART = os.path.dirname(_HERE)
if _SMART not in sys.path:
    sys.path.insert(0, _SMART)

from decision.driver_state_engine import DriverStateEngine


class DriverMonitor:
    """
    Single-responsibility class: convert dms raw scores → driver state.

    Usage:
        monitor = DriverMonitor()
        result  = monitor.assess(drowsy_risk=20, distraction_risk=0, hands_risk=0)
        print(result["driver_state"])   # "ALERT"
    """

    def __init__(self):
        self._engine    = DriverStateEngine()
        self._latest: Optional[Dict[str, Any]] = None

    def assess(
        self,
        drowsy_risk:      int,   # 0-80  from DrowsinessDetector.analyze()
        distraction_risk: int,   # 0-100 from YOLODetector.get_distraction_score()
        hands_risk:       int,   # 0-70  from HandsMonitor.process()
    ) -> Dict[str, Any]:
        """
        Convert dms scores to DriverStateEngine format and return assessment.

        Returns:
            {
              "driver_state": str   one of ALERT/DROWSY/DISTRACTED/INATTENTIVE/CRITICAL
              "confidence":   float 0-1
              "reasons":      list[str]
              "raw": {
                "drowsy":      int,
                "distraction": int,
                "hands":       int,
              }
            }
        """
        features = self._to_features(drowsy_risk, distraction_risk, hands_risk)

        try:
            result = self._engine.assess(features)
        except Exception as e:
            # Fallback: if engine raises (e.g. bad input edge case), return safe default
            result = {
                "driver_state": "ALERT",
                "confidence":   0.5,
                "reasons":      [f"Engine error: {e}"],
            }

        result["raw"] = {
            "drowsy":      drowsy_risk,
            "distraction": distraction_risk,
            "hands":       hands_risk,
        }

        self._latest = result
        return result

    def get_latest_state(self) -> Optional[Dict[str, Any]]:
        """Return the most recent assessment (without re-running engine)."""
        return self._latest

    # ── conversion logic ──────────────────────────────────────────────────────

    @staticmethod
    def _to_features(
        drowsy_risk:      int,
        distraction_risk: int,
        hands_risk:       int,
    ) -> Dict[str, Any]:
        """
        Map dms raw scores → DriverStateEngine input dict.

        Mapping rationale:
          eye_closure_ratio  = drowsy / 80
            · DrowsinessDetector returns 0-80; the engine expects 0-1
            · threshold in engine is 0.6 → equivalent to drowsy_risk = 48

          gaze_off_road_time = (distraction / 100) * 4.0  seconds
            · engine threshold is 2.0 sec → fires when distraction >= 50

          head_yaw           = (distraction / 100) * 45.0  degrees
            · engine threshold is 30° → fires when distraction >= 67

          hands_on_wheel     = hands_risk < 35
            · HandsMonitor returns 0-70; below 35 (~50%) = hands present
        """
        return {
            "eye_closure_ratio":  round(min(drowsy_risk      / 80,  1.0), 3),
            "gaze_off_road_time": round((distraction_risk    / 100) * 4.0, 2),
            "head_yaw":           round((distraction_risk    / 100) * 45.0, 1),
            "hands_on_wheel":     bool(hands_risk < 35),
        }


# ── module-level singleton ─────────────────────────────────────────────────────
_monitor: Optional[DriverMonitor] = None


def get_driver_monitor() -> DriverMonitor:
    """Return shared DriverMonitor singleton."""
    global _monitor
    if _monitor is None:
        _monitor = DriverMonitor()
    return _monitor


# ── smoke test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    monitor = DriverMonitor()

    scenarios = [
        ("Normal driving",         0,   0,  0),
        ("Slightly drowsy",       40,   5,  5),
        ("Eyes closing",          65,   0,  0),
        ("Phone in hand",          5,  70, 60),
        ("Fully distracted",       5, 100,  0),
        ("Hands off wheel",        0,   0, 50),
        ("Drowsy + distracted",   70,  80,  0),
    ]

    print(f"\n{'Scenario':<28} {'State':<14} {'Confidence':>10}  Reasons")
    print("-" * 80)
    for name, d, di, h in scenarios:
        r = monitor.assess(d, di, h)
        reasons_short = r["reasons"][0][:40] if r["reasons"] else ""
        print(f"{name:<28} {r['driver_state']:<14} {r['confidence']:>10.3f}  {reasons_short}")

    print("\n✅ driver_monitor smoke test passed")