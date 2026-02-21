"""
HandsMonitor class for Driver Monitoring System.

This module provides hands-off-wheel detection using MediaPipe Hands
to monitor driver hand presence on the steering wheel for ADAS applications.
"""

from typing import Optional, Tuple
import numpy as np
import cv2
import mediapipe as mp
import time


class HandsMonitor:
    """
    ADAS-grade hands-off-wheel detector using MediaPipe Hands.
    
    Detects driver hand presence to ensure proper control of the vehicle.
    Uses progressive risk scaling and time-based detection for frame-rate
    independence, following automotive ADAS standards.
    
    Attributes:
        hands: MediaPipe Hands model instance
        hands_off_frames: Counter for consecutive frames without hands
        time_threshold_sec: Time duration (seconds) for hands-off alert
        frame_rate: Expected frame rate for time-based detection
        high_risk_score: Maximum risk score when hands are off wheel
        min_detection_confidence: Minimum hand detection confidence
        min_tracking_confidence: Minimum hand tracking confidence
    """
    
    def __init__(
        self,
        time_threshold_sec: float = 2.0,
        frame_rate: float = 30.0,
        high_risk_score: int = 70,
        max_num_hands: int = 2,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        model_complexity: int = 1
    ):
        """
        Initialize the HandsMonitor with MediaPipe Hands.
        
        Args:
            time_threshold_sec: Time duration for hands-off alert in seconds (default: 2.0)
            frame_rate: Expected frame rate for time-based detection (default: 30.0)
            high_risk_score: Risk score to return when hands are off (default: 70)
            max_num_hands: Maximum number of hands to detect (default: 2)
            min_detection_confidence: Minimum hand detection confidence (default: 0.5)
            min_tracking_confidence: Minimum hand tracking confidence (default: 0.5)
            model_complexity: Model complexity 0 or 1 (default: 1, better accuracy)
        
        Raises:
            RuntimeError: If MediaPipe Hands initialization fails
        """
        self.time_threshold_sec = time_threshold_sec
        self.frame_rate = frame_rate
        self.high_risk_score = min(max(high_risk_score, 0), 100)  # Clamp to 0-100
        
        # Internal state
      

        self.hands_off_time = 0.0
        self.last_timestamp = None

        
        # Store configuration for reference
        self.min_detection_confidence = min_detection_confidence
        self.min_tracking_confidence = min_tracking_confidence
        
        # Initialize MediaPipe Hands
        try:
            self.mp_hands = mp.solutions.hands
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=max_num_hands,
                model_complexity=model_complexity,
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence
            )
        except Exception as e:
            raise RuntimeError(
                f"Failed to initialize MediaPipe Hands: {str(e)}"
            ) from e
    
    def _get_required_frames(self) -> int:
        """
        Calculate required consecutive frames based on time threshold
        and current frame rate.
        
        Returns frame-rate independent threshold for ADAS-grade detection.
        
        Returns:
            Number of frames required for hands-off alert
        """
        return max(1, int(self.time_threshold_sec * self.frame_rate))
    
    def process(self, frame: np.ndarray) -> int:
        """
        Process a single frame and return hands-off risk score.
        
        ADAS-grade implementation with:
        - Progressive risk scaling (not binary 0/70)
        - Performance optimization (writeable flag)
        - Frame-rate independent detection (time-based)
        
        Algorithm:
        1. Detect hands using MediaPipe Hands
        2. If no hands detected, increment hands-off counter
        3. If hands detected, reset counter
        4. Return progressive risk score based on time-based threshold
        
        Args:
            frame: Input image as numpy array (BGR format)
        
        Returns:
            Risk score: 0-70 (progressive scaling based on hands-off duration)
        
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
        results = self.hands.process(frame_rgb)
        frame_rgb.flags.writeable = True
        
        # Check if hands were detected
        current_time = time.time()

        if self.last_timestamp is None:
            self.last_timestamp = current_time

        delta_time = current_time - self.last_timestamp
        self.last_timestamp = current_time

        if results.multi_hand_landmarks and len(results.multi_hand_landmarks) > 0:
    # Hands detected → smooth recovery
            self.hands_off_time = max(0.0, self.hands_off_time - delta_time * 2)
        else:
    # No hands detected → accumulate time
                self.hands_off_time += delta_time
        
        # ADAS-grade progressive risk scaling
        # Risk increases smoothly from 0 to high_risk_score
        progress = self.hands_off_time / self.time_threshold_sec
        risk = int(min(progress, 1.0) * self.high_risk_score)

        
        return risk
    
    def get_hands_count(self, frame: np.ndarray) -> int:
        """
        Get the number of hands currently detected in frame.
        
        Useful for additional monitoring and analytics.
        
        Args:
            frame: Input image as numpy array (BGR format)
        
        Returns:
            Number of hands detected (0, 1, or 2)
        """
        if frame is None or frame.size == 0:
            return 0
        
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = self.hands.process(frame_rgb)
        frame_rgb.flags.writeable = True
        
        if results.multi_hand_landmarks:
            return len(results.multi_hand_landmarks)
        return 0
    
    def reset(self) -> None:
        """
        Reset the internal frame counter.
        
        Useful when starting a new monitoring session or after
        driver returns hands to wheel.
        """
        self.hands_off_frames = 0
    
    def get_state(self) -> dict:
        """
        Get current monitor state.
        
        Returns:
            Dictionary containing current state:
                - hands_off_frames: Current counter value
                - frames_until_alert: Frames remaining until max risk
                - is_hands_off: Whether currently at or above threshold
                - required_frames: Current time-based frame threshold
                - progress_percent: Progress towards max risk (0-100)
                - time_elapsed_sec: Approximate time hands have been off
        """
        is_hands_off = self.hands_off_time >= self.time_threshold_sec
        progress_percent = min(
                100,
                int((self.hands_off_time / self.time_threshold_sec) * 100)
        )

        return {
            "hands_off_time_sec": round(self.hands_off_time, 2),
            "is_hands_off": is_hands_off,
            "time_threshold_sec": self.time_threshold_sec,
            "progress_percent": progress_percent,
        }

    
    def update_thresholds(
        self,
        time_threshold_sec: Optional[float] = None,
        frame_rate: Optional[float] = None,
        high_risk_score: Optional[int] = None
    ) -> None:
        """
        Update detection thresholds dynamically.
        
        ADAS-grade: Supports dynamic frame rate updates for real-time adaptation.
        
        Args:
            time_threshold_sec: New time duration threshold in seconds
            frame_rate: New frame rate for time-based calculation
            high_risk_score: New high risk score (0-100)
        """
        if time_threshold_sec is not None:
            self.time_threshold_sec = max(0.1, time_threshold_sec)
        
        if frame_rate is not None:
            self.frame_rate = max(1.0, frame_rate)
        
        if high_risk_score is not None:
            self.high_risk_score = max(0, min(high_risk_score, 100))
    
    def __del__(self):
        """Cleanup MediaPipe resources."""
        if hasattr(self, 'hands'):
            self.hands.close()
    
    def __repr__(self) -> str:
        """String representation of the HandsMonitor instance."""
        return (
            f"HandsMonitor(time_threshold_sec={self.time_threshold_sec}, "
            f"frame_rate={self.frame_rate}, "
            f"high_risk_score={self.high_risk_score})"
        )