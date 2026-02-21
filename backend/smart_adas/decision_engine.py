"""
Decision Engine for Camera-Only 360° ADAS System
Production-grade module for ISO 26262 compliance
Deterministic rule-based logic for safety-critical decision making
"""

import time
import json
from typing import Dict, List, Optional, Tuple
from enum import Enum
from dataclasses import dataclass, asdict


class RiskLevel(Enum):
    """Risk levels from fusion engine"""
    SAFE = 0
    CAUTION = 1
    WARNING = 2
    CRITICAL = 3
    EMERGENCY = 4


class EventType(Enum):
    """V2V event types with OEM priority"""
    DRIVER_INCAPACITATED = 7
    COLLISION_IMMINENT = 6
    UNSAFE_OVERTAKE = 5
    PEDESTRIAN = 4
    HARD_BRAKING = 3
    LANE_DEPARTURE = 2
    INFO = 1


class Severity(Enum):
    """V2V alert severity levels"""
    LOW = 1
    MEDIUM = 2
    HIGH = 3


class Decision(Enum):
    """Vehicle command decisions"""
    EMERGENCY_BRAKE = "EMERGENCY_BRAKE"
    HARD_BRAKE = "HARD_BRAKE"
    ALERT_ONLY = "ALERT_ONLY"
    INFO = "INFO"
    NO_ACTION = "NO_ACTION"


class ActionType(Enum):
    """Actuator actions"""
    BRAKE_ASSIST = "BRAKE_ASSIST"
    BRAKE = "BRAKE"
    AUDIO = "AUDIO"
    HUD = "HUD"


@dataclass
class DecisionOutput:
    """OEM-style decision output format"""
    decision: str
    priority: int
    confidence: float
    source: str
    actions: List[str]
    reasoning: str
    timestamp: float
    input_summary: Dict
    
    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(asdict(self), indent=2)


class DecisionEngine:
    """
    Final decision authority for ADAS system.
    Converts fusion output and V2V alerts into vehicle commands.
    ISO 26262 compliant with deterministic rule-based logic.
    """
    
    # Decision to Actions mapping (deterministic)
    DECISION_ACTION_MAP = {
        Decision.EMERGENCY_BRAKE: [
            ActionType.BRAKE_ASSIST,
            ActionType.AUDIO,
            ActionType.HUD
        ],
        Decision.HARD_BRAKE: [
            ActionType.BRAKE,
            ActionType.AUDIO
        ],
        Decision.ALERT_ONLY: [
            ActionType.AUDIO,
            ActionType.HUD
        ],
        Decision.INFO: [
            ActionType.HUD
        ],
        Decision.NO_ACTION: []
    }
    
    # V2V confidence threshold for override
    V2V_OVERRIDE_THRESHOLD = 0.8
    
    def __init__(self, enable_logging: bool = True):
        """
        Initialize Decision Engine.
        
        Args:
            enable_logging: Enable detailed logging for debugging
        """
        self.enable_logging = enable_logging
        self.decision_count = 0
        self.emergency_brake_count = 0
        self.v2v_override_count = 0
    
    def _log(self, message: str):
        """Internal logging"""
        if self.enable_logging:
            print(f"[DecisionEngine] {message}")
    
    def validate_fusion_input(self, fusion_output: Dict) -> Tuple[bool, List[str]]:
        """
        Validate fusion engine output format.
        
        Args:
            fusion_output: Dictionary from master fusion engine
            
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []
        
        # Required fields
        required_fields = [
            'final_risk_probability',
            'risk_level',
            'priority',
            'driver_state',
            'explanation'
        ]
        
        for field in required_fields:
            if field not in fusion_output:
                errors.append(f"Missing required field: {field}")
        
        if errors:
            return False, errors
        
        # Validate ranges
        risk_prob = fusion_output.get('final_risk_probability', -1)
        if not (0 <= risk_prob <= 1):
            errors.append(f"final_risk_probability out of range: {risk_prob}")
        
        priority = fusion_output.get('priority', -1)
        if not (1 <= priority <= 5):
            errors.append(f"priority out of range: {priority}")
        
        # Validate risk_level
        risk_level = fusion_output.get('risk_level', '')
        valid_risk_levels = [level.name for level in RiskLevel]
        if risk_level not in valid_risk_levels:
            errors.append(f"Invalid risk_level: {risk_level}")
        
        return len(errors) == 0, errors
    
    def validate_v2v_input(self, v2v_alert: Dict, current_time: float) -> Tuple[bool, List[str]]:
        """
        Validate V2V alert format and TTL.
        
        Args:
            v2v_alert: Dictionary from V2V receiver
            current_time: Current system timestamp
            
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []
        
        # Required fields
        required_fields = ['event_type', 'severity', 'confidence', 'ttl']
        for field in required_fields:
            if field not in v2v_alert:
                errors.append(f"Missing required field: {field}")
        
        if errors:
            return False, errors
        
        # Validate confidence
        confidence = v2v_alert.get('confidence', -1)
        if not (0 <= confidence <= 1):
            errors.append(f"confidence out of range: {confidence}")
        
        # Validate TTL
        ttl = v2v_alert.get('ttl', 0)
        timestamp = v2v_alert.get('timestamp', current_time)
        message_age = current_time - timestamp
        
        if message_age > ttl:
            errors.append(f"TTL expired: age={message_age:.2f}s, ttl={ttl}s")
        
        # Validate event_type
        event_type = v2v_alert.get('event_type', '')
        valid_events = [event.name for event in EventType]
        if event_type not in valid_events:
            errors.append(f"Invalid event_type: {event_type}")
        
        # Validate severity
        severity = v2v_alert.get('severity', '')
        valid_severities = [sev.name for sev in Severity]
        if severity not in valid_severities:
            errors.append(f"Invalid severity: {severity}")
        
        return len(errors) == 0, errors
    
    def get_event_priority(self, event_type: str) -> int:
        """
        Get priority value for event type based on OEM hierarchy.
        
        Args:
            event_type: Event type string
            
        Returns:
            Priority value (1-7, higher is more urgent)
        """
        try:
            return EventType[event_type].value
        except KeyError:
            return EventType.INFO.value
    
    def resolve_conflict(self, fusion_output: Dict, v2v_alert: Dict) -> Tuple[str, str]:
        """
        Resolve conflict between fusion and V2V using OEM priority hierarchy.
        
        Args:
            fusion_output: Validated fusion output
            v2v_alert: Validated V2V alert
            
        Returns:
            Tuple of (winning_source, reasoning)
        """
        v2v_confidence = v2v_alert['confidence']
        v2v_priority = self.get_event_priority(v2v_alert['event_type'])
        fusion_priority = fusion_output['priority']
        
        reasoning_parts = []
        
        # Rule 1: High confidence V2V overrides camera fusion
        if v2v_confidence > self.V2V_OVERRIDE_THRESHOLD:
            reasoning_parts.append(
                f"V2V confidence {v2v_confidence:.2f} exceeds override threshold "
                f"{self.V2V_OVERRIDE_THRESHOLD}"
            )
            self.v2v_override_count += 1
            return "V2V", "; ".join(reasoning_parts)
        
        # Rule 2: OEM priority hierarchy
        reasoning_parts.append(
            f"V2V event priority={v2v_priority}, Fusion priority={fusion_priority}"
        )
        
        if v2v_priority > fusion_priority:
            reasoning_parts.append("V2V event has higher OEM priority")
            return "V2V", "; ".join(reasoning_parts)
        elif fusion_priority > v2v_priority:
            reasoning_parts.append("Fusion priority is higher")
            return "CAMERA", "; ".join(reasoning_parts)
        else:
            # Equal priority: use confidence as tie-breaker
            fusion_confidence = fusion_output['final_risk_probability']
            reasoning_parts.append(
                f"Equal priority; confidence tie-breaker: "
                f"V2V={v2v_confidence:.2f}, Fusion={fusion_confidence:.2f}"
            )
            if v2v_confidence > fusion_confidence:
                return "V2V", "; ".join(reasoning_parts)
            else:
                return "CAMERA", "; ".join(reasoning_parts)
    
    def decide_from_fusion(self, fusion_output: Dict) -> Decision:
        """
        Make decision based on fusion output.
        
        Args:
            fusion_output: Validated fusion output
            
        Returns:
            Decision enum
        """
        risk_level = RiskLevel[fusion_output['risk_level']]
        risk_prob = fusion_output['final_risk_probability']
        driver_state = fusion_output['driver_state']
        
        # Safety override: EMERGENCY risk level
        if risk_level == RiskLevel.EMERGENCY:
            self._log("EMERGENCY risk level detected → EMERGENCY_BRAKE")
            return Decision.EMERGENCY_BRAKE
        
        # Driver incapacitated → highest priority
        if driver_state in ['DROWSY', 'DISTRACTED', 'INCAPACITATED']:
            if risk_level in [RiskLevel.CRITICAL, RiskLevel.WARNING]:
                self._log(f"Driver {driver_state} + {risk_level.name} → EMERGENCY_BRAKE")
                return Decision.EMERGENCY_BRAKE
        
        # Critical risk with high probability
        if risk_level == RiskLevel.CRITICAL and risk_prob > 0.85:
            self._log(f"CRITICAL risk with prob={risk_prob:.2f} → EMERGENCY_BRAKE")
            return Decision.EMERGENCY_BRAKE
        
        # Risk level to decision mapping
        if risk_level == RiskLevel.CRITICAL:
            return Decision.HARD_BRAKE
        elif risk_level == RiskLevel.WARNING:
            return Decision.ALERT_ONLY
        elif risk_level == RiskLevel.CAUTION:
            return Decision.INFO
        else:  # SAFE
            return Decision.NO_ACTION
    
    def decide_from_v2v(self, v2v_alert: Dict) -> Decision:
        """
        Make decision based on V2V alert.
        
        Args:
            v2v_alert: Validated V2V alert
            
        Returns:
            Decision enum
        """
        event_type = EventType[v2v_alert['event_type']]
        severity = Severity[v2v_alert['severity']]
        confidence = v2v_alert['confidence']
        
        # Safety override: HIGH severity UNSAFE_OVERTAKE with high confidence
        if (event_type == EventType.UNSAFE_OVERTAKE and 
            severity == Severity.HIGH and 
            confidence > 0.75):
            self._log("HIGH severity UNSAFE_OVERTAKE → EMERGENCY_BRAKE")
            return Decision.EMERGENCY_BRAKE
        
        # COLLISION_IMMINENT always triggers emergency brake
        if event_type == EventType.COLLISION_IMMINENT:
            self._log("COLLISION_IMMINENT detected → EMERGENCY_BRAKE")
            return Decision.EMERGENCY_BRAKE
        
        # DRIVER_INCAPACITATED with medium+ severity
        if event_type == EventType.DRIVER_INCAPACITATED and severity != Severity.LOW:
            self._log("DRIVER_INCAPACITATED detected → EMERGENCY_BRAKE")
            return Decision.EMERGENCY_BRAKE
        
        # PEDESTRIAN or HARD_BRAKING with HIGH severity
        if event_type in [EventType.PEDESTRIAN, EventType.HARD_BRAKING]:
            if severity == Severity.HIGH:
                return Decision.HARD_BRAKE
            elif severity == Severity.MEDIUM:
                return Decision.ALERT_ONLY
        
        # LANE_DEPARTURE
        if event_type == EventType.LANE_DEPARTURE:
            if severity == Severity.HIGH:
                return Decision.ALERT_ONLY
            else:
                return Decision.INFO
        
        # Default
        return Decision.INFO
    
    def build_reasoning(self, decision: Decision, source: str, 
                       fusion_output: Dict, v2v_alert: Optional[Dict],
                       conflict_reasoning: Optional[str] = None) -> str:
        """
        Build detailed reasoning string for ISO 26262 traceability.
        
        Args:
            decision: Final decision
            source: Source of decision (CAMERA/V2V)
            fusion_output: Fusion output
            v2v_alert: V2V alert if present
            conflict_reasoning: Conflict resolution reasoning
            
        Returns:
            Reasoning string
        """
        parts = []
        
        # Source selection
        if conflict_reasoning:
            parts.append(f"Conflict resolved: {conflict_reasoning}")
        else:
            parts.append(f"Single source decision from {source}")
        
        # Fusion details
        if source == "CAMERA" or (source == "V2V" and fusion_output):
            parts.append(
                f"Fusion: risk_level={fusion_output['risk_level']}, "
                f"probability={fusion_output['final_risk_probability']:.3f}, "
                f"priority={fusion_output['priority']}, "
                f"driver_state={fusion_output['driver_state']}"
            )
        
        # V2V details
        if v2v_alert and source == "V2V":
            parts.append(
                f"V2V: event={v2v_alert['event_type']}, "
                f"severity={v2v_alert['severity']}, "
                f"confidence={v2v_alert['confidence']:.3f}"
            )
        
        # Decision mapping
        actions = self.DECISION_ACTION_MAP[decision]
        action_str = ", ".join([a.value for a in actions])
        parts.append(f"Decision: {decision.value} → Actions: [{action_str}]")
        
        # Safety overrides
        if decision == Decision.EMERGENCY_BRAKE:
            self.emergency_brake_count += 1
            parts.append("⚠️ SAFETY OVERRIDE: Emergency braking activated")
        
        return " | ".join(parts)
    
    def make_decision(self, fusion_output: Dict, 
                     v2v_alert: Optional[Dict] = None,
                     current_time: Optional[float] = None) -> DecisionOutput:
        """
        Main decision-making function.
        Converts fusion output and V2V alerts into vehicle command.
        
        Args:
            fusion_output: Dictionary from master fusion engine
            v2v_alert: Optional dictionary from V2V receiver
            current_time: Current system timestamp (uses time.time() if None)
            
        Returns:
            DecisionOutput with command, actions, and reasoning
        """
        self.decision_count += 1
        
        if current_time is None:
            current_time = time.time()
        
        # Step 1: Validate fusion input
        fusion_valid, fusion_errors = self.validate_fusion_input(fusion_output)
        if not fusion_valid:
            raise ValueError(f"Invalid fusion input: {fusion_errors}")
        
        # Step 2: Validate V2V input if present
        v2v_valid = False
        v2v_errors = []
        if v2v_alert:
            v2v_valid, v2v_errors = self.validate_v2v_input(v2v_alert, current_time)
            if not v2v_valid:
                self._log(f"V2V alert invalid, ignoring: {v2v_errors}")
                v2v_alert = None  # Ignore invalid V2V alert
        
        # Step 3: Resolve conflict if both sources present
        source = "CAMERA"
        conflict_reasoning = None
        
        if v2v_alert and v2v_valid:
            source, conflict_reasoning = self.resolve_conflict(fusion_output, v2v_alert)
            self._log(f"Conflict resolution: {source} wins")
        
        # Step 4: Make decision based on winning source
        if source == "V2V" and v2v_alert:
            decision = self.decide_from_v2v(v2v_alert)
            primary_confidence = v2v_alert['confidence']
        else:
            decision = self.decide_from_fusion(fusion_output)
            primary_confidence = fusion_output['final_risk_probability']
        
        # Step 5: Map decision to actions
        actions = self.DECISION_ACTION_MAP[decision]
        action_list = [action.value for action in actions]
        
        # Step 6: Calculate final priority (1-10 scale for OEM)
        if source == "V2V" and v2v_alert:
            priority = self.get_event_priority(v2v_alert['event_type'])
        else:
            # Map fusion priority (1-5) to OEM priority (1-10)
            priority = fusion_output['priority'] * 2
        
        # Step 7: Build reasoning
        reasoning = self.build_reasoning(
            decision, source, fusion_output, v2v_alert, conflict_reasoning
        )
        
        # Step 8: Create input summary
        input_summary = {
            'fusion': {
                'risk_level': fusion_output['risk_level'],
                'probability': fusion_output['final_risk_probability'],
                'priority': fusion_output['priority'],
                'driver_state': fusion_output['driver_state']
            }
        }
        
        if v2v_alert and v2v_valid:
            input_summary['v2v'] = {
                'event_type': v2v_alert['event_type'],
                'severity': v2v_alert['severity'],
                'confidence': v2v_alert['confidence']
            }
        
        # Step 9: Create decision output
        output = DecisionOutput(
            decision=decision.value,
            priority=priority,
            confidence=primary_confidence,
            source=source,
            actions=action_list,
            reasoning=reasoning,
            timestamp=current_time,
            input_summary=input_summary
        )
        
        return output
    
    def get_statistics(self) -> Dict:
        """Get decision engine statistics"""
        return {
            'total_decisions': self.decision_count,
            'emergency_brakes': self.emergency_brake_count,
            'v2v_overrides': self.v2v_override_count,
            'emergency_brake_rate': (
                self.emergency_brake_count / max(1, self.decision_count) * 100
            )
        }


def print_decision(output: DecisionOutput, scenario_name: str):
    """Pretty print decision output"""
    print(f"\n{'='*90}")
    print(f"SCENARIO: {scenario_name}")
    print(f"{'='*90}")
    
    # Priority color coding
    priority_display = f"{output.priority}/10"
    if output.priority >= 8:
        priority_display += " 🔴 CRITICAL"
    elif output.priority >= 5:
        priority_display += " 🟡 HIGH"
    else:
        priority_display += " 🟢 NORMAL"
    
    # Decision with icon
    decision_icons = {
        'EMERGENCY_BRAKE': '🚨',
        'HARD_BRAKE': '⚠️',
        'ALERT_ONLY': '🔔',
        'INFO': 'ℹ️',
        'NO_ACTION': '✓'
    }
    decision_icon = decision_icons.get(output.decision, '')
    
    print(f"\n{decision_icon} DECISION: {output.decision}")
    print(f"Priority:    {priority_display}")
    print(f"Confidence:  {output.confidence:.1%}")
    print(f"Source:      {output.source}")
    print(f"Actions:     {', '.join(output.actions)}")
    print(f"\nInput Summary:")
    print(f"  Fusion:    risk={output.input_summary['fusion']['risk_level']}, "
          f"prob={output.input_summary['fusion']['probability']:.3f}, "
          f"driver={output.input_summary['fusion']['driver_state']}")
    if 'v2v' in output.input_summary:
        v2v = output.input_summary['v2v']
        print(f"  V2V:       event={v2v['event_type']}, "
              f"severity={v2v['severity']}, conf={v2v['confidence']:.3f}")
    
    print(f"\nReasoning:")
    print(f"  {output.reasoning}")
    print(f"\nTimestamp: {output.timestamp}")
    print(f"{'='*90}\n")


def demo():
    """Demonstrate decision engine with various scenarios"""
    print("=" * 90)
    print("DECISION ENGINE - PRODUCTION GRADE DEMO")
    print("Camera-Only 360° ADAS System | ISO 26262 Compliant")
    print("=" * 90)
    
    decision_engine = DecisionEngine()

    current_time = time.time()
    
    # Scenario 1: Emergency from fusion only
    print("\n" + "─" * 90)
    print("TEST CASE 1: Emergency Risk from Camera Fusion")
    print("─" * 90)
    fusion1 = {
        'final_risk_probability': 0.95,
        'risk_level': 'EMERGENCY',
        'priority': 5,
        'driver_state': 'ALERT',
        'explanation': ['High collision probability detected']
    }
    output1 = decision_engine.make_decision(fusion1, current_time=current_time)
    print_decision(output1, "Emergency Risk - Camera Only")
    
    # Scenario 2: V2V override with high confidence
    print("\n" + "─" * 90)
    print("TEST CASE 2: High Confidence V2V Override")
    print("─" * 90)
    fusion2 = {
        'final_risk_probability': 0.60,
        'risk_level': 'WARNING',
        'priority': 3,
        'driver_state': 'ALERT',
        'explanation': ['Moderate risk detected']
    }
    v2v2 = {
        'event_type': 'UNSAFE_OVERTAKE',
        'severity': 'HIGH',
        'confidence': 0.92,
        'ttl': 5.0,
        'timestamp': current_time - 1.0
    }
    output2 = decision_engine.make_decision(fusion2, v2v2, current_time)
    print_decision(output2, "V2V Override - High Confidence Unsafe Overtake")
    
    # Scenario 3: Driver incapacitated
    print("\n" + "─" * 90)
    print("TEST CASE 3: Driver Incapacitated with Critical Risk")
    print("─" * 90)
    fusion3 = {
        'final_risk_probability': 0.78,
        'risk_level': 'CRITICAL',
        'priority': 4,
        'driver_state': 'DROWSY',
        'explanation': ['Driver drowsiness detected', 'Critical obstacle ahead']
    }
    output3 = decision_engine.make_decision(fusion3, current_time=current_time)
    print_decision(output3, "Driver Incapacitated + Critical Risk")
    
    # Scenario 4: Collision imminent from V2V
    print("\n" + "─" * 90)
    print("TEST CASE 4: Collision Imminent V2V Alert")
    print("─" * 90)
    fusion4 = {
        'final_risk_probability': 0.45,
        'risk_level': 'CAUTION',
        'priority': 2,
        'driver_state': 'ALERT',
        'explanation': ['Normal traffic conditions']
    }
    v2v4 = {
        'event_type': 'COLLISION_IMMINENT',
        'severity': 'HIGH',
        'confidence': 0.88,
        'ttl': 3.0,
        'timestamp': current_time - 0.5
    }
    output4 = decision_engine.make_decision(fusion4, v2v4, current_time)
    print_decision(output4, "Collision Imminent - V2V Alert")
    
    # Scenario 5: Priority hierarchy (Pedestrian vs Lane Departure)
    print("\n" + "─" * 90)
    print("TEST CASE 5: OEM Priority Hierarchy Test")
    print("─" * 90)
    fusion5 = {
        'final_risk_probability': 0.55,
        'risk_level': 'WARNING',
        'priority': 2,
        'driver_state': 'ALERT',
        'explanation': ['Lane departure detected']
    }
    v2v5 = {
        'event_type': 'PEDESTRIAN',
        'severity': 'MEDIUM',
        'confidence': 0.75,
        'ttl': 4.0,
        'timestamp': current_time - 0.8
    }
    output5 = decision_engine.make_decision(fusion5, v2v5, current_time)
    print_decision(output5, "Priority Test - Pedestrian vs Lane Departure")
    
    # Scenario 6: Expired TTL (V2V ignored)
    print("\n" + "─" * 90)
    print("TEST CASE 6: Expired V2V TTL - Fallback to Camera")
    print("─" * 90)
    fusion6 = {
        'final_risk_probability': 0.65,
        'risk_level': 'WARNING',
        'priority': 3,
        'driver_state': 'ALERT',
        'explanation': ['Forward collision warning']
    }
    v2v6 = {
        'event_type': 'UNSAFE_OVERTAKE',
        'severity': 'HIGH',
        'confidence': 0.90,
        'ttl': 2.0,
        'timestamp': current_time - 5.0  # Expired
    }
    output6 = decision_engine.make_decision(fusion6, v2v6, current_time)
    print_decision(output6, "Expired V2V TTL - Camera Fallback")
    
    # Scenario 7: Safe conditions
    print("\n" + "─" * 90)
    print("TEST CASE 7: Safe Driving Conditions")
    print("─" * 90)
    fusion7 = {
        'final_risk_probability': 0.15,
        'risk_level': 'SAFE',
        'priority': 1,
        'driver_state': 'ALERT',
        'explanation': ['All systems normal']
    }
    output7 = decision_engine.make_decision(fusion7, current_time=current_time)
    print_decision(output7, "Normal Safe Driving")
    
    # Statistics
    stats = decision_engine.get_statistics()
    print(f"\n{'='*90}")
    print("DECISION ENGINE STATISTICS")
    print(f"{'='*90}")
    print(f"Total Decisions:        {stats['total_decisions']}")
    print(f"Emergency Brakes:       {stats['emergency_brakes']}")
    print(f"V2V Overrides:          {stats['v2v_overrides']}")
    print(f"Emergency Brake Rate:   {stats['emergency_brake_rate']:.1f}%")
    print(f"{'='*90}")
    
    # JSON output example
    print(f"\nOEM JSON OUTPUT EXAMPLE:")
    print(f"{'─'*90}")
    print(output2.to_json())
    print(f"{'─'*90}")




if __name__ == "__main__":
    demo()