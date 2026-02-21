"""
Feature Buffer Module for Camera-Only ADAS System

Stores temporal features for trend analysis and moving averages.
Designed for real-time operation with O(1) complexity.

Author: ADAS Software Engineering Team
License: Production-Ready
"""

from typing import Dict, List, Optional, Callable, Tuple
from collections import deque
from dataclasses import dataclass
import time


@dataclass
class FeatureFrame:
    """Single frame of features with timestamp"""
    timestamp: float
    features: Dict[str, float]


class FeatureBuffer:
    """
    Circular buffer for storing temporal ADAS features.
    
    Supports real-time moving averages, trend detection, and 
    condition duration tracking with O(1) update complexity.
    
    Features tracked:
        - distance_estimate: Distance to front vehicle (meters)
        - speed_estimate: Relative speed (km/h)
        - visibility_score: Visibility quality (0.0 to 1.0)
    """
    
    def __init__(self, buffer_size: int = 30, fps: float = 30.0):
        """
        Initialize feature buffer
        
        Args:
            buffer_size: Number of frames to store (default: 30)
            fps: Frame rate for time calculations (default: 30.0)
        
        Raises:
            ValueError: If buffer_size < 2 or fps <= 0
        """
        if buffer_size < 2:
            raise ValueError("buffer_size must be at least 2")
        if fps <= 0:
            raise ValueError("fps must be positive")
        
        self.buffer_size = buffer_size
        self.fps = fps
        self.frame_duration = 1.0 / fps
        
        # Circular buffer using deque for O(1) operations
        self._buffer: deque[FeatureFrame] = deque(maxlen=buffer_size)
        
        # Running sums for O(1) average computation
        self._running_sums: Dict[str, float] = {}
        
        # Frame counter for statistics
        self._frame_count: int = 0
    
    def add_frame(self, features: Dict[str, float]) -> None:
        """
        Add new feature frame to buffer
        
        Args:
            features: Dictionary of feature values
                Required keys: distance_estimate, speed_estimate, visibility_score
        
        Raises:
            ValueError: If required features are missing
        
        Time Complexity: O(1)
        """
        # Validate required features
        required = {'distance_estimate', 'speed_estimate', 'visibility_score'}
        missing = required - set(features.keys())
        if missing:
            raise ValueError(f"Missing required features: {missing}")
        
        # Create frame with timestamp
        frame = FeatureFrame(
            timestamp=time.time(),
            features=features.copy()
        )
        
        # If buffer is full, subtract oldest frame from running sums
        if len(self._buffer) == self.buffer_size:
            oldest = self._buffer[0]
            for key, value in oldest.features.items():
                self._running_sums[key] -= value
        
        # Add new frame
        self._buffer.append(frame)
        self._frame_count += 1
        
        # Update running sums
        for key, value in features.items():
            self._running_sums[key] = self._running_sums.get(key, 0.0) + value
    
    def get_average(self, feature_name: str, window: Optional[int] = None) -> float:
        """
        Get moving average of feature
        
        Args:
            feature_name: Name of feature to average
            window: Number of recent frames to average (None = all frames)
        
        Returns:
            Moving average value
        
        Raises:
            ValueError: If feature_name not found or window invalid
            RuntimeError: If buffer is empty
        
        Time Complexity: O(1) for full buffer, O(n) for windowed
        """
        if not self._buffer:
            raise RuntimeError("Buffer is empty")
        
        # Full buffer average - O(1)
        if window is None or window >= len(self._buffer):
            if feature_name not in self._running_sums:
                raise ValueError(f"Feature '{feature_name}' not found")
            return self._running_sums[feature_name] / len(self._buffer)
        
        # Windowed average - O(n) but n is small
        if window < 1:
            raise ValueError("window must be positive")
        
        window = min(window, len(self._buffer))
        total = sum(
            frame.features.get(feature_name, 0.0) 
            for frame in list(self._buffer)[-window:]
        )
        return total / window
    
    def get_trend(self, feature_name: str, method: str = 'linear') -> str:
        """
        Detect trend direction using simple linear regression
        
        Args:
            feature_name: Name of feature to analyze
            method: Trend detection method ('linear' or 'simple')
        
        Returns:
            Trend direction: 'INCREASING', 'DECREASING', or 'STABLE'
        
        Raises:
            ValueError: If feature not found or insufficient data
            RuntimeError: If buffer has less than 3 frames
        
        Time Complexity: O(n) where n is buffer_size
        """
        if len(self._buffer) < 3:
            raise RuntimeError("Need at least 3 frames for trend detection")
        
        values = [frame.features.get(feature_name) for frame in self._buffer]
        
        if any(v is None for v in values):
            raise ValueError(f"Feature '{feature_name}' not found in all frames")
        
        if method == 'simple':
            return self._simple_trend(values)
        elif method == 'linear':
            return self._linear_trend(values)
        else:
            raise ValueError(f"Unknown method: {method}")
    
    def _simple_trend(self, values: List[float]) -> str:
        """Simple trend: compare first half vs second half"""
        mid = len(values) // 2
        first_half_avg = sum(values[:mid]) / mid
        second_half_avg = sum(values[mid:]) / (len(values) - mid)
        
        diff = second_half_avg - first_half_avg
        threshold = abs(first_half_avg) * 0.05  # 5% threshold
        
        if diff > threshold:
            return 'INCREASING'
        elif diff < -threshold:
            return 'DECREASING'
        else:
            return 'STABLE'
    
    def _linear_trend(self, values: List[float]) -> str:
        """Linear regression slope for trend detection"""
        n = len(values)
        x_values = list(range(n))
        
        # Calculate means
        x_mean = sum(x_values) / n
        y_mean = sum(values) / n
        
        # Calculate slope using least squares
        numerator = sum((x - x_mean) * (y - y_mean) 
                       for x, y in zip(x_values, values))
        denominator = sum((x - x_mean) ** 2 for x in x_values)
        
        if denominator == 0:
            return 'STABLE'
        
        slope = numerator / denominator
        
        # Threshold based on value magnitude
        threshold = abs(y_mean) * 0.01 / n  # Normalized threshold
        
        if slope > threshold:
            return 'INCREASING'
        elif slope < -threshold:
            return 'DECREASING'
        else:
            return 'STABLE'
    
    def get_duration(self, condition_fn: Callable[[Dict[str, float]], bool]) -> float:
        """
        Calculate duration (in seconds) that condition has been true
        
        Args:
            condition_fn: Function that takes features dict and returns bool
        
        Returns:
            Duration in seconds that condition has been continuously true
        
        Example:
            >>> buffer.get_duration(lambda f: f['speed_estimate'] > 80)
            2.5  # Condition true for last 2.5 seconds
        
        Time Complexity: O(n) where n is buffer_size
        """
        if not self._buffer:
            return 0.0
        
        # Iterate from newest to oldest until condition fails
        duration = 0.0
        for i in range(len(self._buffer) - 1, -1, -1):
            if condition_fn(self._buffer[i].features):
                duration += self.frame_duration
            else:
                break
        
        return duration
    
    def get_recent_frames(self, n: int = 5) -> List[Dict[str, float]]:
        """
        Get N most recent feature frames
        
        Args:
            n: Number of recent frames to retrieve
        
        Returns:
            List of feature dictionaries (newest first)
        
        Time Complexity: O(n)
        """
        n = min(n, len(self._buffer))
        return [frame.features.copy() for frame in list(self._buffer)[-n:]][::-1]
    
    def get_min_max(self, feature_name: str) -> Tuple[float, float]:
        """
        Get minimum and maximum values for feature in buffer
        
        Args:
            feature_name: Name of feature
        
        Returns:
            Tuple of (min_value, max_value)
        
        Raises:
            ValueError: If feature not found
            RuntimeError: If buffer is empty
        
        Time Complexity: O(n)
        """
        if not self._buffer:
            raise RuntimeError("Buffer is empty")
        
        values = [frame.features.get(feature_name) for frame in self._buffer]
        
        if any(v is None for v in values):
            raise ValueError(f"Feature '{feature_name}' not found in all frames")
        
        return min(values), max(values)
    
    def get_variance(self, feature_name: str) -> float:
        """
        Calculate variance of feature values
        
        Args:
            feature_name: Name of feature
        
        Returns:
            Variance value
        
        Time Complexity: O(n)
        """
        if not self._buffer:
            raise RuntimeError("Buffer is empty")
        
        mean = self.get_average(feature_name)
        values = [frame.features.get(feature_name) for frame in self._buffer]
        
        if any(v is None for v in values):
            raise ValueError(f"Feature '{feature_name}' not found in all frames")
        
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        return variance
    
    def is_stable(self, feature_name: str, threshold: float = 0.1) -> bool:
        """
        Check if feature is stable (low variance)
        
        Args:
            feature_name: Name of feature
            threshold: Maximum acceptable variance ratio
        
        Returns:
            True if feature is stable
        
        Time Complexity: O(n)
        """
        if len(self._buffer) < 3:
            return False
        
        mean = self.get_average(feature_name)
        if mean == 0:
            return True
        
        variance = self.get_variance(feature_name)
        coefficient_of_variation = (variance ** 0.5) / abs(mean)
        
        return coefficient_of_variation < threshold
    
    def clear(self) -> None:
        """
        Clear all buffered data
        
        Time Complexity: O(1)
        """
        self._buffer.clear()
        self._running_sums.clear()
        self._frame_count = 0
    
    def get_buffer_size(self) -> int:
        """Get current number of frames in buffer"""
        return len(self._buffer)
    
    def get_total_frames(self) -> int:
        """Get total number of frames processed"""
        return self._frame_count
    
    def __len__(self) -> int:
        """Return current buffer size"""
        return len(self._buffer)
    
    def __repr__(self) -> str:
        """String representation for debugging"""
        return (f"FeatureBuffer(buffer_size={self.buffer_size}, "
                f"current_size={len(self._buffer)}, "
                f"total_frames={self._frame_count})")