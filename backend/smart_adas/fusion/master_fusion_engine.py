"""
master_fusion_engine.py

Master Fusion Engine for SMART ADAS System.
Combines ALL risk signals from interior + exterior cameras into one
unified risk score and final alert for the dashboard.

Signal Sources (all your existing modules):
┌─────────────────────────────────────────────────────────┐
│  INTERIOR (dms/)                                        │
│   ├── Drowsiness.py        → drowsy_risk   (0–80)      │
│   ├── hands_monitor.py     → hands_risk    (0–70)      │
│   ├── yolo_detector.py     → distraction   (0–100)     │
│   └── risk_fusion.py       → interiorRisk  (0–100)     │
│                                                         │
│  EXTERIOR (smart_adas/)                                 │
│   ├── hazard_detector.py   → collision_risk (0–100)    │
│   ├── blindspot_analyzer.py→ blindspot_risk (0–1)      │
│   ├── vehicle_behavior_analyzer.py → vehicle_risk(0–1) │
│   ├── environment_analyzer.py → env_risk    (0–100)    │
│   └── hazard_risk_engine.py→ hazard_risk   (0–1)       │
│                                                         │
│  DECISIONS (smart_adas/)                                │
│   ├── Decisionengine.py    → ADASCommand               │
│   └── alert_formatter.py  → formatted alerts           │
└─────────────────────────────────────────────────────────┘
            ↓
    master_fusion_engine.py
            ↓
    ┌──────────────────────┐
    │  overallRisk  0–100  │
    │  finalAlert   str    │
    │  dashboard metrics   │
    └──────────────────────┘

Author: SMART ADAS Engineering
Version: 1.0.0
"""

from typing import Dict, Any, Optional, List
from datetime import datetime
import logging


# ── Weight Configuration ───────────────────────────────────────────────────────
# These weights define how much each signal contributes to the final risk score.
# They sum to 1.0. Adjust based on your validation data.

FUSION_WEIGHTS = {
    # Interior signals
    "interior_overall":   0.25,   # combined drowsy + distraction + hands
    
    # Exterior signals
    "collision_risk":     0.25,   # vehicles/pedestrians directly ahead
    "blindspot_risk":     0.12,   # vehicles in blind spot
    "vehicle_behavior":   0.12,   # overspeeding, tailgating, wrong-side
    "environment_risk":   0.10,   # fog, night, glare
    "hazard_risk":        0.16,   # potholes, debris, animals (from hazard_risk_engine)
}

assert abs(sum(FUSION_WEIGHTS.values()) - 1.0) < 1e-9, "Weights must sum to 1.0"


# ── Alert Thresholds ───────────────────────────────────────────────────────────
ALERT_THRESHOLDS = {
    "CRITICAL": 70,
    "WARNING":  45,
    "CAUTION":  25,
    "SAFE":      0,
}

# Per-signal override thresholds (one signal alone can force a higher alert)
OVERRIDE_THRESHOLDS = {
    "collision_risk":   75,   # any single signal above this → force WARNING minimum
    "interior_overall": 65,
    "blindspot_risk":   75,   # blindspot_risk is 0–100 after normalisation
}


class MasterFusionEngine:
    """
    Combines all interior and exterior ADAS risk signals into a single
    fused risk score and alert label.

    Usage
    -----
    engine = MasterFusionEngine()

    # Every frame / every WebSocket tick:
    result = engine.fuse(
        interior_metrics = get_interior_metrics(),   # from interior_stream.py
        exterior_metrics = get_exterior_metrics(),   # from exterior_pipeline.py
        blindspot_result = blindspot_analyzer.update(...),
        vehicle_behavior = vehicle_behavior_analyzer.analyze(...),
        hazard_risk_result = hazard_risk_engine.calculate_risk(...),
    )

    # result contains everything the dashboard needs
    broadcast_to_websocket(result)
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self._frame_count = 0

        # Lazy-import decision engine (avoids circular imports)
        self._decision_engine  = None
        self._alert_formatter  = None

        self.logger.info("[MasterFusion] Initialized ✅")

    # ── Public API ─────────────────────────────────────────────────────────────
    def fuse(
        self,
        interior_metrics:    Dict[str, Any],
        exterior_metrics:    Dict[str, Any],
        blindspot_result:    Optional[Dict] = None,
        vehicle_behavior:    Optional[Dict] = None,
        hazard_risk_result:  Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """
        Fuse all signals into a single dashboard-ready result.

        Parameters
        ----------
        interior_metrics   : output of get_interior_metrics()
                             keys: drowsiness, distraction, handsOff,
                                   overallRisk, alert
        exterior_metrics   : output of get_exterior_metrics()
                             keys: collisionRisk, pedestrianRisk,
                                   environmentRisk, overallRisk, alert,
                                   vehicleCount, pedestrianCount, stopSign
        blindspot_result   : output of BlindspotAnalyzer.update()
                             keys: blindspot_risk (0-1), blindspot_alerts
        vehicle_behavior   : output of VehicleBehaviorAnalyzer.analyze()
                             keys: vehicle_risk (0-1), vehicle_behaviors
        hazard_risk_result : output of HazardRiskEngine.calculate_risk()
                             keys: environment_risk (0-1), reasons,
                                   risk_breakdown

        Returns
        -------
        {
            # ── Core dashboard fields ──
            "overallRisk":       float,   # 0–100  → gauge
            "finalAlert":        str,     # → alerts panel
            "alertSeverity":     str,     # "safe"|"caution"|"warning"|"critical"
            "systemMode":        str,     # "SAFE"|"CAUTION"|"WARNING"|"ALERT"

            # ── Per-signal breakdown (for metric cards) ──
            "signals": {
                "interiorRisk":      float,
                "drowsiness":        float,
                "distraction":       float,
                "handsOff":          float,
                "collisionRisk":     float,
                "pedestrianRisk":    float,
                "environmentRisk":   float,
                "blindspotRisk":     float,
                "vehicleBehavior":   float,
                "hazardRisk":        float,
            },

            # ── Decision engine output ──
            "decision": {
                "interventionLevel": str,
                "brakeRequest":      float,
                "steeringRequest":   float,
                "warningType":       str | None,
            },

            # ── Formatted alerts list ──
            "alerts": [ { "alert_title", "cause", "probability",
                          "action", "priority" }, ... ],

            # ── Metadata ──
            "timestamp":   str,
            "frameCount":  int,
            "stopSign":    bool,
        }
        """
        self._frame_count += 1

        # ── 1. Extract & normalise each signal to 0–100 ────────────────────────
        signals = self._extract_signals(
            interior_metrics, exterior_metrics,
            blindspot_result, vehicle_behavior, hazard_risk_result
        )

        # ── 2. Weighted fusion ────────────────────────────────────────────────
        overall = self._weighted_fusion(signals)

        # ── 3. Override logic (one critical signal forces alert level up) ──────
        overall = self._apply_overrides(overall, signals)

        # ── 4. Determine alert and system mode ───────────────────────────────
        alert_severity, system_mode = self._classify(overall)
        final_alert = self._build_alert_text(
            alert_severity, signals,
            interior_metrics, exterior_metrics
        )

        # ── 5. Decision engine ────────────────────────────────────────────────
        decision = self._run_decision_engine(overall, alert_severity, signals)

        # ── 6. Formatted alerts (for alerts panel) ────────────────────────────
        formatted_alerts = self._build_formatted_alerts(
            alert_severity, signals,
            interior_metrics, exterior_metrics
        )

        return {
            # Core
            "overallRisk":   round(overall, 1),
            "finalAlert":    final_alert,
            "alertSeverity": alert_severity,
            "systemMode":    system_mode,

            # Signal breakdown
            "signals": {k: round(v, 1) for k, v in signals.items()},

            # Decision
            "decision": decision,

            # Alerts list
            "alerts": formatted_alerts,

            # Metadata
            "timestamp":  datetime.now().isoformat(),
            "frameCount": self._frame_count,
            "stopSign":   exterior_metrics.get("stopSign", False),
        }

    # ── Signal extraction ─────────────────────────────────────────────────────
    def _extract_signals(
        self,
        int_m: Dict, ext_m: Dict,
        bs:    Optional[Dict],
        vb:    Optional[Dict],
        hr:    Optional[Dict],
    ) -> Dict[str, float]:
        """Extract and normalise all signals to 0–100 scale."""

        # ── Interior signals (already 0–100 from dms/risk_fusion.py) ──────────
        interior_overall = float(int_m.get("overallRisk",   0))
        drowsiness       = float(int_m.get("drowsiness",    0))
        distraction      = float(int_m.get("distraction",   0))
        hands_off        = float(int_m.get("handsOff",      0))

        # ── Exterior signals (already 0–100 from exterior_pipeline.py) ────────
        collision_risk   = float(ext_m.get("collisionRisk",   0))
        pedestrian_risk  = float(ext_m.get("pedestrianRisk",  0))
        env_risk_ext     = float(ext_m.get("environmentRisk", 0))

        # ── Blindspot risk (0–1 → normalise to 0–100) ─────────────────────────
        bs_raw  = float((bs or {}).get("blindspot_risk", 0))
        bs_risk = min(100.0, bs_raw * 100)

        # ── Vehicle behavior risk (0–1 → normalise to 0–100) ──────────────────
        vb_raw  = float((vb or {}).get("vehicle_risk", 0))
        vb_risk = min(100.0, vb_raw * 100)

        # ── Hazard risk engine (environment_risk 0–1 → 0–100) ─────────────────
        # hazard_risk_engine returns "environment_risk" as the combined score
        hr_raw   = float((hr or {}).get("environment_risk", 0))
        haz_risk = min(100.0, hr_raw * 100)

        return {
            "interiorRisk":    interior_overall,
            "drowsiness":      drowsiness,
            "distraction":     distraction,
            "handsOff":        hands_off,
            "collisionRisk":   collision_risk,
            "pedestrianRisk":  pedestrian_risk,
            "environmentRisk": env_risk_ext,
            "blindspotRisk":   bs_risk,
            "vehicleBehavior": vb_risk,
            "hazardRisk":      haz_risk,
        }

    # ── Weighted fusion ───────────────────────────────────────────────────────
    def _weighted_fusion(self, signals: Dict[str, float]) -> float:
        """Combine signals using FUSION_WEIGHTS."""
        score = (
            signals["interiorRisk"]    * FUSION_WEIGHTS["interior_overall"] +
            signals["collisionRisk"]   * FUSION_WEIGHTS["collision_risk"]   +
            signals["blindspotRisk"]   * FUSION_WEIGHTS["blindspot_risk"]   +
            signals["vehicleBehavior"] * FUSION_WEIGHTS["vehicle_behavior"] +
            signals["environmentRisk"] * FUSION_WEIGHTS["environment_risk"] +
            signals["hazardRisk"]      * FUSION_WEIGHTS["hazard_risk"]
        )
        return min(100.0, score)

    # ── Override logic ────────────────────────────────────────────────────────
    def _apply_overrides(self, overall: float, signals: Dict[str, float]) -> float:
        """
        Prevent a dangerous single signal from being diluted by other safe signals.
        If one signal exceeds its override threshold, we raise the floor of
        overallRisk to at least ALERT_THRESHOLDS["WARNING"].
        """
        for signal_key, threshold in OVERRIDE_THRESHOLDS.items():
            val = signals.get(signal_key, 0)
            if val >= threshold:
                floor = float(ALERT_THRESHOLDS["WARNING"])
                if overall < floor:
                    self.logger.debug(
                        f"[MasterFusion] Override: {signal_key}={val:.1f} "
                        f"raises overall from {overall:.1f} to {floor}"
                    )
                    overall = floor
        return overall

    # ── Alert classification ──────────────────────────────────────────────────
    def _classify(self, overall: float):
        """Return (alert_severity, system_mode) from overall risk."""
        if overall >= ALERT_THRESHOLDS["CRITICAL"]:
            return "critical", "ALERT"
        elif overall >= ALERT_THRESHOLDS["WARNING"]:
            return "warning", "WARNING"
        elif overall >= ALERT_THRESHOLDS["CAUTION"]:
            return "caution", "CAUTION"
        else:
            return "safe", "SAFE"

    # ── Alert text builder ────────────────────────────────────────────────────
    def _build_alert_text(
        self,
        severity: str,
        signals:  Dict[str, float],
        int_m:    Dict,
        ext_m:    Dict,
    ) -> str:
        """Build a human-readable alert string for the dashboard header."""

        if severity == "safe":
            return "✓ All systems nominal"

        # Find the dominant signal
        ranked = sorted(
            [
                ("Drowsiness",        signals["drowsiness"]),
                ("Distraction",       signals["distraction"]),
                ("Hands Off Wheel",   signals["handsOff"]),
                ("Collision Risk",    signals["collisionRisk"]),
                ("Pedestrian",        signals["pedestrianRisk"]),
                ("Blind Spot",        signals["blindspotRisk"]),
                ("Vehicle Behavior",  signals["vehicleBehavior"]),
                ("Environment",       signals["environmentRisk"]),
                ("Road Hazard",       signals["hazardRisk"]),
            ],
            key=lambda x: x[1],
            reverse=True,
        )

        top_label, top_val = ranked[0]

        # Use interior alert text when interior is dominant
        interior_alert = int_m.get("alert", "")
        if top_label in ("Drowsiness", "Distraction", "Hands Off Wheel"):
            if interior_alert and interior_alert not in ("SAFE", "INITIALIZING"):
                return f"🚨 {interior_alert}"

        # Use exterior alert text when exterior is dominant
        exterior_alert = ext_m.get("alert", "")
        if top_label in ("Collision Risk", "Pedestrian"):
            if exterior_alert and exterior_alert not in ("SAFE", "INITIALIZING"):
                return f"🚨 {exterior_alert}"

        # Fallback generic alerts
        prefix = "🚨" if severity == "critical" else "⚠️"
        return f"{prefix} {top_label} – Risk {top_val:.0f}%"

    # ── Decision engine integration ───────────────────────────────────────────
    def _run_decision_engine(
        self,
        overall:  float,
        severity: str,
        signals:  Dict[str, float],
    ) -> Dict[str, Any]:
        """
        Call Decisionengine.py with a normalised risk assessment.
        Falls back to a rule-based dict if DecisionEngine is unavailable.
        """
        try:
            if self._decision_engine is None:
                from decision.Decisionengine import DecisionEngine
                self._decision_engine = DecisionEngine()

            risk_assessment = {
                "fused_risk_score": overall / 100.0,
                "risk_level": severity.upper().replace("SAFE", "LOW")
                              .replace("CAUTION", "LOW")
                              .replace("WARNING", "HIGH")
                              .replace("CRITICAL", "CRITICAL"),
                "individual_risks": {
                    "temporal":   signals["collisionRisk"]   / 100.0,
                    "blindspot":  signals["blindspotRisk"]   / 100.0,
                    "driver":     signals["interiorRisk"]    / 100.0,
                    "hazard":     signals["hazardRisk"]      / 100.0,
                },
            }
            cmd = self._decision_engine.decide(risk_assessment)
            return cmd.to_dict()

        except Exception as e:
            self.logger.debug(f"[MasterFusion] DecisionEngine fallback: {e}")
            # Rule-based fallback
            return self._fallback_decision(overall, severity)

    def _fallback_decision(self, overall: float, severity: str) -> Dict:
        """Simple rule-based decision when DecisionEngine is unavailable."""
        if severity == "safe":
            return {"interventionLevel": "NONE",    "brakeRequest": 0.0,
                    "steeringRequest": 0.0,         "warningType": None}
        elif severity == "caution":
            return {"interventionLevel": "WARNING", "brakeRequest": 0.0,
                    "steeringRequest": 0.0,         "warningType": "visual"}
        elif severity == "warning":
            brake = round((overall - 45) / 25 * 0.4 + 0.1, 2)
            return {"interventionLevel": "GENTLE_INTERVENTION",
                    "brakeRequest": min(0.5, brake),
                    "steeringRequest": 0.0,
                    "warningType": "visual_audible"}
        else:   # critical
            brake = round((overall - 70) / 30 * 0.4 + 0.5, 2)
            return {"interventionLevel": "EMERGENCY_INTERVENTION",
                    "brakeRequest": min(1.0, brake),
                    "steeringRequest": 0.0,
                    "warningType": "visual_audible_haptic"}

    # ── Formatted alerts for alerts panel ─────────────────────────────────────
    def _build_formatted_alerts(
        self,
        severity: str,
        signals:  Dict[str, float],
        int_m:    Dict,
        ext_m:    Dict,
    ) -> List[Dict]:
        """
        Build the alerts list using AlertFormatter from
        smart_adas/alerts/alert_formatter.py.
        Falls back to a simple list if import fails.
        """
        risks = self._build_risk_list(severity, signals)

        if not risks:
            return [{
                "alert_title": "SAFE DRIVING",
                "cause":       "No significant risks detected",
                "probability": "0.0%",
                "action":      "Continue safe driving practices.",
                "priority":    "SAFE",
            }]

        try:
            if self._alert_formatter is None:
                from alerts.alert_formatter import AlertFormatter
                self._alert_formatter = AlertFormatter()
            return self._alert_formatter.format_multiple_alerts(risks)

        except Exception as e:
            self.logger.debug(f"[MasterFusion] AlertFormatter fallback: {e}")
            # Simple fallback format
            return [
                {
                    "alert_title": r["cause"].upper(),
                    "cause":       r["cause"],
                    "probability": f"{r['probability']*100:.1f}%",
                    "action":      "Exercise caution.",
                    "priority":    r["priority"],
                }
                for r in risks
            ]

    def _build_risk_list(
        self,
        severity: str,
        signals:  Dict[str, float],
    ) -> List[Dict]:
        """Convert signals dict into the risk list format AlertFormatter expects."""
        if severity == "safe":
            return []

        risks = []

        # Map each signal to AlertFormatter cause strings
        signal_to_cause = [
            ("drowsiness",      "drowsy driving detected",             65),
            ("distraction",     "driver distraction detected",         60),
            ("handsOff",        "driver drowsy and distracted",        60),
            ("collisionRisk",   "very close distance to front vehicle", 60),
            ("pedestrianRisk",  "sudden braking by front vehicle",     55),
            ("blindspotRisk",   "vehicle in blind spot",               60),
            ("vehicleBehavior", "tailgating - following too closely",  55),
            ("environmentRisk", "poor visibility conditions",          50),
            ("hazardRisk",      "sudden braking by front vehicle",     55),
        ]

        for key, cause, threshold in signal_to_cause:
            val = signals.get(key, 0)
            if val >= threshold:
                prob   = val / 100.0
                prio   = "HIGH" if val >= 70 else "MEDIUM"
                risks.append({"cause": cause, "probability": prob, "priority": prio})

        return risks


# ── Convenience function ───────────────────────────────────────────────────────
def create_master_fusion_engine() -> MasterFusionEngine:
    """Factory function – use this in camera_stream.py / main.py."""
    return MasterFusionEngine()


# ── Quick smoke-test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    engine = MasterFusionEngine()

    # Simulate dangerous scenario
    result = engine.fuse(
        interior_metrics={
            "drowsiness": 72, "distraction": 55, "handsOff": 40,
            "overallRisk": 65, "alert": "DRIVER DROWSY",
        },
        exterior_metrics={
            "collisionRisk": 80, "pedestrianRisk": 30,
            "environmentRisk": 20, "overallRisk": 60,
            "alert": "COLLISION RISK", "vehicleCount": 3,
            "pedestrianCount": 1, "stopSign": False,
        },
        blindspot_result={"blindspot_risk": 0.7, "blindspot_alerts": []},
        vehicle_behavior={"vehicle_risk": 0.5, "vehicle_behaviors": []},
        hazard_risk_result={"environment_risk": 0.4, "reasons": [], "risk_breakdown": {}},
    )

    print("=" * 60)
    print("MASTER FUSION ENGINE – SMOKE TEST")
    print("=" * 60)
    print(f"Overall Risk  : {result['overallRisk']}%")
    print(f"Final Alert   : {result['finalAlert']}")
    print(f"System Mode   : {result['systemMode']}")
    print(f"Alert Severity: {result['alertSeverity']}")
    print(f"\nSignal Breakdown:")
    for k, v in result["signals"].items():
        bar = "█" * int(v / 5)
        print(f"  {k:<18} {v:5.1f}%  {bar}")
    print(f"\nDecision      : {result['decision']['interventionLevel']}")
    print(f"Brake Request : {result['decision']['brakeRequest']:.2f}")
    print(f"\nAlerts ({len(result['alerts'])}):")
    for a in result["alerts"]:
        print(f"  [{a['priority']}] {a['alert_title']} – {a['cause']}")
    print("=" * 60)