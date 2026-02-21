"""
InteriorRiskFusion - FIXED VERSION

BUG #1 FIXED: AlertLevel enum now has correct string values
BUG #2 FIXED: Removed undefined `overall_risk += 10` line
BUG #3 FIXED: interiorAlert returns human-readable string not int
"""

from typing import Dict, Optional
from enum import Enum


class AlertLevel(Enum):
    SAFE               = "SAFE"
    DRIVER_DROWSY      = "DRIVER DROWSY"
    DISTRACTED_DRIVING = "DISTRACTED DRIVING"
    HANDS_OFF_WHEEL    = "HANDS OFF WHEEL"
    HIGH_RISK          = "HIGH RISK"
    CRITICAL           = "CRITICAL"


class InteriorRiskFusion:

    def __init__(
        self,
        drowsy_weight: float = 0.4,
        distraction_weight: float = 0.3,
        hands_weight: float = 0.3,
        drowsy_threshold: int = 75,
        distraction_threshold: int = 60,
        hands_threshold: int = 60,
    ):
        weight_sum = drowsy_weight + distraction_weight + hands_weight
        if abs(weight_sum - 1.0) > 0.01:
            raise ValueError(f"Weights must sum to 1.0, got {weight_sum:.3f}.")

        self.drowsy_weight         = drowsy_weight
        self.distraction_weight    = distraction_weight
        self.hands_weight          = hands_weight
        self.drowsy_threshold      = drowsy_threshold
        self.distraction_threshold = distraction_threshold
        self.hands_threshold       = hands_threshold
        self._risk_buffer          = []
        self._buffer_size          = 5

    def fuse(self, drowsy: float, distraction: float, hands: float) -> Dict:
        """
        drowsy:      0-80   from DrowsinessDetector.analyze()
        distraction: 0-100  from YOLODetector.get_distraction_score()
        hands:       0-70   from HandsMonitor.process()

        Returns dict with overallInteriorRisk (0-100) and interiorAlert (str)
        """
        self._validate("drowsy",      drowsy,      0, 80)
        self._validate("distraction", distraction, 0, 100)
        self._validate("hands",       hands,       0, 70)

        # Normalise to 0-100
        d_norm = (drowsy / 80)  * 100
        h_norm = (hands  / 70)  * 100
        di     = distraction

        raw = (
            self.drowsy_weight      * d_norm
            + self.distraction_weight * di
            + self.hands_weight     * h_norm
        )

        self._risk_buffer.append(raw)
        if len(self._risk_buffer) > self._buffer_size:
            self._risk_buffer.pop(0)
        overall = max(0.0, min(100.0, sum(self._risk_buffer) / len(self._risk_buffer)))

        alert = self._determine_alert(d_norm, di, h_norm)

        return {
            "overallInteriorRisk": round(overall, 2),
            "interiorAlert":       alert.value,
            "breakdown":           {"drowsy": drowsy, "distraction": distraction, "hands": hands},
            "weights":             {"drowsy": self.drowsy_weight, "distraction": self.distraction_weight, "hands": self.hands_weight},
            "triggered_alerts":    self._triggered(d_norm, di, h_norm),
        }

    def _validate(self, name, value, lo, hi):
        if not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be numeric")
        if value < lo or value > hi:
            raise ValueError(f"{name} must be in [{lo}, {hi}], got {value}")

    def _determine_alert(self, d_norm, distraction, h_norm):
        # FIX: only uses enum values that actually exist in AlertLevel
        # FIX: removed undefined `overall_risk += 10`
        if d_norm > 90 and h_norm > 85:
            return AlertLevel.CRITICAL
        if d_norm > self.drowsy_threshold:
            return AlertLevel.DRIVER_DROWSY
        if distraction > self.distraction_threshold:
            return AlertLevel.DISTRACTED_DRIVING
        if h_norm > self.hands_threshold:
            return AlertLevel.HANDS_OFF_WHEEL
        return AlertLevel.SAFE

    def _triggered(self, d_norm, di, h_norm):
        out = []
        if d_norm > self.drowsy_threshold:      out.append("DRIVER_DROWSY")
        if di     > self.distraction_threshold: out.append("DISTRACTED_DRIVING")
        if h_norm > self.hands_threshold:       out.append("HANDS_OFF_WHEEL")
        return out or ["SAFE"]

    def update_weights(self, drowsy_weight=None, distraction_weight=None, hands_weight=None):
        nw = [
            drowsy_weight      if drowsy_weight      is not None else self.drowsy_weight,
            distraction_weight if distraction_weight is not None else self.distraction_weight,
            hands_weight       if hands_weight       is not None else self.hands_weight,
        ]
        if abs(sum(nw) - 1.0) > 0.01:
            raise ValueError(f"Weights must sum to 1.0, got {sum(nw):.3f}")
        if drowsy_weight      is not None: self.drowsy_weight      = drowsy_weight
        if distraction_weight is not None: self.distraction_weight = distraction_weight
        if hands_weight       is not None: self.hands_weight       = hands_weight

    def update_thresholds(self, drowsy_threshold=None, distraction_threshold=None, hands_threshold=None):
        if drowsy_threshold      is not None: self.drowsy_threshold      = max(0, min(drowsy_threshold, 100))
        if distraction_threshold is not None: self.distraction_threshold = max(0, min(distraction_threshold, 100))
        if hands_threshold       is not None: self.hands_threshold       = max(0, min(hands_threshold, 100))

    def get_configuration(self):
        return {
            "weights":    {"drowsy": self.drowsy_weight, "distraction": self.distraction_weight, "hands": self.hands_weight},
            "thresholds": {"drowsy": self.drowsy_threshold, "distraction": self.distraction_threshold, "hands": self.hands_threshold},
        }


if __name__ == "__main__":
    f = InteriorRiskFusion()
    tests = [
        ("All clear",       0,   0,  0),
        ("Mild drowsy",    35,   5, 10),
        ("Phone in hand",   5,  70, 60),
        ("Falling asleep", 75,  10, 20),
        ("All bad",        75,  70, 65),
    ]
    print(f"\n{'Scenario':<22} {'Risk':>6}  Alert")
    print("-" * 52)
    for name, d, di, h in tests:
        r = f.fuse(d, di, h)
        print(f"{name:<22} {r['overallInteriorRisk']:>5.1f}%  {r['interiorAlert']}")
    print("\n✅ risk_fusion smoke test passed")