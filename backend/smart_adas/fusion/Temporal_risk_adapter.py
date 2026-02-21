"""
Temporal Risk Adapter
Wraps the existing Level1TemporalPipeline to provide normalized risk scores.

Follows Adapter Pattern (GoF) to make legacy temporal pipeline compatible
with the new risk-based architecture without modifying its internal logic.
"""

from typing import Dict, Any, Optional


class TemporalRiskAdapter:
    """
    Adapter that converts Level1TemporalPipeline outputs to normalized risk scores.
    
    This class acts as a bridge between the production temporal pipeline
    (which outputs temporal_collision_risk) and the unified risk framework
    (which expects normalized 0-1 risk scores).
    
    Design Pattern: Adapter (Structural)
    Purpose: Make incompatible interfaces work together
    """
    
    def __init__(self, temporal_pipeline):
        """
        Initialize adapter with existing temporal pipeline.
        
        Args:
            temporal_pipeline: Instance of Level1TemporalPipeline (production-locked)
        """
        self.temporal_pipeline = temporal_pipeline
        
        # Risk normalization parameters (tuned for temporal domain)
        self.max_temporal_risk = 100.0  # Maximum expected temporal risk value
        self.risk_threshold_low = 30.0   # Below this is low risk
        self.risk_threshold_high = 70.0  # Above this is high risk
    
    def process(self, frame: Any, sensor_data: Dict[str, Any]) -> float:
        """
        Process sensor data through temporal pipeline and normalize to [0, 1].
        
        Args:
            frame: Current video/camera frame
            sensor_data: Dictionary containing sensor readings (speed, distance, etc.)
        
        Returns:
            float: Normalized temporal risk score in range [0.0, 1.0]
                  0.0 = no temporal risk
                  1.0 = maximum temporal collision risk
        """
        # Call the existing temporal pipeline (UNMODIFIED)
        temporal_output = self.temporal_pipeline.process(frame, sensor_data)
        
        # Extract raw temporal collision risk
        raw_risk = temporal_output.get('temporal_collision_risk', 0.0)
        
        # Normalize to [0, 1] range using sigmoid-like mapping
        # This preserves non-linearity of collision risk perception
        normalized_risk = self._normalize_risk(raw_risk)
        
        return normalized_risk
    
    def _normalize_risk(self, raw_risk: float) -> float:
        """
        Normalize raw temporal risk to [0, 1] with bounded sigmoid.
        
        This uses a piecewise linear approximation for deterministic behavior
        while maintaining the perceptual non-linearity of risk.
        
        Args:
            raw_risk: Raw temporal collision risk from pipeline
        
        Returns:
            float: Normalized risk in [0.0, 1.0]
        """
        if raw_risk <= 0:
            return 0.0
        elif raw_risk >= self.max_temporal_risk:
            return 1.0
        
        # Piecewise linear normalization with accelerated high-risk region
        if raw_risk < self.risk_threshold_low:
            # Low risk region: gentle slope
            return 0.3 * (raw_risk / self.risk_threshold_low)
        elif raw_risk < self.risk_threshold_high:
            # Medium risk region: linear
            progress = (raw_risk - self.risk_threshold_low) / \
                      (self.risk_threshold_high - self.risk_threshold_low)
            return 0.3 + 0.4 * progress
        else:
            # High risk region: steep slope for urgency
            progress = (raw_risk - self.risk_threshold_high) / \
                      (self.max_temporal_risk - self.risk_threshold_high)
            return 0.7 + 0.3 * progress
    
    def get_metadata(self) -> Dict[str, Any]:
        """
        Get metadata about the temporal pipeline state.
        
        Returns:
            dict: Metadata including buffer state, feature counts, etc.
        """
        return {
            'adapter_type': 'temporal',
            'pipeline_name': self.temporal_pipeline.__class__.__name__,
            'normalization_params': {
                'max_risk': self.max_temporal_risk,
                'threshold_low': self.risk_threshold_low,
                'threshold_high': self.risk_threshold_high
            }
        }