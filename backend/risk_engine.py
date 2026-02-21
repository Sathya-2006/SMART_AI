"""
risk_engine.py — RiskEngine
Pure computation layer. Takes a DetectionFrame → returns a RiskPacket.
No I/O, no side effects — fully testable in isolation.
"""

from __future__ import annotations

import logging
import math

from config import config
from models import AlertLevel, DetectionFrame, RiskPacket

logger = logging.getLogger("adas.risk")


class RiskEngine:
    """
    Stateless risk calculator.  All methods are pure functions of the frame.
    The only stateful element is the EMA smoother for overall risk.
    """

    SMOOTHING_ALPHA: float = 0.35   # EMA weight for overall risk

    def __init__(self) -> None:
        self._ema_overall: float = 0.0

    # ── Public entry point ────────────────────────────────────────────────────

    def compute(self, frame: DetectionFrame) -> RiskPacket:
        """
        Compute all risk scores from a DetectionFrame.
        Returns a validated RiskPacket ready for broadcast.
        """
        collision    = self._collision_risk(frame)
        lane         = self._lane_risk(frame)
        drowsiness   = self._drowsiness_risk(frame)
        environment  = self._environment_risk(frame)
        v2v          = self._v2v_risk(frame, environment)
        overtake     = self._overtake_risk(frame)
        blindspot    = self._blindspot_risk(frame)
        pedestrian   = self._pedestrian_risk(frame)

        overall_raw  = self._overall_risk(
            collision, lane, drowsiness, environment, v2v, overtake
        )

        # Smooth overall risk to avoid jarring jumps on dashboard
        self._ema_overall = (
            self.SMOOTHING_ALPHA * overall_raw
            + (1.0 - self.SMOOTHING_ALPHA) * self._ema_overall
        )
        overall = self._ema_overall

        alert_level = self._classify(overall)

        return RiskPacket(
            speed            = frame.speed_kmh,
            collisionRisk    = collision,
            laneDeparture    = lane,
            driverDrowsiness = drowsiness,
            environmentRisk  = environment,
            v2vRisk          = v2v,
            overtakeRisk     = overtake,
            overallRisk      = overall,
            blindspotRisk    = blindspot,
            pedestrianRisk   = pedestrian,
            alertLevel       = alert_level,
            detectedObjects  = frame.detected_objects,
            latitude         = frame.gps.lat,
            longitude        = frame.gps.lon,
        )

    # ── Individual risk calculators ───────────────────────────────────────────

    def _collision_risk(self, f: DetectionFrame) -> float:
        """
        1 - (distance / safe_distance), clamped 0–1.
        Below COLLISION_OVERRIDE_DIST → always 1.0.
        """
        d = f.nearest_object_dist_m
        if d <= config.COLLISION_OVERRIDE_DIST:
            return 1.0
        if d >= config.SAFE_DISTANCE_M:
            return 0.0
        return self._clamp(1.0 - (d / config.SAFE_DISTANCE_M))

    def _lane_risk(self, f: DetectionFrame) -> float:
        """abs(offset) / max_lane_width → 0–1."""
        return self._clamp(abs(f.lane_offset_m) / config.MAX_LANE_WIDTH_M)

    def _drowsiness_risk(self, f: DetectionFrame) -> float:
        """
        Ramps up linearly as EAR drops below threshold
        and as consecutive drowsy frames accumulate.
        """
        ear_risk = self._clamp(
            (config.EAR_THRESHOLD - f.eye_aspect_ratio) / config.EAR_THRESHOLD
        ) if f.eye_aspect_ratio < config.EAR_THRESHOLD else 0.0

        frame_risk = self._clamp(
            f.drowsy_frame_count / config.DROWSY_CONSEC_FRAMES
        )

        return self._clamp(0.6 * ear_risk + 0.4 * frame_risk)

    def _environment_risk(self, f: DetectionFrame) -> float:
        """
        Low brightness and/or high fog confidence → high risk.
        risk = 1 − normalised_brightness, boosted by fog.
        """
        brightness_risk = self._clamp(1.0 - (f.frame_brightness / 1.0))
        fog_boost       = f.fog_confidence * 0.4
        return self._clamp(brightness_risk + fog_boost)

    def _v2v_risk(self, f: DetectionFrame, env_risk: float) -> float:
        """
        Additive contributions from V2V-specific hazards.
        Sources: pothole, close pedestrian, poor visibility.
        """
        score = 0.0
        if f.pothole_detected:
            score += config.V2V_POTHOLE_RISK
        if (f.pedestrian_dist_m is not None
                and f.pedestrian_dist_m < config.PEDESTRIAN_DANGER_DIST_M):
            score += config.V2V_PEDESTRIAN_RISK
        if env_risk >= config.FOG_THRESHOLD:
            score += config.V2V_POOR_VISIBILITY_RISK
        return self._clamp(score)

    def _overtake_risk(self, f: DetectionFrame) -> float:
        """
        High if unsafe_overtake flagged.
        Scaled by relative speed when adjacent lane is occupied.
        """
        if f.unsafe_overtake:
            return config.OVERTAKE_UNSAFE_RISK
        if f.adjacent_lane_occupied:
            rel_factor = self._clamp(abs(f.relative_speed_kmh) / 30.0)
            return self._clamp(config.OVERTAKE_BASE_RISK * rel_factor)
        return 0.0

    def _blindspot_risk(self, f: DetectionFrame) -> float:
        """Proxy: adjacent lane occupied + high relative speed."""
        if not f.adjacent_lane_occupied:
            return 0.0
        return self._clamp(0.4 + self._clamp(abs(f.relative_speed_kmh) / 40.0) * 0.6)

    def _pedestrian_risk(self, f: DetectionFrame) -> float:
        """Inversely proportional to pedestrian proximity."""
        if f.pedestrian_dist_m is None:
            return 0.0
        if f.pedestrian_dist_m <= 2.0:
            return 1.0
        return self._clamp(
            1.0 - (f.pedestrian_dist_m / config.PEDESTRIAN_DANGER_DIST_M)
        )

    def _overall_risk(
        self,
        collision: float,
        lane:      float,
        drowsy:    float,
        env:       float,
        v2v:       float,
        overtake:  float,
    ) -> float:
        return self._clamp(
            config.W_COLLISION   * collision
            + config.W_LANE      * lane
            + config.W_DROWSINESS * drowsy
            + config.W_ENVIRONMENT * env
            + config.W_V2V       * v2v
            + config.W_OVERTAKE  * overtake
        )

    # ── Classification ────────────────────────────────────────────────────────

    @staticmethod
    def _classify(overall: float) -> AlertLevel:
        if overall >= config.RISK_THRESHOLD_HIGH:
            return "DANGER"
        if overall >= config.RISK_THRESHOLD_WARN:
            return "WARNING"
        return "SAFE"

    # ── Utility ───────────────────────────────────────────────────────────────

    @staticmethod
    def _clamp(v: float) -> float:
        return max(0.0, min(1.0, v))