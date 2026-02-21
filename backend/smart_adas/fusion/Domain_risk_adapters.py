"""
Risk Adapters for Domain Logic Modules
Each adapter converts domain-specific outputs to normalized risk scores.

These adapters implement the Adapter pattern to decouple domain logic
from the risk fusion framework.
"""

from typing import Dict, Any, Optional
from abc import ABC, abstractmethod


class RiskAdapter(ABC):
    """
    Abstract base class for all risk adapters.
    
    Enforces consistent interface across all domain adapters.
    """
    
    @abstractmethod
    def process(self, *args, **kwargs) -> float:
        """
        Process domain-specific input and return normalized risk [0, 1].
        
        Returns:
            float: Risk score in range [0.0, 1.0]
        """
        pass
    
    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """Return adapter metadata for diagnostics."""
        pass


class HazardRiskAdapter(RiskAdapter):
    """Adapter for hazard_detector.py module."""
    
    def __init__(self, hazard_detector):
        self.hazard_detector = hazard_detector
    
    def process(self, frame: Any, sensor_data: Dict[str, Any]) -> float:
        """
        Detect hazards and convert to normalized risk.
        
        Args:
            frame: Current camera frame
            sensor_data: Sensor readings
        
        Returns:
            float: Hazard risk score [0.0, 1.0]
        """
        # Call domain logic (returns hazard detections)
        hazards = self.hazard_detector.detect(frame, sensor_data)
        
        # Convert hazard detections to risk score
        if not hazards:
            return 0.0
        
        # Aggregate hazard scores (max risk from all detected hazards)
        max_hazard_score = 0.0
        for hazard in hazards:
            severity = hazard.get('severity', 0)  # 0-10 scale
            distance = hazard.get('distance_m', 100)  # meters
            
            # Closer hazards are higher risk (inverse distance weighting)
            distance_factor = max(0.0, 1.0 - distance / 50.0)
            
            # Combine severity and proximity
            hazard_risk = (severity / 10.0) * (0.5 + 0.5 * distance_factor)
            max_hazard_score = max(max_hazard_score, hazard_risk)
        
        return min(1.0, max_hazard_score)
    
    def get_metadata(self) -> Dict[str, Any]:
        return {
            'adapter_type': 'hazard',
            'detector_name': self.hazard_detector.__class__.__name__
        }


class BlindspotRiskAdapter(RiskAdapter):
    """Adapter for blindspot_analyzer.py module."""
    
    def __init__(self, blindspot_analyzer):
        self.blindspot_analyzer = blindspot_analyzer
    
    def process(self, sensor_data: Dict[str, Any]) -> float:
        """
        Analyze blind spots and convert to risk.
        
        Args:
            sensor_data: Radar/ultrasonic sensor data
        
        Returns:
            float: Blind spot risk score [0.0, 1.0]
        """
        # Call domain logic (returns blind spot status)
        blindspot_status = self.blindspot_analyzer.analyze(sensor_data)
        
        left_occupied = blindspot_status.get('left_occupied', False)
        right_occupied = blindspot_status.get('right_occupied', False)
        left_distance = blindspot_status.get('left_distance_m', 10)
        right_distance = blindspot_status.get('right_distance_m', 10)
        
        # Calculate risk based on occupancy and proximity
        left_risk = 0.8 * (1.0 - left_distance / 5.0) if left_occupied else 0.0
        right_risk = 0.8 * (1.0 - right_distance / 5.0) if right_occupied else 0.0
        
        # Use maximum risk from either side
        return max(0.0, min(1.0, max(left_risk, right_risk)))
    
    def get_metadata(self) -> Dict[str, Any]:
        return {
            'adapter_type': 'blindspot',
            'analyzer_name': self.blindspot_analyzer.__class__.__name__
        }


class DriverMonitorRiskAdapter(RiskAdapter):
    """Adapter for driver_monitor.py module."""
    
    def __init__(self, driver_monitor):
        self.driver_monitor = driver_monitor
    
    def process(self, driver_camera_frame: Any) -> float:
        """
        Monitor driver state and convert to risk.
        
        Args:
            driver_camera_frame: Frame from driver-facing camera
        
        Returns:
            float: Driver-related risk score [0.0, 1.0]
        """
        # Call domain logic (returns driver state metrics)
        driver_state = self.driver_monitor.analyze(driver_camera_frame)
        
        drowsiness_level = driver_state.get('drowsiness', 0.0)  # 0-1
        distraction_level = driver_state.get('distraction', 0.0)  # 0-1
        gaze_off_road = driver_state.get('gaze_off_road', False)
        
        # Combine driver impairment factors
        base_risk = max(drowsiness_level, distraction_level)
        
        # Amplify risk if gaze is off road
        if gaze_off_road:
            base_risk = min(1.0, base_risk * 1.5)
        
        return base_risk
    
    def get_metadata(self) -> Dict[str, Any]:
        return {
            'adapter_type': 'driver_monitor',
            'monitor_name': self.driver_monitor.__class__.__name__
        }


class VehicleBehaviorRiskAdapter(RiskAdapter):
    """Adapter for vehicle_behavior_analyzer.py module."""
    
    def __init__(self, vehicle_behavior_analyzer):
        self.vehicle_analyzer = vehicle_behavior_analyzer
    
    def process(self, vehicle_data: Dict[str, Any]) -> float:
        """
        Analyze vehicle behavior and convert to risk.
        
        Args:
            vehicle_data: CAN bus data (speed, acceleration, steering, etc.)
        
        Returns:
            float: Vehicle behavior risk score [0.0, 1.0]
        """
        # Call domain logic (returns behavior metrics)
        behavior = self.vehicle_analyzer.analyze(vehicle_data)
        
        harsh_acceleration = behavior.get('harsh_acceleration', False)
        harsh_braking = behavior.get('harsh_braking', False)
        excessive_speed = behavior.get('excessive_speed', False)
        erratic_steering = behavior.get('erratic_steering', False)
        
        # Count risky behaviors
        risk_count = sum([
            harsh_acceleration,
            harsh_braking,
            excessive_speed,
            erratic_steering
        ])
        
        # Convert to normalized risk (0-4 behaviors → 0.0-1.0 risk)
        return min(1.0, risk_count / 4.0 * 0.8)  # Cap at 0.8 for behavior alone
    
    def get_metadata(self) -> Dict[str, Any]:
        return {
            'adapter_type': 'vehicle_behavior',
            'analyzer_name': self.vehicle_analyzer.__class__.__name__
        }


class V2VRiskAdapter(RiskAdapter):
    """Adapter for v2v_comm_engine.py module."""
    
    def __init__(self, v2v_comm_engine):
        self.v2v_engine = v2v_comm_engine
    
    def process(self) -> float:
        """
        Process V2V communications and convert to risk.
        
        Returns:
            float: V2V-based risk score [0.0, 1.0]
        """
        # Call domain logic (returns V2V messages from nearby vehicles)
        v2v_data = self.v2v_engine.get_messages()
        
        if not v2v_data:
            return 0.0
        
        # Check for emergency broadcasts
        emergency_nearby = v2v_data.get('emergency_vehicle_nearby', False)
        accident_ahead = v2v_data.get('accident_ahead', False)
        hazard_warnings = v2v_data.get('hazard_warnings', [])
        
        # Aggregate V2V warnings
        risk = 0.0
        if emergency_nearby:
            risk = max(risk, 0.6)
        if accident_ahead:
            risk = max(risk, 0.7)
        if hazard_warnings:
            risk = max(risk, 0.5 + 0.1 * min(len(hazard_warnings), 5))
        
        return min(1.0, risk)
    
    def get_metadata(self) -> Dict[str, Any]:
        return {
            'adapter_type': 'v2v',
            'engine_name': self.v2v_engine.__class__.__name__
        }