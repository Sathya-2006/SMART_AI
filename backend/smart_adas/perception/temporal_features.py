"""
Temporal Features Module for Camera-Only ADAS System

Computes time-critical features from buffered frame data for risk assessment.
All formulas are deterministic and physically interpretable.

Key Features:
    - Time to Collision (TTC)
    - Distance Trend Analysis
    - Speed Trend Analysis
    - Risk Duration Tracking

Author: ADAS Software Engineering Team
License: Production-Ready
"""

from typing import Dict, Optional, Tuple
from feature_buffer import FeatureBuffer
import math


class TemporalFeatures:
    """
    Compute temporal features from camera-based ADAS measurements.
    
    All calculations are based on simple physics and statistical methods.
    No machine learning or black-box models.
    """
    
    # Safety thresholds (configurable)
    TTC_CRITICAL = 2.0      # seconds - critical collision risk
    TTC_WARNING = 4.0       # seconds - warning threshold
    SAFE_DISTANCE = 30.0    # meters - safe following distance
    HIGH_SPEED = 80.0       # km/h - high speed threshold
    LOW_VISIBILITY = 0.6    # visibility score threshold
    
    def __init__(self, feature_buffer: FeatureBuffer):
        """
        Initialize temporal feature computer
        
        Args:
            feature_buffer: FeatureBuffer instance with historical data
        """
        self.buffer = feature_buffer
    
    def compute_time_to_collision(self) -> Optional[float]:
        """
        Calculate Time to Collision (TTC) using relative motion.
        
        Formula:
            TTC = distance / |closing_speed|
        
        Where:
            - distance: current distance to front vehicle (meters)
            - closing_speed: relative approach velocity (m/s)
            - If vehicles moving apart, TTC = infinity (no collision)
        
        Physical Interpretation:
            TTC represents seconds until collision if current 
            relative velocity is maintained.
        
        Camera-Only Constraints:
            - Distance estimated from bounding box size
            - Speed estimated from optical flow
            - Assumes constant relative velocity (simplified)
        
        Returns:
            Time to collision in seconds, or None if no collision risk
            (vehicles moving apart or speed too low)
        
        Time Complexity: O(1)
        """
        if self.buffer.get_buffer_size() < 2:
            return None
        
        # Get current distance (meters)
        current_distance = self.buffer.get_recent_frames(n=1)[0]['distance_estimate']
        
        # Get average speed over last few frames for stability (km/h)
        # Positive speed = approaching, negative = moving apart
        avg_speed = self.buffer.get_average('speed_estimate', window=5)
        
        # Convert speed from km/h to m/s
        closing_speed_ms = avg_speed / 3.6
        
        # If moving apart or speed negligible, no collision risk
        if closing_speed_ms <= 0.1:  # threshold: ~0.36 km/h
            return None
        
        # TTC = distance / closing_speed
        ttc = current_distance / closing_speed_ms
        
        # Cap at reasonable maximum (ignore distant collisions)
        max_ttc = 60.0  # 60 seconds
        return min(ttc, max_ttc) if ttc > 0 else None
    
    def compute_distance_trend(self) -> Dict[str, any]:
        """
        Analyze distance trend over time.
        
        Metrics Computed:
            1. Trend direction (INCREASING/DECREASING/STABLE)
            2. Rate of change (meters per second)
            3. Acceleration (m/s²) - second derivative
        
        Formula:
            rate_of_change = Δdistance / Δtime
            acceleration = Δvelocity / Δtime
        
        Physical Interpretation:
            - DECREASING + high rate = rapidly approaching (danger)
            - INCREASING = moving away (safe)
            - STABLE = maintaining distance (safe if adequate)
        
        Returns:
            Dictionary with:
                - direction: str (INCREASING/DECREASING/STABLE)
                - rate: float (m/s, negative = approaching)
                - acceleration: float (m/s², negative = braking)
                - is_critical: bool (rapid approach)
        
        Time Complexity: O(n) where n is buffer size
        """
        if self.buffer.get_buffer_size() < 3:
            return {
                'direction': 'UNKNOWN',
                'rate': 0.0,
                'acceleration': 0.0,
                'is_critical': False
            }
        
        # Get trend direction using linear regression
        direction = self.buffer.get_trend('distance_estimate', method='linear')
        
        # Calculate rate of change
        recent_frames = self.buffer.get_recent_frames(n=5)
        if len(recent_frames) >= 2:
            # Get distance change over time
            newest_distance = recent_frames[0]['distance_estimate']
            oldest_distance = recent_frames[-1]['distance_estimate']
            time_span = len(recent_frames) * self.buffer.frame_duration
            
            # Rate: meters per second (negative = approaching)
            rate = (newest_distance - oldest_distance) / time_span
        else:
            rate = 0.0
        
        # Calculate acceleration (second derivative)
        # Compare rate of change between first half and second half
        if len(recent_frames) >= 4:
            mid = len(recent_frames) // 2
            
            # First half rate
            dist_early = recent_frames[mid]['distance_estimate']
            dist_start = recent_frames[-1]['distance_estimate']
            time_early = mid * self.buffer.frame_duration
            rate_early = (dist_early - dist_start) / time_early
            
            # Second half rate
            dist_now = recent_frames[0]['distance_estimate']
            time_late = (len(recent_frames) - mid) * self.buffer.frame_duration
            rate_late = (dist_now - dist_early) / time_late
            
            # Acceleration = change in rate / time
            acceleration = (rate_late - rate_early) / time_span
        else:
            acceleration = 0.0
        
        # Critical if rapidly approaching (rate < -5 m/s ≈ -18 km/h)
        is_critical = (rate < -5.0)
        
        return {
            'direction': direction,
            'rate': rate,
            'acceleration': acceleration,
            'is_critical': is_critical
        }
    
    def compute_speed_trend(self) -> Dict[str, any]:
        """
        Analyze relative speed trend over time.
        
        Metrics Computed:
            1. Trend direction (INCREASING/DECREASING/STABLE)
            2. Acceleration magnitude (km/h per second)
            3. Speed stability (variance-based)
        
        Formula:
            acceleration = Δspeed / Δtime
            stability = 1 / (1 + coefficient_of_variation)
        
        Physical Interpretation:
            - INCREASING speed while approaching = dangerous
            - DECREASING speed while close = braking detected
            - High variance = erratic driving behavior
        
        Returns:
            Dictionary with:
                - direction: str (INCREASING/DECREASING/STABLE)
                - acceleration: float (km/h/s)
                - is_stable: bool
                - variance: float
        
        Time Complexity: O(n)
        """
        if self.buffer.get_buffer_size() < 3:
            return {
                'direction': 'UNKNOWN',
                'acceleration': 0.0,
                'is_stable': False,
                'variance': 0.0
            }
        
        # Get trend direction
        direction = self.buffer.get_trend('speed_estimate', method='linear')
        
        # Calculate acceleration
        recent_frames = self.buffer.get_recent_frames(n=10)
        if len(recent_frames) >= 2:
            newest_speed = recent_frames[0]['speed_estimate']
            oldest_speed = recent_frames[-1]['speed_estimate']
            time_span = len(recent_frames) * self.buffer.frame_duration
            
            # Acceleration: km/h per second
            acceleration = (newest_speed - oldest_speed) / time_span
        else:
            acceleration = 0.0
        
        # Check stability
        is_stable = self.buffer.is_stable('speed_estimate', threshold=0.15)
        
        # Get variance for detailed analysis
        variance = self.buffer.get_variance('speed_estimate')
        
        return {
            'direction': direction,
            'acceleration': acceleration,
            'is_stable': is_stable,
            'variance': variance
        }
    
    def compute_risk_duration(self) -> Dict[str, float]:
        """
        Calculate duration of various risk conditions.
        
        Risk Conditions Tracked:
            1. Close following (distance < safe threshold)
            2. High speed (speed > threshold)
            3. Low visibility (visibility < threshold)
            4. Combined risks (multiple conditions)
        
        Formula:
            duration = number_of_consecutive_frames * frame_duration
        
        Physical Interpretation:
            Longer risk durations indicate sustained hazardous conditions,
            requiring immediate intervention.
        
        Returns:
            Dictionary with duration in seconds for each risk:
                - close_following: float
                - high_speed: float
                - low_visibility: float
                - close_and_fast: float (combined risk)
                - low_vis_close: float (poor visibility while close)
        
        Time Complexity: O(n) per condition
        """
        durations = {}
        
        # Close following duration
        durations['close_following'] = self.buffer.get_duration(
            lambda f: f['distance_estimate'] < self.SAFE_DISTANCE
        )
        
        # High speed duration
        durations['high_speed'] = self.buffer.get_duration(
            lambda f: f['speed_estimate'] > self.HIGH_SPEED
        )
        
        # Low visibility duration
        durations['low_visibility'] = self.buffer.get_duration(
            lambda f: f['visibility_score'] < self.LOW_VISIBILITY
        )
        
        # Combined risk: close following at high speed (tailgating)
        durations['close_and_fast'] = self.buffer.get_duration(
            lambda f: (f['distance_estimate'] < self.SAFE_DISTANCE and 
                      f['speed_estimate'] > 60.0)
        )
        
        # Combined risk: low visibility with close vehicle
        durations['low_vis_close'] = self.buffer.get_duration(
            lambda f: (f['visibility_score'] < self.LOW_VISIBILITY and 
                      f['distance_estimate'] < 40.0)
        )
        
        return durations
    
    def compute_collision_risk_score(self) -> Dict[str, any]:
        """
        Compute comprehensive collision risk score (0.0 to 1.0).
        
        Risk Factors:
            1. Time to Collision (50% weight)
            2. Distance (20% weight)
            3. Speed (15% weight)
            4. Visibility (15% weight)
        
        Formula:
            risk = w1*ttc_risk + w2*dist_risk + w3*speed_risk + w4*vis_risk
        
        Where each component is normalized to [0, 1]:
            - ttc_risk = 1 - (ttc / TTC_WARNING)  [capped at 1]
            - dist_risk = 1 - (distance / SAFE_DISTANCE)  [capped at 1]
            - speed_risk = speed / 120.0  [capped at 1]
            - vis_risk = 1 - visibility_score
        
        Physical Interpretation:
            - 0.0 - 0.3: LOW risk
            - 0.3 - 0.6: MEDIUM risk
            - 0.6 - 1.0: HIGH risk
        
        Returns:
            Dictionary with:
                - score: float (0.0 to 1.0)
                - level: str (LOW/MEDIUM/HIGH)
                - components: dict (breakdown by factor)
        
        Time Complexity: O(1)
        """
        if self.buffer.get_buffer_size() < 2:
            return {
                'score': 0.0,
                'level': 'UNKNOWN',
                'components': {}
            }
        
        # Get current values
        recent = self.buffer.get_recent_frames(n=1)[0]
        distance = recent['distance_estimate']
        speed = recent['speed_estimate']
        visibility = recent['visibility_score']
        
        # Compute TTC
        ttc = self.compute_time_to_collision()
        
        # Calculate component risks (normalized to [0, 1])
        
        # TTC risk (higher when TTC is low)
        if ttc is None or ttc > self.TTC_WARNING:
            ttc_risk = 0.0
        else:
            ttc_risk = 1.0 - (ttc / self.TTC_WARNING)
            ttc_risk = max(0.0, min(1.0, ttc_risk))
        
        # Distance risk (higher when closer)
        dist_risk = 1.0 - (distance / self.SAFE_DISTANCE)
        dist_risk = max(0.0, min(1.0, dist_risk))
        
        # Speed risk (higher at high speeds)
        speed_risk = speed / 120.0  # normalize by typical highway speed
        speed_risk = max(0.0, min(1.0, speed_risk))
        
        # Visibility risk (higher when visibility is poor)
        vis_risk = 1.0 - visibility
        vis_risk = max(0.0, min(1.0, vis_risk))
        
        # Weighted combination
        weights = {
            'ttc': 0.50,
            'distance': 0.20,
            'speed': 0.15,
            'visibility': 0.15
        }
        
        risk_score = (
            weights['ttc'] * ttc_risk +
            weights['distance'] * dist_risk +
            weights['speed'] * speed_risk +
            weights['visibility'] * vis_risk
        )
        
        # Determine risk level
        if risk_score >= 0.6:
            level = 'HIGH'
        elif risk_score >= 0.3:
            level = 'MEDIUM'
        else:
            level = 'LOW'
        
        return {
            'score': risk_score,
            'level': level,
            'components': {
                'ttc_risk': ttc_risk,
                'distance_risk': dist_risk,
                'speed_risk': speed_risk,
                'visibility_risk': vis_risk
            }
        }
    
    def get_all_temporal_features(self) -> Dict[str, any]:
        """
        Compute all temporal features in one call.
        
        This is the main interface for risk engine integration.
        Returns a complete dictionary ready for risk assessment.
        
        Returns:
            Dictionary containing:
                - time_to_collision: float or None
                - distance_trend: dict
                - speed_trend: dict
                - risk_duration: dict
                - collision_risk: dict
                - current_values: dict (latest measurements)
        
        Time Complexity: O(n) where n is buffer size
        """
        if self.buffer.get_buffer_size() < 1:
            return {
                'time_to_collision': None,
                'distance_trend': {},
                'speed_trend': {},
                'risk_duration': {},
                'collision_risk': {},
                'current_values': {},
                'buffer_status': {
                    'size': 0,
                    'ready': False
                }
            }
        
        # Get current frame
        current = self.buffer.get_recent_frames(n=1)[0]
        
        return {
            'time_to_collision': self.compute_time_to_collision(),
            'distance_trend': self.compute_distance_trend(),
            'speed_trend': self.compute_speed_trend(),
            'risk_duration': self.compute_risk_duration(),
            'collision_risk': self.compute_collision_risk_score(),
            'current_values': {
                'distance': current['distance_estimate'],
                'speed': current['speed_estimate'],
                'visibility': current['visibility_score']
            },
            'buffer_status': {
                'size': self.buffer.get_buffer_size(),
                'ready': self.buffer.get_buffer_size() >= 5
            }
        }
    
    def get_safety_recommendation(self) -> Dict[str, any]:
        """
        Generate human-readable safety recommendations.
        
        Analyzes all temporal features and provides actionable advice.
        
        Returns:
            Dictionary with:
                - priority: str (CRITICAL/HIGH/MEDIUM/LOW)
                - action: str (recommended action)
                - reason: str (explanation)
                - metrics: dict (supporting data)
        
        Time Complexity: O(n)
        """
        features = self.get_all_temporal_features()
        
        if not features['buffer_status']['ready']:
            return {
                'priority': 'INFO',
                'action': 'Collecting data...',
                'reason': 'Insufficient data for analysis',
                'metrics': {}
            }
        
        ttc = features['time_to_collision']
        collision_risk = features['collision_risk']
        distance_trend = features['distance_trend']
        durations = features['risk_duration']
        
        # Critical: Imminent collision
        if ttc is not None and ttc < self.TTC_CRITICAL:
            return {
                'priority': 'CRITICAL',
                'action': 'BRAKE IMMEDIATELY',
                'reason': f'Collision imminent in {ttc:.1f} seconds',
                'metrics': {
                    'ttc': ttc,
                    'distance': features['current_values']['distance'],
                    'collision_risk': collision_risk['score']
                }
            }
        
        # High: Tailgating
        if durations['close_and_fast'] > 2.0:
            return {
                'priority': 'HIGH',
                'action': 'Increase following distance',
                'reason': f'Tailgating detected for {durations["close_and_fast"]:.1f}s',
                'metrics': {
                    'distance': features['current_values']['distance'],
                    'speed': features['current_values']['speed']
                }
            }
        
        # High: Rapid approach
        if distance_trend['is_critical']:
            return {
                'priority': 'HIGH',
                'action': 'Reduce speed - rapidly approaching',
                'reason': f'Closing rate: {abs(distance_trend["rate"]):.1f} m/s',
                'metrics': {
                    'rate': distance_trend['rate'],
                    'distance': features['current_values']['distance']
                }
            }
        
        # Medium: Low visibility with close vehicle
        if durations['low_vis_close'] > 1.0:
            return {
                'priority': 'MEDIUM',
                'action': 'Reduce speed - poor visibility',
                'reason': 'Low visibility with nearby vehicle',
                'metrics': {
                    'visibility': features['current_values']['visibility'],
                    'distance': features['current_values']['distance']
                }
            }
        
        # Medium: High speed
        if durations['high_speed'] > 3.0:
            return {
                'priority': 'MEDIUM',
                'action': 'Monitor speed',
                'reason': f'High speed: {features["current_values"]["speed"]:.0f} km/h',
                'metrics': {
                    'speed': features['current_values']['speed']
                }
            }
        
        # Low: Safe driving
        return {
            'priority': 'LOW',
            'action': 'Continue safe driving',
            'reason': 'All parameters within safe limits',
            'metrics': {
                'collision_risk': collision_risk['score'],
                'distance': features['current_values']['distance']
            }
        }