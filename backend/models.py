"""
models.py — Pydantic data models for ADAS + V2V system
All wire-format schemas validated here. Strict typing throughout.
"""

from __future__ import annotations
from typing import List, Optional, Literal, Any, Dict
from pydantic import BaseModel, Field, field_validator
import time


# ── Enums / Literals ──────────────────────────────────────────────────────────

AlertType = Literal[
    "collision", "pedestrian", "overtake", "environment",
    "blindspot", "v2v", "overall", "lane", "pothole"
]

Severity = Literal["LOW", "MEDIUM", "HIGH"]
AlertLevel = Literal["SAFE", "WARNING", "DANGER"]


# ── GPS ───────────────────────────────────────────────────────────────────────

class GPSData(BaseModel):
    lat:       Optional[float] = None
    lon:       Optional[float] = None
    speed_kmh: Optional[float] = None
    heading:   Optional[float] = None
    accuracy_m: Optional[float] = None


# ── Standardised V2V Alert (wire format) ─────────────────────────────────────

class V2VAlert(BaseModel):
    """
    CANONICAL alert packet — this is the exact JSON Vehicle B receives.
    alert_type must be one of the 9 valid lowercase keys.
    """
    vehicle_id:  str
    alert_type:  AlertType
    message:     str
    risk_score:  float = Field(..., ge=0.0, le=1.0)
    severity:    Severity
    location:    GPSData = Field(default_factory=GPSData)
    distance_m:  Optional[float] = None
    timestamp:   str = Field(default_factory=lambda: time.strftime("%H:%M:%S"))
    alert_id:    str = ""                # filled by AlertGenerator

    @field_validator("risk_score")
    @classmethod
    def clamp_score(cls, v: float) -> float:
        return round(max(0.0, min(1.0, v)), 3)


# ── Raw sensor / detection inputs ─────────────────────────────────────────────

class DetectionFrame(BaseModel):
    """
    Snapshot of one processed camera frame from the detection pipeline.
    Populated by DetectionEngine; consumed by RiskEngine.
    """
    # Object detection
    nearest_object_dist_m:  float = 999.0
    pedestrian_dist_m:      Optional[float] = None
    detected_objects:       List[str] = Field(default_factory=list)

    # Driver monitoring
    eye_aspect_ratio:       float = 0.35
    drowsy_frame_count:     int   = 0
    hands_on_wheel:         bool  = True
    gaze_deviation:         float = 0.0   # 0–1

    # Lane
    lane_offset_m:          float = 0.0   # signed metres from centre

    # Environment
    frame_brightness:       float = 0.7   # 0–1
    fog_confidence:         float = 0.0   # 0–1

    # V2V-specific hazards
    pothole_detected:       bool  = False
    unsafe_overtake:        bool  = False
    adjacent_lane_occupied: bool  = False

    # Vehicle dynamics
    speed_kmh:              float = 0.0
    relative_speed_kmh:     float = 0.0   # vs nearest vehicle

    # GPS
    gps: GPSData = Field(default_factory=GPSData)


# ── Risk packet ───────────────────────────────────────────────────────────────

class RiskPacket(BaseModel):
    """
    Computed risk values from RiskEngine, sent to dashboard every frame.
    Mirrors the frontend's expected metric keys exactly.
    """
    # Dashboard metric keys
    speed:             float = 0.0
    collisionRisk:     float = 0.0
    laneDeparture:     float = 0.0
    driverDrowsiness:  float = 0.0
    environmentRisk:   float = 0.0
    v2vRisk:           float = 0.0
    overtakeRisk:      float = 0.0
    overallRisk:       float = 0.0
    blindspotRisk:     float = 0.0
    pedestrianRisk:    float = 0.0
    alertLevel:        AlertLevel = "SAFE"
    detectedObjects:   List[str] = Field(default_factory=list)

    # GPS (forwarded to dashboard)
    latitude:   Optional[float] = None
    longitude:  Optional[float] = None

    @field_validator(
        "collisionRisk", "laneDeparture", "driverDrowsiness",
        "environmentRisk", "v2vRisk", "overtakeRisk", "overallRisk",
        "blindspotRisk", "pedestrianRisk", mode="after"
    )
    @classmethod
    def clamp_risk(cls, v: float) -> float:
        return round(max(0.0, min(1.0, v)), 3)


# ── WebSocket envelope ────────────────────────────────────────────────────────

class DashboardPacket(BaseModel):
    """Full packet sent to the Vehicle A dashboard WebSocket."""
    metrics: Dict[str, Any]
    gps:     Dict[str, Any]
    alerts:  Dict[str, Any]
    system:  Dict[str, Any]