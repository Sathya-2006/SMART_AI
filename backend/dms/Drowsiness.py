"""
DrowsinessDetector class for Driver Monitoring System.

This module provides drowsiness detection using MediaPipe FaceMesh and
Eye Aspect Ratio (EAR) calculation to monitor driver alertness.
"""

from typing import Optional, Tuple
import numpy as np
import cv2
import mediapipe as mp


class DrowsinessDetector:
    """
    ADAS-grade drowsiness detector using Eye Aspect Ratio (EAR).
    
    Detects driver drowsiness by monitoring eye closure patterns through
    facial landmark detection. Uses progressive risk scaling and time-based
    detection for frame-rate independence.
    
    Attributes:
        face_mesh: MediaPipe FaceMesh model instance
        closed_eye_frames: Counter for consecutive frames with closed eyes
        ear_threshold: Threshold for determining if eyes are closed
        time_threshold_sec: Time duration (seconds) for drowsiness alert
        frame_rate: Expected frame rate for time-based detection
        high_risk_score: Maximum risk score when drowsiness detected
    """
    
    # MediaPipe FaceMesh landmark indices for eyes
    # Left eye landmarks (6 points)
    LEFT_EYE_INDICES = [33, 160, 158, 133, 153, 144]
    # Right eye landmarks (6 points)
    RIGHT_EYE_INDICES = [362, 385, 387, 263, 373, 380]
    
    def __init__(
        self,
        ear_threshold: float = 0.25,
        time_threshold_sec: float = 1.0,
        frame_rate: float = 30.0,
        high_risk_score: int = 80,
        max_num_faces: int = 1,
        refine_landmarks: bool = True,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5
    ):
        """
        Initialize the DrowsinessDetector with MediaPipe FaceMesh.
        
        Args:
            ear_threshold: EAR value below which eyes are considered closed (default: 0.25)
            time_threshold_sec: Time duration for drowsiness alert in seconds (default: 1.0)
            frame_rate: Expected frame rate for time-based detection (default: 30.0)
            high_risk_score: Risk score to return when drowsiness detected (default: 80)
            max_num_faces: Maximum number of faces to detect (default: 1)
            refine_landmarks: Whether to refine eye landmarks (default: True)
            min_detection_confidence: Minimum face detection confidence (default: 0.5)
            min_tracking_confidence: Minimum face tracking confidence (default: 0.5)
        
        Raises:
            RuntimeError: If MediaPipe FaceMesh initialization fails
        """
        self.ear_threshold = ear_threshold
        self.time_threshold_sec = time_threshold_sec
        self.frame_rate = frame_rate
        self.high_risk_score = min(max(high_risk_score, 0), 100)  # Clamp to 0-100
        
        # Internal state
        self.closed_eye_time = 0.0
        self.last_timestamp = None
        
        # Initialize MediaPipe FaceMesh
        try:
            self.mp_face_mesh = mp.solutions.face_mesh
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                max_num_faces=max_num_faces,
                refine_landmarks=refine_landmarks,
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence,
                static_image_mode=False
            )
        except Exception as e:
            raise RuntimeError(
                f"Failed to initialize MediaPipe FaceMesh: {str(e)}"
            ) from e
    
    def _get_required_frames(self) -> int:
        """
        Calculate required consecutive frames based on time threshold
        and current frame rate.
        
        Returns frame-rate independent threshold for ADAS-grade detection.
        
        Returns:
            Number of frames required for drowsiness alert
        """
        return max(1, int(self.time_threshold_sec * self.frame_rate))
    
    def _calculate_distance(
        self,
        point1: np.ndarray,
        point2: np.ndarray
    ) -> float:
        """
        Calculate Euclidean distance between two points.
        
        Args:
            point1: First point as [x, y] array
            point2: Second point as [x, y] array
        
        Returns:
            Euclidean distance between the points
        """
        return np.linalg.norm(point1 - point2)
    
    def _calculate_ear(
        self,
        eye_landmarks: np.ndarray
    ) -> float:
        """
        Calculate Eye Aspect Ratio (EAR) for an eye.
        
        EAR formula:
        EAR = (||p2 - p6|| + ||p3 - p5||) / (2 * ||p1 - p4||)
        
        where p1-p6 are the 6 eye landmarks in order:
        p1, p4: horizontal corners
        p2, p3, p5, p6: vertical points
        
        Args:
            eye_landmarks: Array of 6 eye landmark coordinates [[x1,y1], [x2,y2], ...]
        
        Returns:
            Eye Aspect Ratio value (typically 0.2-0.4 for open eyes)
        """
        # Vertical distances
        vertical_1 = self._calculate_distance(eye_landmarks[1], eye_landmarks[5])
        vertical_2 = self._calculate_distance(eye_landmarks[2], eye_landmarks[4])
        
        # Horizontal distance
        horizontal = self._calculate_distance(eye_landmarks[0], eye_landmarks[3])
        
        # Avoid division by zero
        if horizontal == 0:
            return 0.0
        
        # Calculate EAR
        ear = (vertical_1 + vertical_2) / (2.0 * horizontal)
        
        return ear
    
    def _extract_eye_landmarks(
        self,
        face_landmarks,
        frame_shape: Tuple[int, int],
        eye_indices: list
    ) -> np.ndarray:
        """
        Extract eye landmarks from face mesh results.
        
        Args:
            face_landmarks: MediaPipe face landmarks object
            frame_shape: Tuple of (height, width) of the frame
            eye_indices: List of landmark indices for the eye
        
        Returns:
            Array of eye landmarks in pixel coordinates [[x1,y1], [x2,y2], ...]
        """
        h, w = frame_shape
        landmarks = []
        
        for idx in eye_indices:
            landmark = face_landmarks.landmark[idx]
            x = int(landmark.x * w)
            y = int(landmark.y * h)
            landmarks.append([x, y])
        
        return np.array(landmarks, dtype=np.float32)
    
    def _compute_average_ear(
        self,
        face_landmarks,
        frame_shape: Tuple[int, int]
    ) -> Optional[float]:
        """
        Compute average EAR for both eyes.
        
        Args:
            face_landmarks: MediaPipe face landmarks object
            frame_shape: Tuple of (height, width) of the frame
        
        Returns:
            Average EAR value, or None if calculation fails
        """
        try:
            # Extract landmarks for both eyes
            left_eye = self._extract_eye_landmarks(
                face_landmarks,
                frame_shape,
                self.LEFT_EYE_INDICES
            )
            right_eye = self._extract_eye_landmarks(
                face_landmarks,
                frame_shape,
                self.RIGHT_EYE_INDICES
            )
            
            # Calculate EAR for each eye
            left_ear = self._calculate_ear(left_eye)
            right_ear = self._calculate_ear(right_eye)
            
            # Return average
            return (left_ear + right_ear) / 2.0
        
        except Exception:
            return None
    
    def analyze(self, frame: np.ndarray) -> int:
        """
        Process a single frame and return drowsiness risk score.
        
        ADAS-grade implementation with:
        - Progressive risk scaling (not binary 0/80)
        - Performance optimization (writeable flag)
        - Frame-rate independent detection
        
        Algorithm:
        1. Detect face and extract landmarks using MediaPipe FaceMesh
        2. Calculate Eye Aspect Ratio (EAR) for both eyes
        3. If EAR < threshold, increment closed eye counter
        4. Return progressive risk score based on time-based threshold
        
        Args:
            frame: Input image as numpy array (BGR format)
        
        Returns:
            Risk score: 0-80 (progressive scaling based on eye closure duration)
        
        Raises:
            ValueError: If frame is invalid
        """
        # Validate frame
        if frame is None or frame.size == 0:
            raise ValueError("Invalid frame: frame is None or empty")
        
        if not isinstance(frame, np.ndarray):
            raise ValueError(
                f"Invalid frame type: expected numpy.ndarray, got {type(frame)}"
            )
        
        if len(frame.shape) != 3:
            raise ValueError(
                f"Invalid frame shape: expected 3D array, got shape {frame.shape}"
            )
        
        # Convert BGR to RGB for MediaPipe
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Performance optimization: set writeable flag to False
        # This significantly improves MediaPipe processing speed
        frame_rgb.flags.writeable = False
        results = self.face_mesh.process(frame_rgb)
        frame_rgb.flags.writeable = True
        
        # Check if face was detected
        if not results.multi_face_landmarks:
            # No face detected - reset counter
            self.closed_eye_frames = 0
            return 0
        
        # Get the first face (assuming single driver)
        face_landmarks = results.multi_face_landmarks[0]
        
        # Compute average EAR
        frame_shape = (frame.shape[0], frame.shape[1])
        avg_ear = self._compute_average_ear(face_landmarks, frame_shape)
        
        # Handle calculation failure
        if avg_ear is None:
            return 0
        
        import time

        current_time = time.time()

        if self.last_timestamp is None:
            self.last_timestamp = current_time

        delta_time = current_time - self.last_timestamp
        self.last_timestamp = current_time

        if avg_ear < self.ear_threshold:
            self.closed_eye_time += delta_time
        else:
            self.closed_eye_time = 0.0

        
        # ADAS-grade progressive risk scaling
        # Risk increases smoothly from 0 to high_risk_score
        progress = self.closed_eye_time / self.time_threshold_sec
        risk = int(min(progress, 1.0) * self.high_risk_score)

        
        return risk
    
    def reset(self) -> None:
        """Reset internal drowsiness state."""
        self.closed_eye_time = 0.0
        self.last_timestamp = None


    
    def get_state(self) -> dict:
        """
        Get current detector state (time-based).
     """

        progress = self.closed_eye_time / self.time_threshold_sec
        progress_percent = min(100, int(progress * 100))
        is_drowsy = self.closed_eye_time >= self.time_threshold_sec

        return {
            "closed_eye_time_sec": round(self.closed_eye_time, 2),
            "time_threshold_sec": self.time_threshold_sec,
            "is_drowsy": is_drowsy,
            "progress_percent": progress_percent
        }

    
    def update_thresholds(
        self,
        ear_threshold: Optional[float] = None,
        time_threshold_sec: Optional[float] = None,
        frame_rate: Optional[float] = None,
        high_risk_score: Optional[int] = None
    ) -> None:
        """
        Update detection thresholds dynamically.
        
        ADAS-grade: Supports dynamic frame rate updates for real-time adaptation.
        
        Args:
            ear_threshold: New EAR threshold (0.0-1.0)
            time_threshold_sec: New time duration threshold in seconds
            frame_rate: New frame rate for time-based calculation
            high_risk_score: New high risk score (0-100)
        """
        if ear_threshold is not None:
            self.ear_threshold = max(0.0, min(ear_threshold, 1.0))
        
        if time_threshold_sec is not None:
            self.time_threshold_sec = max(0.1, time_threshold_sec)
        
        if frame_rate is not None:
            self.frame_rate = max(1.0, frame_rate)
        
        if high_risk_score is not None:
            self.high_risk_score = max(0, min(high_risk_score, 100))
    
    def __del__(self):
        """Cleanup MediaPipe resources."""
        if hasattr(self, 'face_mesh'):
            self.face_mesh.close()
    
    def __repr__(self) -> str:
        """String representation of the DrowsinessDetector instance."""
        return (
            f"DrowsinessDetector(ear_threshold={self.ear_threshold}, "
            f"time_threshold_sec={self.time_threshold_sec}, "
            f"frame_rate={self.frame_rate}, "
            f"high_risk_score={self.high_risk_score})"
        )