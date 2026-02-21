"""
driver_state_engine.py

Production-grade module for deterministic driver state assessment.
Consumes output from DriverFeatures and applies rule-based logic to classify
driver states into discrete categories: ALERT, DROWSY, DISTRACTED, INATTENTIVE, CRITICAL.

Author: Driver Monitoring System
Version: 1.0.0
"""

from typing import Dict, List, Any, Optional
from enum import Enum
import json


class DriverState(str, Enum):
    """Enumeration of possible driver states."""
    ALERT = "ALERT"
    DROWSY = "DROWSY"
    DISTRACTED = "DISTRACTED"
    INATTENTIVE = "INATTENTIVE"
    CRITICAL = "CRITICAL"


class DriverStateEngine:
    """
    Rule-based engine for assessing driver state from extracted features.
    
    Uses interpretable, deterministic rules to classify driver behavior
    into discrete safety states without machine learning or randomness.
    """
    
    # Thresholds for state detection
    DROWSY_EYE_CLOSURE_THRESHOLD = 0.6
    DISTRACTED_GAZE_TIME_THRESHOLD = 2.0  # seconds
    DISTRACTED_HEAD_YAW_THRESHOLD = 30.0  # degrees
    
    def __init__(self, 
                 drowsy_threshold: float = DROWSY_EYE_CLOSURE_THRESHOLD,
                 gaze_time_threshold: float = DISTRACTED_GAZE_TIME_THRESHOLD,
                 head_yaw_threshold: float = DISTRACTED_HEAD_YAW_THRESHOLD):
        """
        Initialize the DriverStateEngine with configurable thresholds.
        
        Args:
            drowsy_threshold: Eye closure ratio threshold for drowsiness (0-1)
            gaze_time_threshold: Time off-road threshold for distraction (seconds)
            head_yaw_threshold: Head yaw angle threshold for distraction (degrees)
            
        Raises:
            ValueError: If thresholds are out of valid ranges
        """
        if not 0 <= drowsy_threshold <= 1:
            raise ValueError("drowsy_threshold must be between 0 and 1")
        if gaze_time_threshold < 0:
            raise ValueError("gaze_time_threshold must be non-negative")
        if head_yaw_threshold < 0:
            raise ValueError("head_yaw_threshold must be non-negative")
        
        self.drowsy_threshold = drowsy_threshold
        self.gaze_time_threshold = gaze_time_threshold
        self.head_yaw_threshold = head_yaw_threshold
    
    def _validate_features(self, driver_features: Dict[str, Any]) -> None:
        """
        Validate input driver features dictionary.
        
        Args:
            driver_features: Dictionary containing driver feature measurements
            
        Raises:
            TypeError: If input is not a dictionary
            ValueError: If required features are missing or invalid
        """
        if not isinstance(driver_features, dict):
            raise TypeError("driver_features must be a dictionary")
        
        required_fields = ['eye_closure_ratio', 'gaze_off_road_time', 
                          'head_yaw', 'hands_on_wheel']
        
        for field in required_fields:
            if field not in driver_features:
                raise ValueError(f"Missing required field: {field}")
        
        # Type and range validation
        ecr = driver_features['eye_closure_ratio']
        if not isinstance(ecr, (int, float)) or not 0 <= ecr <= 1:
            raise ValueError("eye_closure_ratio must be a number between 0 and 1")
        
        gaze = driver_features['gaze_off_road_time']
        if not isinstance(gaze, (int, float)) or gaze < 0:
            raise ValueError("gaze_off_road_time must be a non-negative number")
        
        yaw = driver_features['head_yaw']
        if not isinstance(yaw, (int, float)):
            raise ValueError("head_yaw must be a number")
        
        hands = driver_features['hands_on_wheel']
        if not isinstance(hands, bool):
            raise ValueError("hands_on_wheel must be a boolean")
    
    def _check_drowsy(self, eye_closure_ratio: float) -> bool:
        """Check if driver is drowsy based on eye closure."""
        return eye_closure_ratio > self.drowsy_threshold
    
    def _check_distracted(self, gaze_off_road_time: float, head_yaw: float) -> bool:
        """Check if driver is distracted based on gaze and head position."""
        gaze_distracted = gaze_off_road_time > self.gaze_time_threshold
        head_distracted = abs(head_yaw) > self.head_yaw_threshold
        return gaze_distracted or head_distracted
    
    def _check_inattentive(self, hands_on_wheel: bool) -> bool:
        """Check if driver is inattentive based on hand position."""
        return not hands_on_wheel
    
    def _determine_state(self, 
                        is_drowsy: bool,
                        is_distracted: bool,
                        is_inattentive: bool) -> DriverState:
        """
        Determine the driver state based on individual condition flags.
        
        Priority order:
        1. CRITICAL (drowsy AND distracted)
        2. DROWSY
        3. DISTRACTED
        4. INATTENTIVE
        5. ALERT
        
        Args:
            is_drowsy: Whether drowsiness is detected
            is_distracted: Whether distraction is detected
            is_inattentive: Whether inattentiveness is detected
            
        Returns:
            DriverState enum value
        """
        # Critical takes highest priority
        if is_drowsy and is_distracted:
            return DriverState.CRITICAL
        
        # Individual unsafe states
        if is_drowsy:
            return DriverState.DROWSY
        
        if is_distracted:
            return DriverState.DISTRACTED
        
        if is_inattentive:
            return DriverState.INATTENTIVE
        
        # Default safe state
        return DriverState.ALERT
    
    def _calculate_confidence(self,
                             driver_features: Dict[str, Any],
                             is_drowsy: bool,
                             is_distracted: bool,
                             is_inattentive: bool) -> float:
        """
        Calculate confidence score based on how far features exceed thresholds.
        
        Higher confidence when features strongly exceed thresholds.
        Confidence ranges from 0.5 (at threshold) to 1.0 (far beyond threshold).
        For ALERT state, confidence is based on margin from thresholds.
        
        Args:
            driver_features: Raw feature measurements
            is_drowsy: Drowsiness detection flag
            is_distracted: Distraction detection flag
            is_inattentive: Inattentiveness detection flag
            
        Returns:
            Confidence score between 0 and 1
        """
        ecr = driver_features['eye_closure_ratio']
        gaze = driver_features['gaze_off_road_time']
        yaw = abs(driver_features['head_yaw'])
        
        # If any unsafe condition is triggered
        if is_drowsy or is_distracted or is_inattentive:
            confidence_scores = []
            
            if is_drowsy:
                # How much above threshold (normalized)
                excess = (ecr - self.drowsy_threshold) / (1.0 - self.drowsy_threshold)
                confidence_scores.append(0.5 + 0.5 * min(excess, 1.0))
            
            if is_distracted:
                if gaze > self.gaze_time_threshold:
                    excess = min((gaze - self.gaze_time_threshold) / self.gaze_time_threshold, 1.0)
                    confidence_scores.append(0.5 + 0.5 * excess)
                
                if yaw > self.head_yaw_threshold:
                    excess = min((yaw - self.head_yaw_threshold) / self.head_yaw_threshold, 1.0)
                    confidence_scores.append(0.5 + 0.5 * excess)
            
            if is_inattentive and not confidence_scores:
                # Binary feature, fixed confidence
                confidence_scores.append(0.9)
            
            return max(confidence_scores) if confidence_scores else 0.9
        
        # ALERT state - confidence based on margin from thresholds
        margins = [
            1.0 - (ecr / self.drowsy_threshold) if ecr < self.drowsy_threshold else 0,
            1.0 - (gaze / self.gaze_time_threshold) if gaze < self.gaze_time_threshold else 0,
            1.0 - (yaw / self.head_yaw_threshold) if yaw < self.head_yaw_threshold else 0
        ]
        
        avg_margin = sum(margins) / len(margins)
        return 0.7 + 0.3 * avg_margin  # ALERT confidence: 0.7 to 1.0
    
    def _generate_reasons(self,
                         driver_features: Dict[str, Any],
                         is_drowsy: bool,
                         is_distracted: bool,
                         is_inattentive: bool) -> List[str]:
        """
        Generate human-readable reasons for the assessed state.
        
        Args:
            driver_features: Raw feature measurements
            is_drowsy: Drowsiness detection flag
            is_distracted: Distraction detection flag
            is_inattentive: Inattentiveness detection flag
            
        Returns:
            List of reason strings
        """
        reasons = []
        
        ecr = driver_features['eye_closure_ratio']
        gaze = driver_features['gaze_off_road_time']
        yaw = driver_features['head_yaw']
        
        if is_drowsy:
            reasons.append(
                f"Eye closure ratio ({ecr:.2f}) exceeds threshold ({self.drowsy_threshold})"
            )
        
        if is_distracted:
            if gaze > self.gaze_time_threshold:
                reasons.append(
                    f"Gaze off road time ({gaze:.2f}s) exceeds threshold ({self.gaze_time_threshold}s)"
                )
            if abs(yaw) > self.head_yaw_threshold:
                reasons.append(
                    f"Head yaw angle ({yaw:.1f}°) exceeds threshold (±{self.head_yaw_threshold}°)"
                )
        
        if is_inattentive:
            reasons.append("Hands not detected on steering wheel")
        
        if not reasons:
            reasons.append("All safety parameters within normal ranges")
        
        return reasons
    
    def assess(self, driver_features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Assess driver state from input features using rule-based logic.
        
        Args:
            driver_features: Dictionary containing:
                - eye_closure_ratio (float): 0-1, proportion of time eyes closed
                - gaze_off_road_time (float): seconds looking away from road
                - head_yaw (float): head rotation angle in degrees
                - hands_on_wheel (bool): whether hands are on steering wheel
                
        Returns:
            Dictionary containing:
                - driver_state (str): One of ALERT, DROWSY, DISTRACTED, INATTENTIVE, CRITICAL
                - confidence (float): Confidence score 0-1
                - reasons (list[str]): Human-readable explanations
                
        Raises:
            TypeError: If input is not a dictionary
            ValueError: If required features are missing or invalid
            
        Example:
            >>> engine = DriverStateEngine()
            >>> features = {
            ...     'eye_closure_ratio': 0.7,
            ...     'gaze_off_road_time': 1.5,
            ...     'head_yaw': 15.0,
            ...     'hands_on_wheel': True
            ... }
            >>> result = engine.assess(features)
            >>> print(result['driver_state'])
            'DROWSY'
        """
        # Validate input
        self._validate_features(driver_features)
        
        # Extract features
        eye_closure = driver_features['eye_closure_ratio']
        gaze_time = driver_features['gaze_off_road_time']
        head_yaw = driver_features['head_yaw']
        hands_on = driver_features['hands_on_wheel']
        
        # Apply rules
        is_drowsy = self._check_drowsy(eye_closure)
        is_distracted = self._check_distracted(gaze_time, head_yaw)
        is_inattentive = self._check_inattentive(hands_on)
        
        # Determine state
        state = self._determine_state(is_drowsy, is_distracted, is_inattentive)
        
        # Calculate confidence
        confidence = self._calculate_confidence(
            driver_features, is_drowsy, is_distracted, is_inattentive
        )
        
        # Generate reasons
        reasons = self._generate_reasons(
            driver_features, is_drowsy, is_distracted, is_inattentive
        )
        
        return {
            "driver_state": state.value,
            "confidence": round(confidence, 3),
            "reasons": reasons
        }
    
    def to_json(self, result: Dict[str, Any]) -> str:
        """
        Convert assessment result to JSON string.
        
        Args:
            result: Dictionary from assess() method
            
        Returns:
            JSON-formatted string
        """
        return json.dumps(result, indent=2)


def demo():
    """Demonstrate DriverStateEngine with various scenarios."""
    
    print("=" * 70)
    print("DRIVER STATE ENGINE - DEMONSTRATION")
    print("=" * 70)
    
    engine = DriverStateEngine()
    
    # Test scenarios
    scenarios = [
        {
            "name": "Alert Driver",
            "features": {
                "eye_closure_ratio": 0.2,
                "gaze_off_road_time": 0.5,
                "head_yaw": 5.0,
                "hands_on_wheel": True
            }
        },
        {
            "name": "Drowsy Driver",
            "features": {
                "eye_closure_ratio": 0.75,
                "gaze_off_road_time": 0.8,
                "head_yaw": 10.0,
                "hands_on_wheel": True
            }
        },
        {
            "name": "Distracted Driver (Looking Away)",
            "features": {
                "eye_closure_ratio": 0.3,
                "gaze_off_road_time": 3.5,
                "head_yaw": 12.0,
                "hands_on_wheel": True
            }
        },
        {
            "name": "Distracted Driver (Head Turned)",
            "features": {
                "eye_closure_ratio": 0.25,
                "gaze_off_road_time": 1.0,
                "head_yaw": 45.0,
                "hands_on_wheel": True
            }
        },
        {
            "name": "Inattentive Driver",
            "features": {
                "eye_closure_ratio": 0.4,
                "gaze_off_road_time": 1.2,
                "head_yaw": 8.0,
                "hands_on_wheel": False
            }
        },
        {
            "name": "CRITICAL - Drowsy AND Distracted",
            "features": {
                "eye_closure_ratio": 0.8,
                "gaze_off_road_time": 4.0,
                "head_yaw": 35.0,
                "hands_on_wheel": True
            }
        }
    ]
    
    for i, scenario in enumerate(scenarios, 1):
        print(f"\nScenario {i}: {scenario['name']}")
        print("-" * 70)
        print(f"Input Features:")
        for key, value in scenario['features'].items():
            print(f"  {key}: {value}")
        
        result = engine.assess(scenario['features'])
        
        print(f"\nAssessment Result:")
        print(f"  State: {result['driver_state']}")
        print(f"  Confidence: {result['confidence']:.3f}")
        print(f"  Reasons:")
        for reason in result['reasons']:
            print(f"    - {reason}")
    
    print("\n" + "=" * 70)
    print("JSON Serialization Example:")
    print("=" * 70)
    
    sample_features = {
        "eye_closure_ratio": 0.65,
        "gaze_off_road_time": 2.5,
        "head_yaw": 20.0,
        "hands_on_wheel": True
    }
    
    result = engine.assess(sample_features)
    print(engine.to_json(result))
    
    print("\n" + "=" * 70)
    print("Validation Error Handling:")
    print("=" * 70)
    
    invalid_cases = [
        ("Missing field", {"eye_closure_ratio": 0.5}),
        ("Invalid type", {"eye_closure_ratio": "high", "gaze_off_road_time": 1.0, 
                         "head_yaw": 10.0, "hands_on_wheel": True}),
        ("Out of range", {"eye_closure_ratio": 1.5, "gaze_off_road_time": 1.0,
                         "head_yaw": 10.0, "hands_on_wheel": True})
    ]
    
    for error_type, invalid_features in invalid_cases:
        try:
            engine.assess(invalid_features)
            print(f"❌ {error_type}: Should have raised an error!")
        except (ValueError, TypeError) as e:
            print(f"✓ {error_type}: Caught - {str(e)}")


if __name__ == "__main__":
    demo()