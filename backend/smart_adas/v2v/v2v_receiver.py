"""
V2V Receiver Module for ADAS Systems
Compliant with ISO 26262 safety requirements
Camera-only system with deterministic validation and action mapping
"""

import time
from typing import Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class EventType(Enum):
    """Recognized V2V event types"""
    UNSAFE_OVERTAKE = "UNSAFE_OVERTAKE"
    FAST_APPROACH = "FAST_APPROACH"
    DRIVER_INCAPACITATED = "DRIVER_INCAPACITATED"
    UNKNOWN = "UNKNOWN"


class RiskLevel(Enum):
    """Valid risk levels"""
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class ActionType(Enum):
    """Recommended actions for ADAS"""
    BRAKE_ABORT = "BRAKE + ABORT"
    INCREASE_GAP = "INCREASE_GAP"
    DEFENSIVE_MODE = "DEFENSIVE_MODE"
    MONITOR = "MONITOR"


@dataclass
class V2VMessage:
    """Incoming V2V message structure"""
    sender_id: str
    event_type: str
    risk_level: int
    timestamp: float
    ttl: float  # Time-to-live in seconds
    distance_m: float
    relative_velocity_mps: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None


@dataclass
class LocalAlert:
    """Fusion-compatible alert format for local ADAS"""
    alert_id: str
    source: str  # "V2V"
    event_type: EventType
    risk_level: RiskLevel
    priority: int  # 1-10, higher = more urgent
    recommended_action: ActionType
    confidence: float  # 0.0-1.0
    distance_m: float
    relative_velocity_mps: float
    timestamp: float
    explanation: str
    validation_status: Dict[str, bool]


class V2VReceiver:
    """
    V2V Safety Message Receiver with validation and action mapping.
    Deterministic decision logic for ISO 26262 compliance.
    """
    
    # Event to Action mapping (deterministic)
    EVENT_ACTION_MAP = {
        EventType.UNSAFE_OVERTAKE: ActionType.BRAKE_ABORT,
        EventType.FAST_APPROACH: ActionType.INCREASE_GAP,
        EventType.DRIVER_INCAPACITATED: ActionType.DEFENSIVE_MODE,
        EventType.UNKNOWN: ActionType.MONITOR
    }
    
    # Risk level to priority mapping (deterministic)
    RISK_PRIORITY_MAP = {
        RiskLevel.LOW: 3,
        RiskLevel.MEDIUM: 5,
        RiskLevel.HIGH: 8,
        RiskLevel.CRITICAL: 10
    }
    
    def __init__(self, max_message_age_sec: float = 5.0):
        """
        Initialize V2V receiver.
        
        Args:
            max_message_age_sec: Maximum age for messages to be considered valid
        """
        self.max_message_age = max_message_age_sec
        self.received_count = 0
        self.valid_count = 0
        self.invalid_count = 0
    
    def validate_message(self, msg: V2VMessage, current_time: float) -> Tuple[bool, Dict[str, bool]]:
        """
        Validate incoming V2V message with deterministic checks.
        
        Args:
            msg: Incoming V2V message
            current_time: Current system timestamp
            
        Returns:
            Tuple of (is_valid, validation_details)
        """
        validation = {
            'ttl_valid': False,
            'risk_level_valid': False,
            'event_type_valid': False,
            'message_age_valid': False
        }
        
        # Check 1: TTL not expired
        message_age = current_time - msg.timestamp
        time_remaining = msg.ttl - message_age
        validation['ttl_valid'] = time_remaining > 0
        validation['message_age_valid'] = message_age <= self.max_message_age
        
        # Check 2: Risk level is valid (1-4)
        validation['risk_level_valid'] = 1 <= msg.risk_level <= 4
        
        # Check 3: Event type is recognized
        try:
            EventType(msg.event_type)
            validation['event_type_valid'] = True
        except ValueError:
            validation['event_type_valid'] = False
        
        is_valid = all(validation.values())
        return is_valid, validation
    
    def map_event_to_action(self, event_type: EventType) -> ActionType:
        """
        Deterministic mapping from event type to recommended action.
        
        Args:
            event_type: Validated event type
            
        Returns:
            Recommended action for ADAS
        """
        return self.EVENT_ACTION_MAP.get(event_type, ActionType.MONITOR)
    
    def calculate_priority(self, risk_level: RiskLevel, distance_m: float, 
                          relative_velocity_mps: float) -> int:
        """
        Calculate alert priority based on risk level and kinematic factors.
        Deterministic calculation for ISO 26262 traceability.
        
        Args:
            risk_level: Validated risk level
            distance_m: Distance to threat
            relative_velocity_mps: Relative velocity (positive = approaching)
            
        Returns:
            Priority value 1-10
        """
        base_priority = self.RISK_PRIORITY_MAP[risk_level]
        
        # Adjust for distance (closer = higher priority)
        if distance_m < 20:
            distance_modifier = 2
        elif distance_m < 50:
            distance_modifier = 1
        else:
            distance_modifier = 0
        
        # Adjust for closing speed (faster approach = higher priority)
        if relative_velocity_mps > 15:  # > 54 km/h closing speed
            velocity_modifier = 1
        else:
            velocity_modifier = 0
        
        priority = min(10, base_priority + distance_modifier + velocity_modifier)
        return priority
    
    def generate_explanation(self, msg: V2VMessage, event_type: EventType, 
                           action: ActionType, priority: int,
                           validation: Dict[str, bool]) -> str:
        """
        Generate human-readable explanation for ISO 26262 traceability.
        
        Args:
            msg: Original message
            event_type: Validated event type
            action: Recommended action
            priority: Calculated priority
            validation: Validation results
            
        Returns:
            Explanation string
        """
        explanation = (
            f"V2V alert from {msg.sender_id}: {event_type.value} detected at "
            f"{msg.distance_m:.1f}m with relative velocity {msg.relative_velocity_mps:.1f} m/s. "
            f"Risk level: {RiskLevel(msg.risk_level).name}. "
            f"Recommended action: {action.value}. "
            f"Priority {priority}/10 calculated from risk level ({RiskLevel(msg.risk_level).name}), "
            f"proximity ({msg.distance_m:.1f}m), and closing speed ({msg.relative_velocity_mps:.1f} m/s). "
            f"Validation: TTL={validation['ttl_valid']}, Risk={validation['risk_level_valid']}, "
            f"Event={validation['event_type_valid']}, Age={validation['message_age_valid']}."
        )
        return explanation
    
    def process_message(self, msg: V2VMessage, current_time: Optional[float] = None) -> Optional[LocalAlert]:
        """
        Process incoming V2V message and convert to local alert.
        
        Args:
            msg: Incoming V2V message
            current_time: Current system time (uses time.time() if None)
            
        Returns:
            LocalAlert if valid, None if invalid
        """
        self.received_count += 1
        
        if current_time is None:
            current_time = time.time()
        
        # Step 1: Validate message
        is_valid, validation = self.validate_message(msg, current_time)
        
        if not is_valid:
            self.invalid_count += 1
            print(f"❌ REJECTED: Message from {msg.sender_id} failed validation")
            for check, result in validation.items():
                if not result:
                    print(f"   └─ {check}: FAILED")
            return None
        
        self.valid_count += 1
        
        # Step 2: Parse event type
        try:
            event_type = EventType(msg.event_type)
        except ValueError:
            event_type = EventType.UNKNOWN
        
        risk_level = RiskLevel(msg.risk_level)
        
        # Step 3: Map to recommended action
        action = self.map_event_to_action(event_type)
        
        # Step 4: Calculate priority
        priority = self.calculate_priority(risk_level, msg.distance_m, 
                                          msg.relative_velocity_mps)
        
        # Step 5: Calculate confidence (V2V messages have high confidence)
        # Confidence decreases with distance and message age
        base_confidence = 0.95
        distance_factor = max(0.7, 1.0 - (msg.distance_m / 500.0))
        age_factor = max(0.8, 1.0 - ((current_time - msg.timestamp) / msg.ttl))
        confidence = base_confidence * distance_factor * age_factor
        
        # Step 6: Generate explanation
        explanation = self.generate_explanation(msg, event_type, action, 
                                               priority, validation)
        
        # Step 7: Create fusion-compatible local alert
        alert = LocalAlert(
            alert_id=f"V2V_{msg.sender_id}_{int(msg.timestamp * 1000)}",
            source="V2V",
            event_type=event_type,
            risk_level=risk_level,
            priority=priority,
            recommended_action=action,
            confidence=confidence,
            distance_m=msg.distance_m,
            relative_velocity_mps=msg.relative_velocity_mps,
            timestamp=current_time,
            explanation=explanation,
            validation_status=validation
        )
        
        return alert
    
    def get_statistics(self) -> Dict[str, int]:
        """Get receiver statistics"""
        return {
            'received': self.received_count,
            'valid': self.valid_count,
            'invalid': self.invalid_count,
            'rejection_rate': (self.invalid_count / max(1, self.received_count)) * 100
        }


def print_alert(alert: LocalAlert):
    """Print alert with priority and explanation"""
    print(f"\n{'='*80}")
    print(f"🚨 V2V ALERT: {alert.event_type.value}")
    print(f"{'='*80}")
    print(f"Alert ID:      {alert.alert_id}")
    print(f"Priority:      {alert.priority}/10 ({'🔴 CRITICAL' if alert.priority >= 8 else '🟡 HIGH' if alert.priority >= 5 else '🟢 NORMAL'})")
    print(f"Risk Level:    {alert.risk_level.name}")
    print(f"Action:        {alert.recommended_action.value}")
    print(f"Confidence:    {alert.confidence:.2%}")
    print(f"Distance:      {alert.distance_m:.1f}m")
    print(f"Rel. Velocity: {alert.relative_velocity_mps:.1f} m/s ({alert.relative_velocity_mps * 3.6:.1f} km/h)")
    print(f"\nExplanation:")
    print(f"  {alert.explanation}")
    print(f"{'='*80}\n")


def demo():
    """Demonstrate V2V receiver with simulated incoming events"""
    print("=" * 80)
    print("V2V RECEIVER MODULE - DEMO")
    print("ISO 26262 Compliant | Camera-Only ADAS System")
    print("=" * 80)
    
    receiver = V2VReceiver(max_message_age_sec=5.0)
    current_time = time.time()
    
    # Simulated incoming V2V messages
    test_messages = [
        V2VMessage(
            sender_id="VEH_A123",
            event_type="UNSAFE_OVERTAKE",
            risk_level=4,
            timestamp=current_time - 1.0,
            ttl=3.0,
            distance_m=15.5,
            relative_velocity_mps=22.2,  # 80 km/h closing speed
            latitude=37.7749,
            longitude=-122.4194
        ),
        V2VMessage(
            sender_id="VEH_B456",
            event_type="FAST_APPROACH",
            risk_level=3,
            timestamp=current_time - 0.5,
            ttl=4.0,
            distance_m=45.0,
            relative_velocity_mps=18.0,  # 65 km/h closing speed
        ),
        V2VMessage(
            sender_id="VEH_C789",
            event_type="DRIVER_INCAPACITATED",
            risk_level=4,
            timestamp=current_time - 2.0,
            ttl=5.0,
            distance_m=80.0,
            relative_velocity_mps=5.0,
        ),
        V2VMessage(
            sender_id="VEH_D012",
            event_type="UNSAFE_OVERTAKE",
            risk_level=2,
            timestamp=current_time - 6.0,  # Too old
            ttl=3.0,
            distance_m=100.0,
            relative_velocity_mps=10.0,
        ),
        V2VMessage(
            sender_id="VEH_E345",
            event_type="INVALID_EVENT",  # Invalid event type
            risk_level=3,
            timestamp=current_time - 0.5,
            ttl=4.0,
            distance_m=30.0,
            relative_velocity_mps=15.0,
        ),
        V2VMessage(
            sender_id="VEH_F678",
            event_type="FAST_APPROACH",
            risk_level=5,  # Invalid risk level (out of range)
            timestamp=current_time - 1.0,
            ttl=4.0,
            distance_m=25.0,
            relative_velocity_mps=20.0,
        ),
    ]
    
    print(f"\nProcessing {len(test_messages)} simulated V2V messages...\n")
    
    valid_alerts = []
    for i, msg in enumerate(test_messages, 1):
        print(f"[Message {i}/{len(test_messages)}] From: {msg.sender_id}, Event: {msg.event_type}")
        alert = receiver.process_message(msg, current_time)
        
        if alert:
            valid_alerts.append(alert)
            print_alert(alert)
        else:
            print()
    
    # Print statistics
    stats = receiver.get_statistics()
    print(f"\n{'='*80}")
    print("RECEIVER STATISTICS")
    print(f"{'='*80}")
    print(f"Total Received:    {stats['received']}")
    print(f"Valid Messages:    {stats['valid']}")
    print(f"Invalid Messages:  {stats['invalid']}")
    print(f"Rejection Rate:    {stats['rejection_rate']:.1f}%")
    print(f"{'='*80}")
    
    # Demonstrate fusion-compatible output
    print("\nFUSION-COMPATIBLE ALERT FORMAT (for sensor fusion module):")
    print("-" * 80)
    if valid_alerts:
        alert = valid_alerts[0]
        fusion_data = {
            'source': alert.source,
            'alert_id': alert.alert_id,
            'priority': alert.priority,
            'confidence': alert.confidence,
            'event_type': alert.event_type.value,
            'recommended_action': alert.recommended_action.value,
            'distance_m': alert.distance_m,
            'relative_velocity_mps': alert.relative_velocity_mps,
            'timestamp': alert.timestamp
        }
        print(f"{fusion_data}")
    print("-" * 80)


if __name__ == "__main__":
    demo()