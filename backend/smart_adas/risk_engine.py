"""
Rule-Based Risk Engine for ADAS System
Evaluates risks using deterministic rules
"""

from typing import List, Dict


class RiskEngine:
    """Deterministic rule-based risk assessment engine"""

    # Fixed probability values
    PROB_COLLISION_TAILGATING = 0.45
    PROB_COLLISION_SUDDEN_BRAKE = 0.35
    PROB_COLLISION_DISTRACTED = 0.30
    PROB_COLLISION_DROWSY = 0.40
    PROB_COLLISION_UNSAFE_LANE = 0.25
    PROB_COLLISION_LOW_VISIBILITY = 0.20
    PROB_COLLISION_CLOSE_DISTANCE = 0.50
    PROB_COLLISION_HIGH_SPEED = 0.15

    PROB_DROWSY_DRIVING = 0.60
    PROB_DISTRACTED_DRIVING = 0.55
    PROB_LANE_CHANGE_ACCIDENT = 0.22
    PROB_REAR_END_COLLISION = 0.38
    PROB_VISIBILITY_ACCIDENT = 0.18

    # Thresholds
    CLOSE_DISTANCE_THRESHOLD = 20.0
    HIGH_SPEED_THRESHOLD = 80.0
    LOW_VISIBILITY_THRESHOLD = 0.5

    def __init__(self):
        self.risk_rules = [
            self._rule_combined_drowsy_distracted,
            self._rule_combined_tailgating_drowsy,
            self._rule_drowsy_driving,
            self._rule_distracted_driving,
            self._rule_tailgating_collision,
            self._rule_sudden_brake_collision,
            self._rule_unsafe_lane_change,
            self._rule_close_distance_collision,
            self._rule_high_speed_risk,
            self._rule_low_visibility,
        ]

    # --------------------------------------------------
    # BASIC RULES
    # --------------------------------------------------
    def _rule_drowsy_driving(self, features, driver_state):
        if driver_state['is_drowsy']:
            return {
                'cause': 'Drowsy driving detected',
                'probability': self.PROB_DROWSY_DRIVING
            }

    def _rule_distracted_driving(self, features, driver_state):
        if driver_state['is_distracted']:
            return {
                'cause': 'Driver distraction detected',
                'probability': self.PROB_DISTRACTED_DRIVING
            }

    def _rule_tailgating_collision(self, features, driver_state):
        if features['tailgating']:
            return {
                'cause': 'Tailgating - following too closely',
                'probability': self.PROB_COLLISION_TAILGATING
            }

    def _rule_sudden_brake_collision(self, features, driver_state):
        if features['sudden_brake']:
            return {
                'cause': 'Sudden braking by front vehicle',
                'probability': self.PROB_COLLISION_SUDDEN_BRAKE
            }

    def _rule_unsafe_lane_change(self, features, driver_state):
        if features['unsafe_lane_change']:
            return {
                'cause': 'Vehicle in blind spot',
                'probability': self.PROB_LANE_CHANGE_ACCIDENT
            }

    def _rule_low_visibility(self, features, driver_state):
        if features['visibility_score'] < self.LOW_VISIBILITY_THRESHOLD:
            return {
                'cause': 'Poor visibility conditions',
                'probability': self.PROB_VISIBILITY_ACCIDENT
            }

    def _rule_close_distance_collision(self, features, driver_state):
        d = features['distance_estimate']
        if d < self.CLOSE_DISTANCE_THRESHOLD and d < float('inf'):
            return {
                'cause': 'Very close distance to front vehicle',
                'probability': self.PROB_COLLISION_CLOSE_DISTANCE
            }

    def _rule_high_speed_risk(self, features, driver_state):
        if features['speed_estimate'] > self.HIGH_SPEED_THRESHOLD:
            return {
                'cause': 'High speed operation',
                'probability': self.PROB_COLLISION_HIGH_SPEED
            }

    # --------------------------------------------------
    # COMBINED HIGH-RISK RULES
    # --------------------------------------------------
    def _rule_combined_drowsy_distracted(self, features, driver_state):
        if driver_state['is_drowsy'] and driver_state['is_distracted']:
            return {
                'cause': 'Driver drowsy and distracted',
                'probability': 0.75
            }

    def _rule_combined_tailgating_drowsy(self, features, driver_state):
        if features['tailgating'] and driver_state['is_drowsy']:
            return {
                'cause': 'Tailgating while drowsy',
                'probability': 0.70
            }

    # --------------------------------------------------
    # PRIORITY ASSIGNMENT
    # --------------------------------------------------
    def _assign_priority(self, probability: float) -> str:
        if probability >= 0.40:
            return 'HIGH'
        elif probability >= 0.20:
            return 'MEDIUM'
        elif probability > 0.0:
            return 'LOW'
        return 'SAFE'

    # --------------------------------------------------
    # MAIN EVALUATION
    # --------------------------------------------------
    def evaluate_risks(self, features: Dict, driver_state: Dict) -> List[Dict]:
        risks = []

        for rule in self.risk_rules:
            result = rule(features, driver_state)
            if result:
                prob = max(0.0, min(1.0, result['probability']))  # ✅ clamp
                risks.append({
                    'cause': result['cause'],
                    'probability': prob,
                    'priority': self._assign_priority(prob)
                })

        # Deterministic ordering
        risks.sort(key=lambda r: r['probability'], reverse=True)

        return risks[:2]

    # --------------------------------------------------
    # UTILITIES
    # --------------------------------------------------
    def get_risk_summary(self, risks: List[Dict]) -> str:
        if not risks:
            return "No significant risks detected"

        return "\n".join(
            f"{i+1}. [{r['priority']}] {r['cause']} "
            f"(Probability: {r['probability']*100:.1f}%)"
            for i, r in enumerate(risks)
        )

    def get_highest_priority_risk(self, risks: List[Dict]) -> str:
        if not risks:
            return "SAFE"

        priorities = [r['priority'] for r in risks]
        if 'HIGH' in priorities:
            return 'HIGH'
        if 'MEDIUM' in priorities:
            return 'MEDIUM'
        if 'LOW' in priorities:
            return 'LOW'
        return 'SAFE'

def map_overtake_risk(result: dict) -> float:
    if not result:
        return 0.0

    level = result.get("risk_level", "SAFE")

    if level == "CRITICAL":
        return 0.95
    elif level == "HIGH":
        return 0.75
    elif level == "LOW":
        return 0.45
    else:
        return 0.10
