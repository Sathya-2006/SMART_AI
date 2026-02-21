"""
Temporal Risk Engine for Camera-Only ADAS System

Evaluates time-based collision risks using temporal features.
Designed to work alongside existing RiskEngine without modification.

Rules:
    - TTC < 2.0 seconds → HIGH risk
    - Distance decreasing for > 3 seconds → MEDIUM risk
    - Speed increasing + tailgating → HIGH risk
    - Combined temporal conditions → escalated risk

Author: ADAS Software Engineering Team
License: Production-Ready
"""

from typing import Dict, List, Optional
from smart_adas.perception.temporal_features import TemporalFeatures


class TemporalRiskEngine:
    """
    Time-based risk assessment engine for ADAS.
    
    Integrates with existing RiskEngine by producing identical output format.
    Focuses on temporal patterns and collision dynamics.
    """
    
    # Risk probability values (deterministic)
    PROB_IMMINENT_COLLISION = 0.95      # TTC < 1s
    PROB_CRITICAL_TTC = 0.85            # TTC < 2s
    PROB_WARNING_TTC = 0.65             # TTC < 4s
    PROB_SUSTAINED_APPROACH = 0.70      # Decreasing distance > 3s
    PROB_RAPID_APPROACH = 0.80          # Very high closing rate
    PROB_SPEED_TAILGATE = 0.75          # Increasing speed while tailgating
    PROB_LOW_VIS_APPROACH = 0.60        # Poor visibility while approaching
    PROB_ERRATIC_SPEED = 0.55           # Unstable speed pattern
    PROB_COMBINED_CRITICAL = 0.90       # Multiple critical conditions
    
    # Thresholds for rule evaluation
    TTC_IMMINENT = 1.0      # seconds - imminent collision
    TTC_CRITICAL = 2.0      # seconds - critical threshold
    TTC_WARNING = 4.0       # seconds - warning threshold
    
    SUSTAINED_DURATION = 3.0    # seconds - sustained condition threshold
    RAPID_CLOSING_RATE = -7.0   # m/s - rapid approach rate
    
    def __init__(self):
        """Initialize temporal risk engine"""
        self.risk_rules = [
            self._rule_imminent_collision,
            self._rule_critical_ttc,
            self._rule_warning_ttc,
            self._rule_sustained_approach,
            self._rule_rapid_approach,
            self._rule_speed_increasing_tailgate,
            self._rule_low_visibility_approach,
            self._rule_erratic_speed,
            self._rule_combined_critical,
        ]
    
    def _rule_imminent_collision(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: TTC < 1.0 second
        
        Physical Interpretation:
            Less than 1 second to collision - immediate action required.
            Driver reaction time (~0.7s) insufficient to prevent collision.
        
        Priority: HIGH
        """
        ttc = temporal_data.get('time_to_collision')
        
        if ttc is not None and ttc < self.TTC_IMMINENT:
            return {
                'cause': f'Imminent collision in {ttc:.1f} seconds',
                'probability': self.PROB_IMMINENT_COLLISION,
                'priority': 'HIGH'
            }
        return None
    
    def _rule_critical_ttc(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: TTC < 2.0 seconds
        
        Physical Interpretation:
            Less than 2 seconds to collision. Average driver reaction
            time (0.7s) + braking initiation time leaves minimal margin.
        
        Priority: HIGH
        """
        ttc = temporal_data.get('time_to_collision')
        
        if ttc is not None and self.TTC_IMMINENT <= ttc < self.TTC_CRITICAL:
            return {
                'cause': f'Critical time to collision: {ttc:.1f}s',
                'probability': self.PROB_CRITICAL_TTC,
                'priority': 'HIGH'
            }
        return None
    
    def _rule_warning_ttc(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: TTC < 4.0 seconds
        
        Physical Interpretation:
            4 seconds is the recommended minimum following time.
            Below this, insufficient time to react to sudden stops.
        
        Priority: MEDIUM
        """
        ttc = temporal_data.get('time_to_collision')
        
        if ttc is not None and self.TTC_CRITICAL <= ttc < self.TTC_WARNING:
            return {
                'cause': f'Time to collision below safe threshold: {ttc:.1f}s',
                'probability': self.PROB_WARNING_TTC,
                'priority': 'MEDIUM'
            }
        return None
    
    def _rule_sustained_approach(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: Distance decreasing for > 3 seconds
        
        Physical Interpretation:
            Sustained approach indicates either:
            - Driver unaware of closing distance
            - Intentional aggressive following
            Both require intervention.
        
        Priority: MEDIUM
        """
        distance_trend = temporal_data.get('distance_trend', {})
        risk_duration = temporal_data.get('risk_duration', {})
        
        is_decreasing = distance_trend.get('direction') == 'DECREASING'
        close_duration = risk_duration.get('close_following', 0.0)
        
        if is_decreasing and close_duration > self.SUSTAINED_DURATION:
            rate = distance_trend.get('rate', 0.0)
            return {
                'cause': f'Sustained approach for {close_duration:.1f}s (rate: {abs(rate):.1f}m/s)',
                'probability': self.PROB_SUSTAINED_APPROACH,
                'priority': 'MEDIUM'
            }
        return None
    
    def _rule_rapid_approach(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: Very high closing rate (> 7 m/s ≈ 25 km/h)
        
        Physical Interpretation:
            Closing rate > 25 km/h indicates:
            - Significant speed differential
            - Rapid distance reduction
            - High collision energy if impact occurs
        
        Priority: HIGH
        """
        distance_trend = temporal_data.get('distance_trend', {})
        rate = distance_trend.get('rate', 0.0)
        is_critical = distance_trend.get('is_critical', False)
        
        if rate < self.RAPID_CLOSING_RATE or is_critical:
            return {
                'cause': f'Rapid approach detected: {abs(rate):.1f}m/s closing rate',
                'probability': self.PROB_RAPID_APPROACH,
                'priority': 'HIGH'
            }
        return None
    
    def _rule_speed_increasing_tailgate(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: Speed increasing + tailgating
        
        Physical Interpretation:
            Increasing relative speed while already close indicates:
            - Failure to maintain safe following distance
            - Worsening collision dynamics
            - Reduced reaction time available
        
        Priority: HIGH
        """
        speed_trend = temporal_data.get('speed_trend', {})
        risk_duration = temporal_data.get('risk_duration', {})
        current_values = temporal_data.get('current_values', {})
        
        is_increasing = speed_trend.get('direction') == 'INCREASING'
        tailgate_duration = risk_duration.get('close_and_fast', 0.0)
        distance = current_values.get('distance', float('inf'))
        
        if is_increasing and tailgate_duration > 1.0 and distance < 25.0:
            speed = current_values.get('speed', 0.0)
            return {
                'cause': f'Speed increasing while tailgating: {speed:.0f}km/h at {distance:.1f}m',
                'probability': self.PROB_SPEED_TAILGATE,
                'priority': 'HIGH'
            }
        return None
    
    def _rule_low_visibility_approach(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: Poor visibility + decreasing distance
        
        Physical Interpretation:
            Low visibility reduces:
            - Effective detection distance
            - Reaction time
            - Braking effectiveness assessment
            Combined with approach = elevated risk
        
        Priority: MEDIUM
        """
        distance_trend = temporal_data.get('distance_trend', {})
        risk_duration = temporal_data.get('risk_duration', {})
        current_values = temporal_data.get('current_values', {})
        
        is_decreasing = distance_trend.get('direction') == 'DECREASING'
        low_vis_duration = risk_duration.get('low_vis_close', 0.0)
        visibility = current_values.get('visibility', 1.0)
        
        if is_decreasing and low_vis_duration > 1.5:
            return {
                'cause': f'Approaching vehicle in poor visibility: {visibility:.2f}',
                'probability': self.PROB_LOW_VIS_APPROACH,
                'priority': 'MEDIUM'
            }
        return None
    
    def _rule_erratic_speed(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: Unstable speed pattern
        
        Physical Interpretation:
            High speed variance indicates:
            - Erratic driving behavior
            - Poor speed control
            - Unpredictable collision dynamics
            - Difficult to estimate TTC accurately
        
        Priority: MEDIUM
        """
        speed_trend = temporal_data.get('speed_trend', {})
        risk_duration = temporal_data.get('risk_duration', {})
        
        is_stable = speed_trend.get('is_stable', True)
        variance = speed_trend.get('variance', 0.0)
        close_duration = risk_duration.get('close_following', 0.0)
        
        if not is_stable and variance > 20.0 and close_duration > 2.0:
            return {
                'cause': f'Erratic speed pattern while following closely (variance: {variance:.1f})',
                'probability': self.PROB_ERRATIC_SPEED,
                'priority': 'MEDIUM'
            }
        return None
    
    def _rule_combined_critical(self, temporal_data: Dict) -> Optional[Dict]:
        """
        Rule: Multiple critical temporal conditions
        
        Physical Interpretation:
            Multiple simultaneous risk factors indicate:
            - Compounding hazards
            - Reduced safety margins
            - Higher collision probability
        
        Priority: HIGH
        """
        ttc = temporal_data.get('time_to_collision')
        distance_trend = temporal_data.get('distance_trend', {})
        speed_trend = temporal_data.get('speed_trend', {})
        current_values = temporal_data.get('current_values', {})
        
        # Check multiple conditions
        critical_ttc = ttc is not None and ttc < self.TTC_CRITICAL
        rapid_approach = distance_trend.get('rate', 0.0) < -5.0
        increasing_speed = speed_trend.get('direction') == 'INCREASING'
        close_distance = current_values.get('distance', float('inf')) < 20.0
        
        critical_count = sum([critical_ttc, rapid_approach, increasing_speed, close_distance])
        
        if critical_count >= 3:
            return {
                'cause': 'Multiple critical temporal conditions detected',
                'probability': self.PROB_COMBINED_CRITICAL,
                'priority': 'HIGH'
            }
        return None
    
    def evaluate_temporal_risks(self, temporal_data: Dict) -> List[Dict]:
        """
        Evaluate all temporal risk rules.
        
        Args:
            temporal_data: Output from TemporalFeatures.get_all_temporal_features()
        
        Returns:
            List of risk dictionaries with format:
                {
                    'cause': str,
                    'probability': float,
                    'priority': str
                }
            
            Sorted by probability (descending)
        
        Time Complexity: O(n) where n is number of rules
        """
        if not temporal_data.get('buffer_status', {}).get('ready', False):
            return []
        
        detected_risks = []
        
        # Apply all temporal risk rules
        for rule in self.risk_rules:
            risk = rule(temporal_data)
            if risk is not None:
                detected_risks.append(risk)
        
        # Sort by probability (descending) for deterministic ordering
        detected_risks.sort(key=lambda x: x['probability'], reverse=True)
        
        return detected_risks
    
    def get_top_temporal_risks(self, temporal_data: Dict, limit: int = 2) -> List[Dict]:
        """
        Get top N temporal risks (matching existing RiskEngine interface).
        
        Args:
            temporal_data: Temporal features dictionary
            limit: Maximum number of risks to return (default: 2)
        
        Returns:
            List of top N risk dictionaries
        
        Time Complexity: O(n log n) due to sorting
        """
        all_risks = self.evaluate_temporal_risks(temporal_data)
        return all_risks[:limit]
    
    def combine_with_static_risks(self, 
                                   temporal_risks: List[Dict],
                                   static_risks: List[Dict],
                                   max_risks: int = 2) -> List[Dict]:
        """
        Combine temporal and static risks intelligently.
        
        Strategy:
            1. Merge both risk lists
            2. Remove duplicates (same cause)
            3. Sort by probability
            4. Return top N
        
        Args:
            temporal_risks: Risks from TemporalRiskEngine
            static_risks: Risks from existing RiskEngine
            max_risks: Maximum total risks to return
        
        Returns:
            Combined list of top risks
        
        Example:
            >>> temporal_risks = temporal_engine.get_top_temporal_risks(temporal_data)
            >>> static_risks = risk_engine.evaluate_risks(features, driver_state)
            >>> combined = temporal_engine.combine_with_static_risks(
            ...     temporal_risks, static_risks, max_risks=2
            ... )
        
        Time Complexity: O(n log n)
        """
        # Combine all risks
        all_risks = temporal_risks + static_risks
        
        # Remove duplicates (keep highest probability)
        seen_causes = {}
        for risk in all_risks:
            cause = risk['cause'].lower()
            if cause not in seen_causes or risk['probability'] > seen_causes[cause]['probability']:
                seen_causes[cause] = risk
        
        # Get unique risks
        unique_risks = list(seen_causes.values())
        
        # Sort by probability
        unique_risks.sort(key=lambda x: x['probability'], reverse=True)
        
        # Return top N
        return unique_risks[:max_risks]
    
    def get_temporal_risk_summary(self, temporal_data: Dict) -> Dict[str, any]:
        """
        Get summary of temporal risk assessment.
        
        Returns:
            Dictionary with:
                - total_risks: int
                - highest_priority: str
                - highest_probability: float
                - risk_categories: dict (count by priority)
        
        Time Complexity: O(n)
        """
        risks = self.evaluate_temporal_risks(temporal_data)
        
        if not risks:
            return {
                'total_risks': 0,
                'highest_priority': 'SAFE',
                'highest_probability': 0.0,
                'risk_categories': {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
            }
        
        # Count by priority
        risk_categories = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
        for risk in risks:
            priority = risk.get('priority', 'LOW')
            risk_categories[priority] = risk_categories.get(priority, 0) + 1
        
        return {
            'total_risks': len(risks),
            'highest_priority': risks[0]['priority'],
            'highest_probability': risks[0]['probability'],
            'risk_categories': risk_categories
        }


class IntegratedRiskAssessor:
    """
    Unified risk assessor combining temporal and static risk engines.
    
    Provides single interface for complete risk assessment.
    """
    
    def __init__(self, temporal_engine: TemporalRiskEngine, static_engine):
        """
        Initialize integrated assessor
        
        Args:
            temporal_engine: TemporalRiskEngine instance
            static_engine: Existing RiskEngine instance
        """
        self.temporal_engine = temporal_engine
        self.static_engine = static_engine
    
    def assess_all_risks(self,
                        temporal_data: Dict,
                        features: Dict,
                        driver_state: Dict,
                        max_risks: int = 2) -> Dict[str, any]:
        """
        Perform complete risk assessment using both engines.
        
        Args:
            temporal_data: Output from TemporalFeatures
            features: Static features dictionary
            driver_state: Driver monitoring state
            max_risks: Maximum risks to return
        
        Returns:
            Dictionary with:
                - top_risks: List[Dict] - Top N combined risks
                - temporal_summary: Dict - Temporal risk summary
                - static_summary: Dict - Static risk summary
                - overall_priority: str - Highest priority from all risks
        
        Example:
            >>> assessor = IntegratedRiskAssessor(temporal_engine, risk_engine)
            >>> result = assessor.assess_all_risks(
            ...     temporal_data, features, driver_state
            ... )
            >>> print(result['top_risks'])
            >>> print(result['overall_priority'])
        """
        # Get temporal risks
        temporal_risks = self.temporal_engine.get_top_temporal_risks(
            temporal_data, limit=max_risks
        )
        
        # Get static risks
        static_risks = self.static_engine.evaluate_risks(features, driver_state)
        
        # Combine risks
        top_risks = self.temporal_engine.combine_with_static_risks(
            temporal_risks, static_risks, max_risks=max_risks
        )
        
        # Get summaries
        temporal_summary = self.temporal_engine.get_temporal_risk_summary(temporal_data)
        
        # Determine overall priority
        priority_order = {'HIGH': 0, 'MEDIUM': 1, 'LOW': 2, 'SAFE': 3}
        if top_risks:
            overall_priority = min(
                (risk['priority'] for risk in top_risks),
                key=lambda p: priority_order.get(p, 3)
            )
        else:
            overall_priority = 'SAFE'
        
        return {
            'top_risks': top_risks,
            'temporal_summary': temporal_summary,
            'overall_priority': overall_priority,
            'risk_count': len(top_risks)
        }