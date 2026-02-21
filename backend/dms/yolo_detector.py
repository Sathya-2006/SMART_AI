"""
YOLODetector class for Driver Monitoring System.

This module provides a production-ready object detection interface using
YOLOv8 for detecting driver distractions such as cell phone and bottle usage.
"""

from typing import Optional, List, Dict, Any
from pathlib import Path
import numpy as np
from ultralytics import YOLO


class YOLODetector:
    """
    Production-ready YOLO detector for driver monitoring applications.
    
    Detects objects in video frames and calculates distraction scores based
    on the presence of specific items like cell phones and bottles.
    
    Attributes:
        model: Loaded YOLOv8 model instance
        distraction_weights: Dictionary mapping object classes to score weights
    """
    
    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        conf_threshold: float = 0.25,
        iou_threshold: float = 0.45
    ):
        """
        Initialize the YOLODetector with specified model and parameters.
        
        Args:
            model_path: Path to YOLOv8 model weights (default: yolov8n.pt)
            conf_threshold: Confidence threshold for detections (default: 0.25)
            iou_threshold: IoU threshold for NMS (default: 0.45)
        
        Raises:
            FileNotFoundError: If model file doesn't exist
            RuntimeError: If model fails to load
        """
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        
        # Distraction scoring weights
        self.distraction_weights = {
            "cell phone": 40,
            "bottle": 20
        }
        
        self._load_model()
    
    def _load_model(self) -> None:
        """
        Load the YOLOv8 model with error handling.
        """
        import torch

        try:
        # First create the model
            self.model = YOLO(self.model_path)

        # Move to correct device AFTER loading
            if torch.cuda.is_available():
                self.model.to("cuda")
            else:
                self.model.to("cpu")

        # Disable verbose output
            self.model.overrides['verbose'] = False

        except FileNotFoundError as e:
                raise FileNotFoundError(
                    f"Model file not found: {self.model_path}"
            ) from e
        except Exception as e:
            raise RuntimeError(
                f"Failed to load model from {self.model_path}: {str(e)}"
        ) from e

    
    def detect(
        self,
        frame: np.ndarray,
        conf: Optional[float] = None,
        iou: Optional[float] = None,
        classes: Optional[List[int]] = None
    ) -> Any:
        """
        Perform object detection on a single frame.
        
        Args:
            frame: Input image as numpy array (BGR format)
            conf: Override confidence threshold for this detection
            iou: Override IoU threshold for this detection
            classes: List of class indices to detect (None for all classes)
        
        Returns:
            YOLO Results object containing detections with boxes, classes,
            and confidence scores
        
        Raises:
            ValueError: If frame is invalid
        """
        if frame is None or frame.size == 0:
            raise ValueError("Invalid frame: frame is None or empty")
        
        if not isinstance(frame, np.ndarray):
            raise ValueError(
                f"Invalid frame type: expected numpy.ndarray, got {type(frame)}"
            )
        
        # Use instance thresholds if not overridden
        conf = conf if conf is not None else self.conf_threshold
        iou = iou if iou is not None else self.iou_threshold
        
        # Run inference (non-blocking)
        results = self.model(
            frame,
            conf=conf,
            iou=iou,
            classes=classes,
            verbose=False
        )

        
        return results[0] if results else None
    
    def get_distraction_score(
        self,
        results: Any,
        custom_weights: Optional[Dict[str, int]] = None
    ) -> int:
        """
        Calculate distraction score based on detected objects.
        
        The score is calculated by summing weights for each detected distraction
        item and capping the total at 100.
        
        Default weights:
            - Cell phone: 40 points
            - Bottle: 20 points
        
        Args:
            results: YOLO Results object from detect() method
            custom_weights: Optional dictionary to override default weights
        
        Returns:
            Integer distraction score (0-100)
        """
        if results is None or results.boxes is None:
            return 0
        
        # Use custom weights if provided, otherwise use defaults
        weights = custom_weights if custom_weights else self.distraction_weights
        
        score = 0
        detected_classes = set()
        
        # Extract class names from results
        if len(results.boxes) > 0:
            for box in results.boxes:
                class_id = int(box.cls[0])
                class_name = results.names[class_id]
                detected_classes.add(class_name)
        
        # Calculate score based on detected distraction items
        for item, weight in weights.items():
            if item in detected_classes:
                score += weight
        
        # Cap score at 100
        return min(score, 100)
    
    def get_detections_summary(self, results: Any) -> Dict[str, Any]:
        """
        Extract a structured summary of detections.
        
        Args:
            results: YOLO Results object from detect() method
        
        Returns:
            Dictionary containing detection summary with keys:
                - count: Total number of detections
                - classes: List of detected class names
                - confidences: List of confidence scores
                - boxes: List of bounding boxes (xyxy format)
        """
        summary = {
            "count": 0,
            "classes": [],
            "confidences": [],
            "boxes": []
        }
        
        if results is None or results.boxes is None or len(results.boxes) == 0:
            return summary
        
        summary["count"] = len(results.boxes)
        
        for box in results.boxes:
            class_id = int(box.cls[0])
            class_name = results.names[class_id]
            confidence = float(box.conf[0])
            bbox = box.xyxy[0].cpu().numpy().tolist()
            
            summary["classes"].append(class_name)
            summary["confidences"].append(confidence)
            summary["boxes"].append(bbox)
        
        return summary
    
    def is_distracted(
        self,
        results: Any,
        threshold: int = 40
    ) -> bool:
        """
        Determine if driver is distracted based on detection results.
        
        Args:
            results: YOLO Results object from detect() method
            threshold: Minimum score to consider driver distracted (default: 40)
        
        Returns:
            True if distraction score meets or exceeds threshold, False otherwise
        """
        score = self.get_distraction_score(results)
        return score >= threshold
    
    def __repr__(self) -> str:
        """String representation of the YOLODetector instance."""
        return (
            f"YOLODetector(model_path='{self.model_path}', "
            f"conf_threshold={self.conf_threshold}, "
            f"iou_threshold={self.iou_threshold})"
        )