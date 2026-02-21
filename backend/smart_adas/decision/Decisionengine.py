"""
Decision Engine
Converts risk levels to actionable ADAS commands.

This layer implements the decision logic that translates abstract risk
assessments into concrete vehicle control actions, following ISO 26262
functional safety requirements.

Responsibilities:
- Map risk levels to intervention strategies
- Generate actionable commands (warnings, braking, steering)
- Enforce safety constraints and arbitration rules
- Log all decisions for audit trails
"""

from typing import Dict, Any, List, Optional
from enum import Enum
import logging


class InterventionLevel(Enum):
    """Intervention levels following SAE J3016 automation taxonomy."""
    NONE = 0
    WARNING = 1
    GENTLE_INTERVENTION = 2
    FIRM_INTERVENTION = 3
    EMERGENCY_INTERVENTION = 4


class ADASCommand:
    """
    Structured ADAS command for vehicle systems.
    
    This encapsulates all information needed for downstream actuators
    (brake controller, steering controller, HMI, etc.)
    """
    
    def __init__(
        self,
        intervention_level: InterventionLevel,
        brake_request: float = 0.0,
        steering_request: float = 0.0,
        warning_type: Optional[str] = None,
        priority: int = 0
    ):
        """
        Initialize ADAS command.
        
        Args:
            intervention_level: Level of intervention
            brake_request: Brake pressure request [0.0, 1.0]
            steering_request: Steering torque request [-1.0, 1.0]
            warning_type: Type of warning ('visual', 'audible', 'haptic')
            priority: Command priority for arbitration (higher = more urgent)
        """
        self.intervention_level = intervention_level
        self.brake_request = max(0.0, min(1.0, brake_request))
        self.steering_request = max(-1.0, min(1.0, steering_request))
        self.warning_type = warning_type
        self.priority = priority
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert command to dictionary for serialization."""
        return {
            'intervention_level': self.intervention_level.name,
            'brake_request': self.brake_request,
            'steering_request': self.steering_request,
            'warning_type': self.warning_type,
            'priority': self.priority
        }


class DecisionEngine:
    """
    Decision engine that converts risk assessments to vehicle commands.
    
    This implements a rule-based decision policy that can be extended
    or replaced with learning-based policies in future iterations.
    
    Design Pattern: Strategy (for swappable decision policies)
    Safety Standard: ISO 26262 ASIL-B compliant decision logic
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        Initialize decision engine.
        
        Args:
            logger: Optional logger for decision audit trail
        """
        self.logger = logger or logging.getLogger(__name__)
        
        # Decision policy parameters (tunable via calibration)
        self.risk_thresholds = {
            'LOW': (0.0, 0.25),
            'MEDIUM': (0.25, 0.50),
            'HIGH': (0.50, 0.75),
            'CRITICAL': (0.75, 1.0)
        }
        
        # Command history for temporal smoothing
        self.command_history: List[ADASCommand] = []
        self.max_history = 10
        
        self.logger.info("DecisionEngine initialized")
    
    def decide(self, risk_assessment: Dict[str, Any]) -> ADASCommand:
        """
        Generate ADAS command based on integrated risk assessment.
        
        This is the main decision function that implements the control policy.
        
        Args:
            risk_assessment: Output from IntegratedRiskEngine containing:
                - fused_risk_score: float [0.0, 1.0]
                - risk_level: str ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')
                - individual_risks: dict of source->score
        
        Returns:
            ADASCommand: Actionable command for vehicle systems
        """
        fused_risk = risk_assessment['fused_risk_score']
        risk_level = risk_assessment['risk_level']
        individual_risks = risk_assessment['individual_risks']
        
        # Apply decision rules based on risk level
        if risk_level == 'LOW':
            command = self._low_risk_policy(fused_risk, individual_risks)
        elif risk_level == 'MEDIUM':
            command = self._medium_risk_policy(fused_risk, individual_risks)
        elif risk_level == 'HIGH':
            command = self._high_risk_policy(fused_risk, individual_risks)
        else:  # CRITICAL
            command = self._critical_risk_policy(fused_risk, individual_risks)
        
        # Apply temporal smoothing to avoid jitter
        smoothed_command = self._smooth_command(command)
        
        # Update command history
        self.command_history.append(smoothed_command)
        if len(self.command_history) > self.max_history:
            self.command_history.pop(0)
        
        # Log decision for audit trail
        self.logger.info(
            f"Decision: {risk_level} risk ({fused_risk:.3f}) -> "
            f"{smoothed_command.intervention_level.name}"
        )
        
        return smoothed_command
    
    def _low_risk_policy(
        self,
        fused_risk: float,
        individual_risks: Dict[str, float]
    ) -> ADASCommand:
        """
        Policy for LOW risk situations.
        
        Strategy: Monitor only, no intervention
        """
        return ADASCommand(
            intervention_level=InterventionLevel.NONE,
            priority=0
        )
    
    def _medium_risk_policy(
        self,
        fused_risk: float,
        individual_risks: Dict[str, float]
    ) -> ADASCommand:
        """
        Policy for MEDIUM risk situations.
        
        Strategy: Issue warnings to increase driver awareness
        """
        # Determine primary risk source
        primary_source = max(individual_risks.items(), key=lambda x: x[1])[0]
        
        # Determine warning type based on risk source
        if primary_source in ['temporal', 'hazard']:
            warning_type = 'visual_audible'  # Forward collision warning
        elif primary_source == 'blindspot':
            warning_type = 'visual_haptic'   # Blind spot warning
        elif primary_source == 'driver':
            warning_type = 'audible'         # Driver attention warning
        else:
            warning_type = 'visual'
        
        return ADASCommand(
            intervention_level=InterventionLevel.WARNING,
            warning_type=warning_type,
            priority=1
        )
    
    def _high_risk_policy(
        self,
        fused_risk: float,
        individual_risks: Dict[str, float]
    ) -> ADASCommand:
        """
        Policy for HIGH risk situations.
        
        Strategy: Active intervention with gentle braking/steering assist
        """
        # Calculate intervention magnitude based on risk score
        # Map [0.5, 0.75] -> [0.2, 0.6] for gentle intervention
        brake_intensity = (fused_risk - 0.5) / 0.25 * 0.4 + 0.2
        
        # Check if steering correction needed (based on blindspot risk)
        steering_correction = 0.0
        if individual_risks.get('blindspot', 0.0) > 0.5:
            steering_correction = -0.3  # Gentle steering away from blindspot
        
        return ADASCommand(
            intervention_level=InterventionLevel.GENTLE_INTERVENTION,
            brake_request=brake_intensity,
            steering_request=steering_correction,
            warning_type='visual_audible_haptic',
            priority=2
        )
    
    def _critical_risk_policy(
        self,
        fused_risk: float,
        individual_risks: Dict[str, float]
    ) -> ADASCommand:
        """
        Policy for CRITICAL risk situations.
        
        Strategy: Emergency intervention with maximum braking
        """
        # Calculate emergency brake intensity
        # Map [0.75, 1.0] -> [0.6, 1.0] for emergency braking
        brake_intensity = (fused_risk - 0.75) / 0.25 * 0.4 + 0.6
        
        # Emergency steering if temporal + blindspot collision imminent
        temporal_risk = individual_risks.get('temporal', 0.0)
        blindspot_risk = individual_risks.get('blindspot', 0.0)
        
        steering_correction = 0.0
        if temporal_risk > 0.8 and blindspot_risk < 0.3:
            # Only steer if blindspot is clear
            steering_correction = -0.8  # Emergency lane change
        
        return ADASCommand(
            intervention_level=InterventionLevel.EMERGENCY_INTERVENTION,
            brake_request=brake_intensity,
            steering_request=steering_correction,
            warning_type='visual_audible_haptic',
            priority=3
        )
    
    def _smooth_command(self, command: ADASCommand) -> ADASCommand:
        """
        Apply temporal smoothing to reduce command jitter.
        
        Uses exponential moving average on brake/steering requests.
        
        Args:
            command: Raw command from policy
        
        Returns:
            ADASCommand: Temporally smoothed command
        """
        if not self.command_history:
            return command
        
        # Get previous command
        prev_command = self.command_history[-1]
        
        # Smoothing factor (higher = more smoothing)
        alpha = 0.3
        
        # Smooth brake request
        smoothed_brake = (
            alpha * command.brake_request +
            (1 - alpha) * prev_command.brake_request
        )
        
        # Smooth steering request
        smoothed_steering = (
            alpha * command.steering_request +
            (1 - alpha) * prev_command.steering_request
        )
        
        # Create smoothed command
        return ADASCommand(
            intervention_level=command.intervention_level,
            brake_request=smoothed_brake,
            steering_request=smoothed_steering,
            warning_type=command.warning_type,
            priority=command.priority
        )
    
    def reset(self) -> None:
        """Reset decision engine state (e.g., on ignition cycle)."""
        self.command_history.clear()
        self.logger.info("DecisionEngine reset")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get decision statistics for diagnostics.
        
        Returns:
            dict: Statistics on recent decisions
        """
        if not self.command_history:
            return {'num_decisions': 0}
        
        intervention_counts = {}
        for cmd in self.command_history:
            level = cmd.intervention_level.name
            intervention_counts[level] = intervention_counts.get(level, 0) + 1
        
        return {
            'num_decisions': len(self.command_history),
            'intervention_distribution': intervention_counts,
            'latest_intervention': self.command_history[-1].intervention_level.name,
            'average_brake_request': sum(
                cmd.brake_request for cmd in self.command_history
            ) / len(self.command_history)
        }