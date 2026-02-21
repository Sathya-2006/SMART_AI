"""
smart_adas/v2v/lane_overtake_validator.py

Production-ready lane overtake validation module for Level-2 camera-only ADAS.
This module provides deterministic, rule-based validation of overtaking maneuvers
based on lane information and detected vehicles.

Author: ADAS Engineering Team
Version: 1.0.0
"""

from typing import List, Dict, Any, Optional


class LaneOvertakeValidator:
    """
    Validates overtaking maneuvers based on lane state and vehicle detections.
    
    This validator implements deterministic, rule-based logic to assess the safety
    of overtaking maneuvers. It considers lane position, oncoming traffic, and
    the number of vehicles involved to compute a risk score.
    
    The validator is designed for integration with infotainment systems and
    produces JSON-serializable outputs with full explainability.
    
    Attributes:
        LANE_CONFIDENCE_THRESHOLD (float): Minimum lane confidence to trigger validation
        RISK_CROSSED_LANE (float): Risk penalty for crossing lane markings
        RISK_ONCOMING_OCCUPIED (float): Risk penalty for occupied oncoming lane
        RISK_MULTIPLE_VEHICLES (float): Risk penalty for multiple vehicles during overtake
        RISK_SAFE_THRESHOLD (float): Upper bound for SAFE status
        RISK_CAUTION_THRESHOLD (float): Upper bound for CAUTION status
    """
    
    # Configuration constants
    LANE_CONFIDENCE_THRESHOLD: float = 0.6
    RISK_CROSSED_LANE: float = 0.4
    RISK_ONCOMING_OCCUPIED: float = 0.4
    RISK_MULTIPLE_VEHICLES: float = 0.2
    RISK_SAFE_THRESHOLD: float = 0.4
    RISK_CAUTION_THRESHOLD: float = 0.7
    MAX_RISK: float = 1.0
    
    # Valid vehicle classes
    VALID_VEHICLE_CLASSES = {"car", "bus", "truck", "bike"}
    
    # Valid lane positions
    VALID_LANE_POSITIONS = {"LEFT", "CENTER", "RIGHT"}
    
    def __init__(self) -> None:
        """
        Initialize the LaneOvertakeValidator.
        
        No configuration parameters are required as the validator uses
        fixed rule-based thresholds for deterministic behavior.
        """
        pass
    
    def validate(
        self,
        detections: List[Dict[str, Any]],
        lane_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate overtaking maneuver safety based on detections and lane state.
        
        This method implements the core validation logic using deterministic rules:
        1. If lane_confidence < 0.6 → return zero risk
        2. If crossed_lane is True → add 0.4 risk
        3. If oncoming_lane_free is False → add 0.4 risk
        4. If more than one vehicle detected → add 0.2 risk
        5. Risk is capped at 1.0
        
        Args:
            detections: List of detected vehicle dictionaries. Each detection must contain:
                - class (str): Vehicle class (car, bus, truck, bike)
                - bbox (list/tuple): Bounding box coordinates
                - confidence (float): Detection confidence score
                - track_id (int/str): Unique tracking identifier
            lane_state: Dictionary containing lane information:
                - ego_lane (str): Current lane position (LEFT, CENTER, RIGHT)
                - crossed_lane (bool): Whether ego vehicle crossed lane markings
                - oncoming_lane_free (bool): Whether oncoming lane is clear
                - lane_confidence (float): Lane detection confidence (0.0-1.0)
        
        Returns:
            Dictionary containing:
                - lane_overtake_risk (float): Computed risk score (0.0-1.0)
                - reasons (List[str]): List of factors contributing to the risk
                - confidence (float): Lane detection confidence
                - status (str): Safety status (SAFE, CAUTION, UNSAFE)
        
        Raises:
            ValueError: If required fields are missing or invalid
            TypeError: If input types are incorrect
        """
        # Validate inputs
        self._validate_inputs(detections, lane_state)
        
        # Extract lane state fields with defaults
        lane_confidence = self._extract_lane_confidence(lane_state)
        crossed_lane = self._extract_crossed_lane(lane_state)
        oncoming_lane_free = self._extract_oncoming_lane_free(lane_state)
        ego_lane = self._extract_ego_lane(lane_state)
        
        # Initialize risk and reasons
        risk: float = 0.0
        reasons: List[str] = []
        
        # Rule 1: If lane confidence is too low, return zero risk (no alert)
        if lane_confidence < self.LANE_CONFIDENCE_THRESHOLD:
            return {
                "lane_overtake_risk": 0.0,
                "reasons": ["Lane confidence below threshold - validation bypassed"],
                "confidence": lane_confidence,
                "status": "SAFE"
            }
        
        # Rule 2: Crossed lane penalty
        if crossed_lane:
            risk += self.RISK_CROSSED_LANE
            reasons.append("Ego vehicle crossed lane markings")
        
        # Rule 3: Oncoming lane occupied penalty
        if not oncoming_lane_free:
            risk += self.RISK_ONCOMING_OCCUPIED
            reasons.append("Oncoming lane is occupied")
        
        # Rule 4: Multiple vehicles penalty
        valid_detections = self._filter_valid_detections(detections)
        if len(valid_detections) > 1:
            risk += self.RISK_MULTIPLE_VEHICLES
            reasons.append(f"Multiple vehicles detected during overtake ({len(valid_detections)} vehicles)")
        
        # Rule 5: Cap risk at maximum
        risk = min(risk, self.MAX_RISK)
        
        # Add baseline reason if no risk factors
        if not reasons:
            reasons.append("No risk factors detected")
        
        # Determine status
        status = self._determine_status(risk)
        
        return {
            "lane_overtake_risk": round(risk, 2),
            "reasons": reasons,
            "confidence": round(lane_confidence, 2),
            "status": status
        }
    
    def _validate_inputs(
        self,
        detections: List[Dict[str, Any]],
        lane_state: Dict[str, Any]
    ) -> None:
        """
        Validate input parameters for correctness and completeness.
        
        Args:
            detections: List of detection dictionaries
            lane_state: Lane state dictionary
        
        Raises:
            TypeError: If inputs have incorrect types
            ValueError: If required fields are missing or invalid
        """
        # Check detections type
        if not isinstance(detections, list):
            raise TypeError(f"detections must be a list, got {type(detections).__name__}")
        
        # Check lane_state type
        if not isinstance(lane_state, dict):
            raise TypeError(f"lane_state must be a dict, got {type(lane_state).__name__}")
        
        # Validate required lane_state fields
        required_fields = {"ego_lane", "crossed_lane", "oncoming_lane_free", "lane_confidence"}
        missing_fields = required_fields - set(lane_state.keys())
        if missing_fields:
            raise ValueError(f"lane_state missing required fields: {missing_fields}")
        
        # Validate each detection
        for idx, detection in enumerate(detections):
            if not isinstance(detection, dict):
                raise TypeError(f"Detection at index {idx} must be a dict")
            
            required_det_fields = {"class", "bbox", "confidence", "track_id"}
            missing_det_fields = required_det_fields - set(detection.keys())
            if missing_det_fields:
                raise ValueError(
                    f"Detection at index {idx} missing required fields: {missing_det_fields}"
                )
    
    def _extract_lane_confidence(self, lane_state: Dict[str, Any]) -> float:
        """
        Extract and validate lane_confidence from lane_state.
        
        Args:
            lane_state: Lane state dictionary
        
        Returns:
            Lane confidence value clamped to [0.0, 1.0]
        
        Raises:
            TypeError: If lane_confidence is not numeric
        """
        confidence = lane_state["lane_confidence"]
        
        if not isinstance(confidence, (int, float)):
            raise TypeError(
                f"lane_confidence must be numeric, got {type(confidence).__name__}"
            )
        
        # Clamp to valid range
        return max(0.0, min(1.0, float(confidence)))
    
    def _extract_crossed_lane(self, lane_state: Dict[str, Any]) -> bool:
        """
        Extract and validate crossed_lane from lane_state.
        
        Args:
            lane_state: Lane state dictionary
        
        Returns:
            Boolean indicating if lane was crossed
        
        Raises:
            TypeError: If crossed_lane is not boolean
        """
        crossed = lane_state["crossed_lane"]
        
        if not isinstance(crossed, bool):
            raise TypeError(
                f"crossed_lane must be bool, got {type(crossed).__name__}"
            )
        
        return crossed
    
    def _extract_oncoming_lane_free(self, lane_state: Dict[str, Any]) -> bool:
        """
        Extract and validate oncoming_lane_free from lane_state.
        
        Args:
            lane_state: Lane state dictionary
        
        Returns:
            Boolean indicating if oncoming lane is free
        
        Raises:
            TypeError: If oncoming_lane_free is not boolean
        """
        free = lane_state["oncoming_lane_free"]
        
        if not isinstance(free, bool):
            raise TypeError(
                f"oncoming_lane_free must be bool, got {type(free).__name__}"
            )
        
        return free
    
    def _extract_ego_lane(self, lane_state: Dict[str, Any]) -> str:
        """
        Extract and validate ego_lane from lane_state.
        
        Args:
            lane_state: Lane state dictionary
        
        Returns:
            Validated ego lane position
        
        Raises:
            ValueError: If ego_lane is not a valid position
        """
        ego_lane = lane_state["ego_lane"]
        
        if ego_lane not in self.VALID_LANE_POSITIONS:
            raise ValueError(
                f"ego_lane must be one of {self.VALID_LANE_POSITIONS}, got '{ego_lane}'"
            )
        
        return ego_lane
    
    def _filter_valid_detections(self, detections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter detections to only include valid vehicle classes.
        
        Args:
            detections: List of all detections
        
        Returns:
            List of detections with valid vehicle classes
        """
        valid_detections = []
        
        for detection in detections:
            vehicle_class = detection.get("class", "")
            
            # Only count valid vehicle classes
            if vehicle_class in self.VALID_VEHICLE_CLASSES:
                valid_detections.append(detection)
        
        return valid_detections
    
    def _determine_status(self, risk: float) -> str:
        """
        Determine safety status based on risk score.
        
        Args:
            risk: Computed risk score (0.0-1.0)
        
        Returns:
            Safety status string (SAFE, CAUTION, UNSAFE)
        """
        if risk < self.RISK_SAFE_THRESHOLD:
            return "SAFE"
        elif risk < self.RISK_CAUTION_THRESHOLD:
            return "CAUTION"
        else:
            return "UNSAFE"


# Module-level convenience function for standalone usage
def validate_overtake(
    detections: List[Dict[str, Any]],
    lane_state: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Convenience function to validate overtake maneuver without instantiating class.
    
    Args:
        detections: List of detected vehicles
        lane_state: Lane state information
    
    Returns:
        Validation result dictionary
    """
    validator = LaneOvertakeValidator()
    return validator.validate(detections, lane_state)