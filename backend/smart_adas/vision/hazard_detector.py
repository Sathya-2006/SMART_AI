"""
hazard_detector.py

Production-grade hazard detection module for camera-only ADAS systems.
Processes YOLO detection outputs to identify and assess road hazards with
severity estimation based on spatial positioning in the camera frame.

Designed for OEM integration with explainable, deterministic logic.

Author: ADAS Computer Vision Engineering
Version: 1.0.1
License: Production Use
"""

from typing import List, Dict, Any, Optional, Tuple
from enum import Enum
import json


class HazardType(str, Enum):
    """Enumeration of detectable road hazards."""
    POTHOLE = "POTHOLE"
    ANIMAL = "ANIMAL"
    DEBRIS = "DEBRIS"
    FALLEN_TREE = "FALLEN_TREE"
    CONSTRUCTION_CONE = "CONSTRUCTION_CONE"
    UNKNOWN = "UNKNOWN"


class SeverityLevel(str, Enum):
    """Hazard severity levels based on spatial proximity."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class HazardDetector:
    """
    Camera-based hazard detection system using YOLO outputs.
    
    Processes object detection results to identify road hazards and estimates
    severity based on bounding box position in the camera frame. Uses vertical
    position as a proxy for distance (closer objects appear lower in frame).
    
    Attributes:
        frame_height (int): Height of the camera frame in pixels
        frame_width (int): Width of the camera frame in pixels
        confidence_threshold (float): Minimum confidence for valid detections
        high_severity_threshold (float): Frame height ratio for HIGH severity
        medium_severity_threshold (float): Frame height ratio for MEDIUM severity
    """
    
    # Default thresholds
    DEFAULT_CONFIDENCE_THRESHOLD = 0.5
    DEFAULT_HIGH_SEVERITY_THRESHOLD = 0.75
    DEFAULT_MEDIUM_SEVERITY_THRESHOLD = 0.50
    
    # Mapping from YOLO labels to hazard types
    HAZARD_LABEL_MAP = {
        'pothole': HazardType.POTHOLE,
        'animal': HazardType.ANIMAL,
        'debris': HazardType.DEBRIS,
        'fallen_tree': HazardType.FALLEN_TREE,
        'fallen tree': HazardType.FALLEN_TREE,
        'tree': HazardType.FALLEN_TREE,
        'construction_cone': HazardType.CONSTRUCTION_CONE,
        'construction cone': HazardType.CONSTRUCTION_CONE,
        'cone': HazardType.CONSTRUCTION_CONE,
        'traffic_cone': HazardType.CONSTRUCTION_CONE,
        'traffic cone': HazardType.CONSTRUCTION_CONE,
    }
    
    def __init__(self,
                 frame_height: int = 720,
                 frame_width: int = 1280,
                 confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
                 high_severity_threshold: float = DEFAULT_HIGH_SEVERITY_THRESHOLD,
                 medium_severity_threshold: float = DEFAULT_MEDIUM_SEVERITY_THRESHOLD):
        """
        Initialize the HazardDetector with camera frame specifications.
        
        Args:
            frame_height: Camera frame height in pixels
            frame_width: Camera frame width in pixels
            confidence_threshold: Minimum confidence score (0-1) for valid detections
            high_severity_threshold: Bbox bottom > this fraction triggers HIGH severity
            medium_severity_threshold: Bbox bottom > this fraction triggers MEDIUM severity
            
        Raises:
            ValueError: If parameters are out of valid ranges
        """
        # Validate frame dimensions
        if frame_height <= 0 or frame_width <= 0:
            raise ValueError("Frame dimensions must be positive integers")
        
        # Validate thresholds
        if not 0 <= confidence_threshold <= 1:
            raise ValueError("confidence_threshold must be between 0 and 1")
        
        if not 0 <= high_severity_threshold <= 1:
            raise ValueError("high_severity_threshold must be between 0 and 1")
        
        if not 0 <= medium_severity_threshold <= 1:
            raise ValueError("medium_severity_threshold must be between 0 and 1")
        
        if medium_severity_threshold >= high_severity_threshold:
            raise ValueError(
                "medium_severity_threshold must be less than high_severity_threshold"
            )

        # ✅ FIX: Removed erroneous self.hazard_detector = HazardDetector(...)
        # which caused infinite recursion on instantiation.
        self.frame_height = frame_height
        self.frame_width = frame_width
        self.confidence_threshold = confidence_threshold
        self.high_severity_threshold = high_severity_threshold
        self.medium_severity_threshold = medium_severity_threshold
    
    def _normalize_label(self, label: str) -> str:
        """
        Normalize YOLO label string for consistent matching.
        
        Args:
            label: Raw YOLO class label
            
        Returns:
            Normalized lowercase label with stripped whitespace
        """
        if not isinstance(label, str):
            return ""
        return label.lower().strip().replace('_', ' ')
    
    def _map_label_to_hazard(self, label: str) -> HazardType:
        """
        Map YOLO detection label to hazard type.
        
        Args:
            label: YOLO class label
            
        Returns:
            Corresponding HazardType enum value
        """
        normalized = self._normalize_label(label)
        
        # Direct lookup in mapping
        if normalized in self.HAZARD_LABEL_MAP:
            return self.HAZARD_LABEL_MAP[normalized]
        
        # Fuzzy matching for robustness
        for key, hazard_type in self.HAZARD_LABEL_MAP.items():
            if key in normalized or normalized in key:
                return hazard_type
        
        return HazardType.UNKNOWN
    
    def _validate_bbox(self, bbox: List[float]) -> bool:
        """
        Validate bounding box format and values.
        
        Args:
            bbox: Bounding box as [x1, y1, x2, y2]
            
        Returns:
            True if bbox is valid, False otherwise
        """
        if not isinstance(bbox, (list, tuple)):
            return False
        
        if len(bbox) != 4:
            return False
        
        try:
            x1, y1, x2, y2 = bbox
            
            # Check all coordinates are numeric
            if not all(isinstance(coord, (int, float)) for coord in bbox):
                return False
            
            # Check geometric validity
            if x1 >= x2 or y1 >= y2:
                return False
            
            # Check coordinates are within frame bounds
            if x1 < 0 or y1 < 0:
                return False
            
            if x2 > self.frame_width or y2 > self.frame_height:
                return False
            
            return True
            
        except (TypeError, ValueError):
            return False
    
    def _calculate_severity(self, bbox: List[float]) -> SeverityLevel:
        """
        Estimate hazard severity based on vertical position in frame.
        
        Uses the principle that objects closer to the vehicle appear lower
        in the camera frame (higher y-coordinate). This provides a proxy
        for distance without requiring depth sensors.
        
        Severity Rules:
        - HIGH:   Bottom of bbox > 75% of frame height (very close)
        - MEDIUM: Bottom of bbox > 50% of frame height (moderately close)
        - LOW:    Bottom of bbox <= 50% of frame height (far)
        
        Args:
            bbox: Bounding box as [x1, y1, x2, y2]
            
        Returns:
            SeverityLevel enum value
        """
        x1, y1, x2, y2 = bbox
        
        # Use bottom of bounding box (y2) as proximity indicator
        bottom_position_ratio = y2 / self.frame_height
        
        if bottom_position_ratio > self.high_severity_threshold:
            return SeverityLevel.HIGH
        elif bottom_position_ratio > self.medium_severity_threshold:
            return SeverityLevel.MEDIUM
        else:
            return SeverityLevel.LOW
    
    def _validate_detection(self, detection: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Validate a single YOLO detection dictionary.
        
        Args:
            detection: Dictionary containing YOLO detection data
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not isinstance(detection, dict):
            return False, "Detection must be a dictionary"
        
        # Check required fields
        required_fields = ['label', 'confidence', 'bbox']
        for field in required_fields:
            if field not in detection:
                return False, f"Missing required field: {field}"
        
        # Validate label
        if not isinstance(detection['label'], str):
            return False, "Label must be a string"
        
        # Validate confidence
        confidence = detection['confidence']
        if not isinstance(confidence, (int, float)):
            return False, "Confidence must be a number"
        
        if not 0 <= confidence <= 1:
            return False, "Confidence must be between 0 and 1"
        
        # Validate bbox
        if not self._validate_bbox(detection['bbox']):
            return False, "Invalid bounding box format or values"
        
        return True, ""
    
    def detect_hazards(self, 
                      detections: List[Dict[str, Any]],
                      filter_unknown: bool = True) -> List[Dict[str, Any]]:
        """
        Process YOLO detections to identify and assess road hazards.
        
        Args:
            detections: List of YOLO detection dictionaries, each containing:
                - label (str): Object class name
                - confidence (float): Detection confidence score (0-1)
                - bbox (list): Bounding box [x1, y1, x2, y2]
            filter_unknown: If True, exclude detections with UNKNOWN hazard type
            
        Returns:
            List of hazard dictionaries, each containing:
                - type (str): Hazard type (POTHOLE, ANIMAL, etc.)
                - severity (str): Severity level (LOW, MEDIUM, HIGH)
                - confidence (float): Detection confidence
                - bbox (list): Bounding box coordinates
                - metadata (dict): Additional information
                
        Raises:
            TypeError: If detections is not a list
            
        Example:
            >>> detector = HazardDetector(frame_height=720, frame_width=1280)
            >>> yolo_output = [{"label": "pothole", "confidence": 0.87, "bbox": [450, 600, 550, 680]}]
            >>> hazards = detector.detect_hazards(yolo_output)
            >>> print(hazards[0]['type'], hazards[0]['severity'])
            POTHOLE HIGH
        """
        if not isinstance(detections, list):
            raise TypeError("detections must be a list")
        
        hazards = []
        
        for idx, detection in enumerate(detections):
            # Validate detection structure
            is_valid, error_msg = self._validate_detection(detection)
            if not is_valid:
                print(f"Warning: Skipping detection {idx}: {error_msg}")
                continue
            
            label      = detection['label']
            confidence = detection['confidence']
            bbox       = detection['bbox']
            
            # Filter by confidence threshold
            if confidence < self.confidence_threshold:
                continue
            
            # Map label to hazard type
            hazard_type = self._map_label_to_hazard(label)
            
            # Filter unknown hazards if requested
            if filter_unknown and hazard_type == HazardType.UNKNOWN:
                continue
            
            # Calculate severity based on bbox position
            severity = self._calculate_severity(bbox)
            
            hazard = {
                "type":      hazard_type.value,
                "severity":  severity.value,
                "confidence": round(confidence, 3),
                "bbox":      [float(coord) for coord in bbox],
                "metadata": {
                    "original_label":   label,
                    "bbox_bottom_ratio": round(bbox[3] / self.frame_height, 3),
                    "detection_index":  idx
                }
            }
            
            hazards.append(hazard)
        
        return hazards
    
    def get_critical_hazards(self, 
                             hazards: List[Dict[str, Any]],
                             min_severity: SeverityLevel = SeverityLevel.MEDIUM
                             ) -> List[Dict[str, Any]]:
        """
        Filter hazards by minimum severity level.
        
        Args:
            hazards: List of hazard dictionaries from detect_hazards()
            min_severity: Minimum severity level to include
            
        Returns:
            Filtered list containing only hazards at or above min_severity
        """
        severity_order = {
            SeverityLevel.LOW:    1,
            SeverityLevel.MEDIUM: 2,
            SeverityLevel.HIGH:   3
        }
        min_level = severity_order[min_severity]
        return [
            h for h in hazards
            if severity_order[SeverityLevel(h['severity'])] >= min_level
        ]
    
    def to_json(self, hazards: List[Dict[str, Any]], indent: int = 2) -> str:
        """Convert hazards list to JSON string."""
        return json.dumps(hazards, indent=indent)
    
    def get_summary_stats(self, hazards: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Generate summary statistics from detected hazards.
        
        Args:
            hazards: List of hazard dictionaries
            
        Returns:
            Dictionary containing summary statistics
        """
        if not hazards:
            return {
                "total_hazards":    0,
                "by_type":          {},
                "by_severity":      {},
                "highest_severity": None,
                "average_confidence": 0.0
            }
        
        by_type     = {}
        by_severity = {}
        confidences = []
        
        for hazard in hazards:
            htype    = hazard['type']
            severity = hazard['severity']
            by_type[htype]         = by_type.get(htype, 0) + 1
            by_severity[severity]  = by_severity.get(severity, 0) + 1
            confidences.append(hazard['confidence'])
        
        severity_priority = {'HIGH': 3, 'MEDIUM': 2, 'LOW': 1}
        highest_severity  = max(by_severity.keys(),
                                key=lambda s: severity_priority.get(s, 0))
        
        return {
            "total_hazards":      len(hazards),
            "by_type":            by_type,
            "by_severity":        by_severity,
            "highest_severity":   highest_severity,
            "average_confidence": round(sum(confidences) / len(confidences), 3)
        }


def demo():
    """Comprehensive demonstration of HazardDetector capabilities."""
    
    print("=" * 80)
    print("HAZARD DETECTOR - CAMERA-ONLY ADAS SYSTEM")
    print("=" * 80)
    
    detector = HazardDetector(
        frame_height=720,
        frame_width=1280,
        confidence_threshold=0.5
    )
    
    print(f"\nSystem Configuration:")
    print(f"  Frame Size: {detector.frame_width}x{detector.frame_height}")
    print(f"  Confidence Threshold: {detector.confidence_threshold}")
    print(f"  High Severity Threshold: >{detector.high_severity_threshold * 100}% frame height")
    print(f"  Medium Severity Threshold: >{detector.medium_severity_threshold * 100}% frame height")
    
    print("\n" + "=" * 80)
    print("SCENARIO 1: Urban Road - Multiple Hazards")
    print("=" * 80)
    
    yolo_detections_1 = [
        {"label": "pothole",           "confidence": 0.87, "bbox": [450, 600, 550, 680]},
        {"label": "construction_cone", "confidence": 0.92, "bbox": [200, 400, 280, 520]},
        {"label": "debris",            "confidence": 0.78, "bbox": [800, 550, 900, 650]},
        {"label": "animal",            "confidence": 0.45, "bbox": [100, 200, 200, 300]},
    ]
    
    hazards_1 = detector.detect_hazards(yolo_detections_1)
    print(f"\nYOLO Detections: {len(yolo_detections_1)}, Valid Hazards: {len(hazards_1)}")
    for i, h in enumerate(hazards_1, 1):
        print(f"  Hazard {i}: {h['type']} | {h['severity']} | conf={h['confidence']:.2f}")
    
    print("\n" + "=" * 80)
    print("SCENARIO 2: Highway - Distant Hazard")
    print("=" * 80)
    yolo_detections_2 = [
        {"label": "fallen_tree", "confidence": 0.91, "bbox": [500, 150, 700, 280]},
    ]
    hazards_2 = detector.detect_hazards(yolo_detections_2)
    for h in hazards_2:
        print(f"  {h['type']} | {h['severity']} | conf={h['confidence']:.2f}")
    
    print("\n" + "=" * 80)
    print("SCENARIO 3: Critical - Multiple Close Hazards")
    print("=" * 80)
    yolo_detections_3 = [
        {"label": "pothole", "confidence": 0.93, "bbox": [400, 620, 500, 700]},
        {"label": "pothole", "confidence": 0.88, "bbox": [700, 600, 800, 690]},
        {"label": "animal",  "confidence": 0.85, "bbox": [550, 580, 650, 680]},
    ]
    hazards_3    = detector.detect_hazards(yolo_detections_3)
    critical     = detector.get_critical_hazards(hazards_3, SeverityLevel.HIGH)
    print(f"  Total: {len(hazards_3)}, Critical (HIGH): {len(critical)}")
    for h in critical:
        print(f"  ⚠️  {h['type']} conf={h['confidence']:.2f}")
    
    print("\n" + "=" * 80)
    print("SUMMARY STATISTICS")
    print("=" * 80)
    all_hazards = hazards_1 + hazards_2 + hazards_3
    stats = detector.get_summary_stats(all_hazards)
    print(f"  Total: {stats['total_hazards']}, Highest: {stats['highest_severity']}, "
          f"Avg Confidence: {stats['average_confidence']:.3f}")
    
    print("\n" + "=" * 80)
    print("DEMONSTRATION COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    demo()