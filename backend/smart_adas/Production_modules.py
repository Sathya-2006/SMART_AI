"""
Mock Production Modules
Simulated implementations of locked production components.

These mocks simulate the behavior of:
1. Level1TemporalPipeline (production-locked)
2. MasterFusionEngine (production-locked)
3. Domain logic modules (hazard, blindspot, driver, vehicle, V2V)

For actual deployment, these would be replaced with real implementations.
"""

import random
from typing import Dict, Any, List


# ============================================================================
# PRODUCTION-LOCKED COMPONENTS (DO NOT MODIFY)
# ============================================================================

class FeatureBuffer:
    """Mock feature buffer for temporal pipeline."""
    def __init__(self, buffer_size: int = 30):
        self.buffer = []
        self.buffer_size = buffer_size
    
    def add_features(self, features: Dict[str, Any]) -> None:
        self.buffer.append(features)
        if len(self.buffer) > self.buffer_size:
            self.buffer.pop(0)
    
    def get_temporal_features(self) -> List[Dict[str, Any]]:
        return self.buffer


class TemporalFeatures:
    """Mock temporal feature extractor."""
    @staticmethod
    def extract(frame: Any, sensor_data: Dict[str, Any]) -> Dict[str, Any]:
        return {
            'optical_flow': random.uniform(0, 10),
            'ttc': sensor_data.get('distance_to_lead_m', 100) / max(sensor_data.get('speed_mps', 10), 0.1),
            'relative_velocity': random.uniform(-5, 5)
        }


class TemporalRiskEngine:
    """Mock temporal risk computation engine."""
    @staticmethod
    def compute_risk(temporal_features: List[Dict[str, Any]]) -> float:
        if not temporal_features:
            return 0.0
        
        # Simulate risk based on TTC
        latest = temporal_features[-1]
        ttc = latest.get('ttc', 100)
        
        if ttc < 1.5:
            return 95.0  # Critical
        elif ttc < 3.0:
            return 70.0  # High
        elif ttc < 5.0:
            return 40.0  # Medium
        else:
            return 10.0  # Low


class Level1TemporalPipeline:
    """
    PRODUCTION-LOCKED Level-1 Temporal Pipeline.
    
    This is the existing production system that MUST NOT be modified.
    Uses deterministic rule-based temporal collision risk assessment.
    """
    
    def __init__(self):
        self.feature_buffer = FeatureBuffer(buffer_size=30)
        self.temporal_features = TemporalFeatures()
        self.temporal_risk_engine = TemporalRiskEngine()
    
    def process(self, frame: Any, sensor_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process frame and sensor data through temporal pipeline.
        
        Args:
            frame: Camera frame
            sensor_data: Sensor readings
        
        Returns:
            dict: {
                'temporal_collision_risk': float (0-100 scale),
                'features': dict,
                'buffer_size': int
            }
        """
        # Extract temporal features
        features = self.temporal_features.extract(frame, sensor_data)
        
        # Add to buffer
        self.feature_buffer.add_features(features)
        
        # Compute temporal collision risk
        temporal_features = self.feature_buffer.get_temporal_features()
        temporal_collision_risk = self.temporal_risk_engine.compute_risk(
            temporal_features
        )
        
        return {
            'temporal_collision_risk': temporal_collision_risk,
            'features': features,
            'buffer_size': len(temporal_features)
        }


class MasterFusionEngine:
    """
    PRODUCTION-LOCKED Master Fusion Engine.
    
    This is the existing fusion system that MUST NOT be modified.
    Performs weighted risk fusion and outputs fused_risk_score and risk_level.
    """
    
    def __init__(self):
        # Risk level thresholds
        self.thresholds = {
            'LOW': (0.0, 0.25),
            'MEDIUM': (0.25, 0.50),
            'HIGH': (0.50, 0.75),
            'CRITICAL': (0.75, 1.0)
        }
    
    def fuse(self, **risk_scores: float) -> Dict[str, Any]:
        """
        Fuse multiple risk scores using weighted average.
        
        Args:
            **risk_scores: Keyword arguments of risk_source=risk_value pairs
                          Each risk_value should be in [0.0, 1.0]
        
        Returns:
            dict: {
                'fused_risk_score': float [0.0, 1.0],
                'risk_level': str ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')
            }
        """
        if not risk_scores:
            return {'fused_risk_score': 0.0, 'risk_level': 'LOW'}
        
        # Simple weighted average (equal weights)
        fused_risk = sum(risk_scores.values()) / len(risk_scores)
        
        # Clamp to [0, 1]
        fused_risk = max(0.0, min(1.0, fused_risk))
        
        # Determine risk level
        risk_level = self._get_risk_level(fused_risk)
        
        return {
            'fused_risk_score': fused_risk,
            'risk_level': risk_level
        }
    
    def _get_risk_level(self, fused_risk: float) -> str:
        """Map fused risk to categorical level."""
        for level, (low, high) in self.thresholds.items():
            if low <= fused_risk < high:
                return level
        return 'CRITICAL'  # Default for >= 0.75


# ============================================================================
# DOMAIN LOGIC MODULES (Independent, no direct fusion)
# ============================================================================

class HazardDetector:
    """Domain logic: Detect static and dynamic hazards."""
    
    def detect(self, frame: Any, sensor_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Detect hazards in frame.
        
        Returns:
            list of dicts: Each dict contains {type, severity, distance_m}
        """
        hazards = []
        
        # Simulate hazard detection
        if random.random() < 0.3:  # 30% chance of hazard
            hazards.append({
                'type': random.choice(['pedestrian', 'vehicle', 'debris']),
                'severity': random.randint(3, 9),
                'distance_m': random.uniform(5, 50)
            })
        
        return hazards


class BlindspotAnalyzer:
    """Domain logic: Analyze blind spot occupancy."""
    
    def analyze(self, sensor_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze blind spot status.
        
        Returns:
            dict: Blind spot occupancy and distances
        """
        return {
            'left_occupied': random.random() < 0.2,
            'right_occupied': random.random() < 0.2,
            'left_distance_m': random.uniform(1, 5),
            'right_distance_m': random.uniform(1, 5)
        }


class DriverMonitor:
    """Domain logic: Monitor driver state."""
    
    def analyze(self, driver_camera_frame: Any) -> Dict[str, Any]:
        """
        Analyze driver state.
        
        Returns:
            dict: Driver state metrics
        """
        return {
            'drowsiness': random.uniform(0, 0.5),
            'distraction': random.uniform(0, 0.4),
            'gaze_off_road': random.random() < 0.1
        }


class VehicleBehaviorAnalyzer:
    """Domain logic: Analyze vehicle behavior."""
    
    def analyze(self, vehicle_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze vehicle behavior patterns.
        
        Returns:
            dict: Behavior flags
        """
        accel = vehicle_data.get('acceleration_mps2', 0)
        speed = vehicle_data.get('speed_mps', 0)
        
        return {
            'harsh_acceleration': abs(accel) > 3.0,
            'harsh_braking': accel < -4.0,
            'excessive_speed': speed > 30.0,
            'erratic_steering': random.random() < 0.1
        }


class V2VCommEngine:
    """Domain logic: Process V2V communications."""
    
    def get_messages(self) -> Dict[str, Any]:
        """
        Retrieve V2V messages from nearby vehicles.
        
        Returns:
            dict: V2V communication data
        """
        return {
            'emergency_vehicle_nearby': random.random() < 0.05,
            'accident_ahead': random.random() < 0.1,
            'hazard_warnings': [] if random.random() < 0.8 else ['debris', 'ice']
        }