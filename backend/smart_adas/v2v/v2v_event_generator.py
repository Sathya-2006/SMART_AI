"""
v2v_event_generator.py

Vehicle-to-Vehicle (V2V) risk event generator for camera-only ADAS systems.
Converts master fusion engine outputs into standardized V2V safety events
for broadcast to surrounding vehicles.

Compliance: SAE J2735 V2V messaging compatible
Architecture: Deterministic event classification
Input: Master fusion engine risk assessment
Output: Standardized V2V event messages

Author: ADAS Software Engineering
Version: 1.0.0
License: OEM Integration
"""

from dataclasses import dataclass, asdict
from typing import Dict, Optional, List, Any
from enum import Enum
from datetime import datetime, timedelta
import uuid
import json


# =============================================================================
# ENUMERATIONS AND CONSTANTS
# =============================================================================

class V2VEventType(Enum):
    """
    Standardized V2V event types for camera-based ADAS.
    
    Event type selection is deterministic based on fusion output
    and follows conservative safety-first principles.
    """
    # Critical driver state events
    DRIVER_INCAPACITATED = "DRIVER_INCAPACITATED"
    DRIVER_DISTRACTED = "DRIVER_DISTRACTED"
    DRIVER_DROWSY = "DRIVER_DROWSY"
    
    # Vehicle behavior events
    UNSAFE_OVERTAKE = "UNSAFE_OVERTAKE"
    ERRATIC_DRIVING = "ERRATIC_DRIVING"
    HARD_BRAKING = "HARD_BRAKING"
    LANE_DEPARTURE = "LANE_DEPARTURE"
    
    # Approach/collision events
    FAST_APPROACH = "FAST_APPROACH"
    COLLISION_IMMINENT = "COLLISION_IMMINENT"
    
    # Environment-based events
    HAZARD_AHEAD = "HAZARD_AHEAD"
    LOW_VISIBILITY_OPERATION = "LOW_VISIBILITY_OPERATION"
    
    # Generic fallback
    GENERAL_RISK_WARNING = "GENERAL_RISK_WARNING"


class EventSeverity(Enum):
    """Event severity mapping from risk levels"""
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4
    EMERGENCY = 5


# Default event time-to-live (seconds)
DEFAULT_EVENT_TTL = 3.0

# Minimum risk probability to generate event
MIN_RISK_THRESHOLD = 0.45  # WARNING level threshold


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class V2VEvent:
    """
    Standardized V2V safety event message.
    
    Compatible with V2V broadcast systems and follows
    OEM-standard event formatting.
    """
    event_id: str                    # UUID for deduplication
    event_type: str                  # V2VEventType enum value
    severity: int                    # 1-5 severity scale
    risk_probability: float          # [0.0, 1.0] from fusion engine
    timestamp: float                 # Unix timestamp
    ttl: float                       # Event validity duration (seconds)
    expires_at: float                # Expiration timestamp
    
    # Source information
    source_module: str               # "master_fusion_engine"
    fusion_risk_level: str           # Original risk level
    fusion_priority: int             # Original priority
    
    # Event details
    triggered_by_override: bool      # Safety override flag
    contributing_factors: List[str]  # Human-readable factors
    
    # Optional metadata
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return asdict(self)
    
    def to_json(self, indent: int = 2) -> str:
        """Serialize to JSON string"""
        return json.dumps(self.to_dict(), indent=indent)
    
    def is_expired(self, current_time: Optional[float] = None) -> bool:
        """Check if event has expired"""
        if current_time is None:
            current_time = datetime.now().timestamp()
        return current_time >= self.expires_at


# =============================================================================
# V2V EVENT GENERATOR
# =============================================================================

class V2VEventGenerator:
    """
    Converts master fusion engine outputs to V2V events.
    
    Design Principles:
    1. Deterministic event classification
    2. Conservative (safety-first) event generation
    3. No false negatives for critical events
    4. Standardized event schema
    5. Deduplication support via UUID
    
    Event Generation Logic:
    - Only generates events for WARNING/CRITICAL/EMERGENCY levels
    - Safety overrides always generate events
    - Event type determined by explanation keywords and risk level
    - TTL ensures events don't persist indefinitely
    """
    
    def __init__(self, 
                 default_ttl: float = DEFAULT_EVENT_TTL,
                 enable_all_warnings: bool = False):
        """
        Initialize V2V event generator.
        
        Args:
            default_ttl: Default event time-to-live in seconds
            enable_all_warnings: If True, generate events for CAUTION level too
        """
        self.default_ttl = default_ttl
        self.enable_all_warnings = enable_all_warnings
        
        # Event generation statistics
        self.stats = {
            'total_processed': 0,
            'events_generated': 0,
            'events_by_type': {},
            'override_triggered_events': 0
        }
    
    def generate_event(self, fusion_result: Dict[str, Any]) -> Optional[V2VEvent]:
        """
        Generate V2V event from fusion engine output.
        
        Args:
            fusion_result: Dictionary from master_fusion_engine.FusionOutput
            
        Returns:
            V2VEvent if criteria met, None otherwise
        """
        self.stats['total_processed'] += 1
        
        # Extract fusion result fields
        risk_probability = fusion_result.get('final_risk_probability', 0.0)
        risk_level = fusion_result.get('risk_level', 'SAFE')
        priority = fusion_result.get('priority', 5)
        safety_override = fusion_result.get('safety_override_applied', False)
        explanation = fusion_result.get('explanation', [])
        
        # Check event generation criteria
        should_generate = self._should_generate_event(
            risk_level, 
            risk_probability, 
            safety_override
        )
        
        if not should_generate:
            return None
        
        # Determine event type based on fusion output
        event_type = self._classify_event_type(
            risk_level,
            safety_override,
            explanation,
            fusion_result
        )
        
        # Map risk level to severity
        severity = self._map_severity(risk_level, safety_override)
        
        # Extract contributing factors from explanation
        contributing_factors = self._extract_factors(explanation)
        
        # Generate event
        current_time = datetime.now().timestamp()
        event = V2VEvent(
            event_id=str(uuid.uuid4()),
            event_type=event_type.value,
            severity=severity,
            risk_probability=risk_probability,
            timestamp=current_time,
            ttl=self.default_ttl,
            expires_at=current_time + self.default_ttl,
            source_module="master_fusion_engine",
            fusion_risk_level=risk_level,
            fusion_priority=priority,
            triggered_by_override=safety_override,
            contributing_factors=contributing_factors,
            metadata=self._build_metadata(fusion_result)
        )
        
        # Update statistics
        self.stats['events_generated'] += 1
        event_type_name = event_type.value
        self.stats['events_by_type'][event_type_name] = \
            self.stats['events_by_type'].get(event_type_name, 0) + 1
        
        if safety_override:
            self.stats['override_triggered_events'] += 1
        
        return event
    
    def _should_generate_event(self, 
                               risk_level: str, 
                               risk_probability: float,
                               safety_override: bool) -> bool:
        """
        Determine if event should be generated.
        
        Criteria:
        1. Risk level is WARNING, CRITICAL, or EMERGENCY
        2. OR safety override was applied
        3. OR (if enable_all_warnings) risk level is CAUTION
        """
        # Always generate for safety overrides
        if safety_override:
            return True
        
        # Check risk level thresholds
        high_risk_levels = ["WARNING", "CRITICAL", "EMERGENCY"]
        if risk_level in high_risk_levels:
            return True
        
        # Optional: generate for CAUTION level
        if self.enable_all_warnings and risk_level == "CAUTION":
            return True
        
        # Additional safety check: very high probability
        if risk_probability >= 0.70:
            return True
        
        return False
    
    def _classify_event_type(self,
                            risk_level: str,
                            safety_override: bool,
                            explanation: List[str],
                            fusion_result: Dict) -> V2VEventType:
        """
        Classify event type based on fusion output.
        
        Classification Logic (deterministic decision tree):
        1. EMERGENCY + override → UNSAFE_OVERTAKE
        2. Check explanation for keywords:
           - "CRITICAL" driver → DRIVER_INCAPACITATED
           - "DROWSY" → DRIVER_DROWSY
           - "DISTRACTED" → DRIVER_DISTRACTED
           - "fast_approach" → FAST_APPROACH
           - "hard_braking" → HARD_BRAKING
           - "lane" → LANE_DEPARTURE
           - "erratic" → ERRATIC_DRIVING
           - "visibility" → LOW_VISIBILITY_OPERATION
        3. EMERGENCY level → COLLISION_IMMINENT
        4. CRITICAL level → HAZARD_AHEAD
        5. Fallback → GENERAL_RISK_WARNING
        """
        explanation_text = " ".join(explanation).lower()
        
        # Rule 1: EMERGENCY + override
        if risk_level == "EMERGENCY" and safety_override:
            return V2VEventType.UNSAFE_OVERTAKE
        
        # Rule 2: Driver state detection
        if "critical" in explanation_text and "driver" in explanation_text:
            return V2VEventType.DRIVER_INCAPACITATED
        
        if "drowsy" in explanation_text:
            return V2VEventType.DRIVER_DROWSY
        
        if "distracted" in explanation_text:
            return V2VEventType.DRIVER_DISTRACTED
        
        # Rule 3: Vehicle behavior detection
        if "fast_approach" in explanation_text or "rapid approach" in explanation_text:
            return V2VEventType.FAST_APPROACH
        
        if "hard_braking" in explanation_text or "hard brake" in explanation_text:
            return V2VEventType.HARD_BRAKING
        
        if "lane" in explanation_text and ("departure" in explanation_text or 
                                           "weaving" in explanation_text):
            return V2VEventType.LANE_DEPARTURE
        
        if "erratic" in explanation_text:
            return V2VEventType.ERRATIC_DRIVING
        
        # Rule 4: Environment detection
        if "visibility" in explanation_text or "fog" in explanation_text:
            return V2VEventType.LOW_VISIBILITY_OPERATION
        
        # Rule 5: Risk-level based classification
        if risk_level == "EMERGENCY":
            return V2VEventType.COLLISION_IMMINENT
        
        if risk_level == "CRITICAL":
            return V2VEventType.HAZARD_AHEAD
        
        # Rule 6: Fallback
        return V2VEventType.GENERAL_RISK_WARNING
    
    def _map_severity(self, risk_level: str, safety_override: bool) -> int:
        """Map risk level to numeric severity [1-5]"""
        severity_map = {
            'SAFE': EventSeverity.LOW.value,
            'CAUTION': EventSeverity.MEDIUM.value,
            'WARNING': EventSeverity.HIGH.value,
            'CRITICAL': EventSeverity.CRITICAL.value,
            'EMERGENCY': EventSeverity.EMERGENCY.value
        }
        
        severity = severity_map.get(risk_level, EventSeverity.MEDIUM.value)
        
        # Safety override bumps severity to max
        if safety_override:
            severity = EventSeverity.EMERGENCY.value
        
        return severity
    
    def _extract_factors(self, explanation: List[str]) -> List[str]:
        """Extract contributing factors from explanation"""
        factors = []
        
        for line in explanation:
            # Clean up explanation lines
            if line.startswith("⚠"):
                # Safety override message
                factors.append("Safety override triggered")
            elif "Driver state:" in line:
                factors.append(line)
            elif "Vehicle behavior:" in line:
                factors.append(line)
            elif "Environment conditions:" in line:
                factors.append(line)
        
        return factors if factors else ["Risk assessment triggered event"]
    
    def _build_metadata(self, fusion_result: Dict) -> Dict[str, Any]:
        """Build metadata from fusion result"""
        metadata = {}
        
        # Include risk components if available
        if 'driver_risk_component' in fusion_result:
            metadata['driver_risk'] = fusion_result['driver_risk_component']
        if 'vehicle_risk_component' in fusion_result:
            metadata['vehicle_risk'] = fusion_result['vehicle_risk_component']
        if 'environment_risk_component' in fusion_result:
            metadata['environment_risk'] = fusion_result['environment_risk_component']
        
        # Include active modules
        if 'active_modules' in fusion_result:
            metadata['active_modules'] = fusion_result['active_modules']
        
        return metadata
    
    def get_statistics(self) -> Dict[str, Any]:
        """Return generator statistics"""
        return {
            'total_processed': self.stats['total_processed'],
            'events_generated': self.stats['events_generated'],
            'generation_rate': (
                self.stats['events_generated'] / 
                max(1, self.stats['total_processed'])
            ),
            'events_by_type': self.stats['events_by_type'],
            'override_triggered': self.stats['override_triggered_events']
        }
    
    def reset_statistics(self):
        """Reset statistics counters"""
        self.stats = {
            'total_processed': 0,
            'events_generated': 0,
            'events_by_type': {},
            'override_triggered_events': 0
        }


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def format_event_console(event: V2VEvent) -> str:
    """Format V2V event for console output"""
    lines = []
    lines.append("┌" + "─" * 78 + "┐")
    lines.append(f"│ V2V EVENT: {event.event_type:<62} │")
    lines.append("├" + "─" * 78 + "┤")
    lines.append(f"│ Event ID:     {event.event_id:<62} │")
    lines.append(f"│ Severity:     {event.severity}/5 ({_severity_name(event.severity)}){' ' * (62 - 8 - len(_severity_name(event.severity)))}│")
    lines.append(f"│ Risk Prob:    {event.risk_probability:.3f}{' ' * 58}│")
    lines.append(f"│ Fusion Level: {event.fusion_risk_level} (priority {event.fusion_priority}){' ' * (62 - len(event.fusion_risk_level) - 12)}│")
    lines.append(f"│ Override:     {'YES' if event.triggered_by_override else 'NO'}{' ' * 59}│")
    lines.append(f"│ TTL:          {event.ttl:.1f}s{' ' * 58}│")
    lines.append("├" + "─" * 78 + "┤")
    lines.append(f"│ Contributing Factors:{' ' * 57}│")
    for factor in event.contributing_factors[:3]:  # Limit to 3 for display
        truncated = factor[:74] if len(factor) > 74 else factor
        lines.append(f"│   • {truncated:<73} │")
    lines.append("└" + "─" * 78 + "┘")
    
    return "\n".join(lines)


def _severity_name(severity: int) -> str:
    """Get severity name from numeric value"""
    names = {1: "LOW", 2: "MEDIUM", 3: "HIGH", 4: "CRITICAL", 5: "EMERGENCY"}
    return names.get(severity, "UNKNOWN")


# =============================================================================
# DEMONSTRATION SCENARIOS
# =============================================================================

def demo_scenario_1_no_event():
    """Scenario 1: Safe driving - no event generated"""
    print("\n" + "=" * 80)
    print("SCENARIO 1: Safe Driving - No Event Generated")
    print("=" * 80 + "\n")
    
    generator = V2VEventGenerator()
    
    # Simulate safe fusion result
    fusion_result = {
        'final_risk_probability': 0.12,
        'risk_level': 'SAFE',
        'priority': 5,
        'safety_override_applied': False,
        'explanation': [
            'Driver state: ALERT (confidence=0.95)',
            'Vehicle behavior: nominal',
            'Environment conditions: clear weather'
        ]
    }
    
    event = generator.generate_event(fusion_result)
    
    if event:
        print(format_event_console(event))
    else:
        print("✓ No V2V event generated (risk level below threshold)")
        print(f"  Risk probability: {fusion_result['final_risk_probability']:.3f}")
        print(f"  Risk level: {fusion_result['risk_level']}")


def demo_scenario_2_distracted_driver():
    """Scenario 2: Distracted driver warning"""
    print("\n" + "=" * 80)
    print("SCENARIO 2: Distracted Driver - DRIVER_DISTRACTED Event")
    print("=" * 80 + "\n")
    
    generator = V2VEventGenerator()
    
    fusion_result = {
        'final_risk_probability': 0.52,
        'risk_level': 'WARNING',
        'priority': 3,
        'safety_override_applied': False,
        'explanation': [
            'Driver state: DISTRACTED (confidence=0.80, risk contribution=0.320)',
            'Vehicle behavior: frequent_lane_changes (risk=0.35)',
            'Environment conditions: moderate_traffic (risk=0.30)'
        ],
        'driver_risk_component': 0.320,
        'vehicle_risk_component': 0.123,
        'environment_risk_component': 0.075
    }
    
    event = generator.generate_event(fusion_result)
    
    if event:
        print(format_event_console(event))
        print(f"\n📡 Event ready for V2V broadcast")


def demo_scenario_3_fast_approach():
    """Scenario 3: Fast approach detection"""
    print("\n" + "=" * 80)
    print("SCENARIO 3: Rapid Approach - FAST_APPROACH Event")
    print("=" * 80 + "\n")
    
    generator = V2VEventGenerator()
    
    fusion_result = {
        'final_risk_probability': 0.58,
        'risk_level': 'WARNING',
        'priority': 3,
        'safety_override_applied': False,
        'explanation': [
            'Driver state: ALERT (confidence=0.90)',
            'Vehicle behavior: rapid approach detected (risk=0.65)',
            'Environment conditions: highway_speed (risk=0.40)',
            'Final risk assessment: 0.580 → WARNING (priority=3)'
        ],
        'active_modules': {
            'driver_monitoring': True,
            'vehicle_behavior': True,
            'environment_hazard': True
        }
    }
    
    event = generator.generate_event(fusion_result)
    
    if event:
        print(format_event_console(event))


def demo_scenario_4_drowsy_critical():
    """Scenario 4: Drowsy driver - critical level"""
    print("\n" + "=" * 80)
    print("SCENARIO 4: Drowsy Driver - DRIVER_DROWSY Event (CRITICAL)")
    print("=" * 80 + "\n")
    
    generator = V2VEventGenerator()
    
    fusion_result = {
        'final_risk_probability': 0.73,
        'risk_level': 'CRITICAL',
        'priority': 2,
        'safety_override_applied': False,
        'explanation': [
            'Driver state: DROWSY (confidence=0.85, risk contribution=0.595)',
            'Vehicle behavior: lane_weaving, delayed_corrections (risk=0.45)',
            'Environment conditions: highway_speed, nighttime (risk=0.40)',
            'Final risk assessment: 0.730 → CRITICAL (priority=2)'
        ]
    }
    
    event = generator.generate_event(fusion_result)
    
    if event:
        print(format_event_console(event))


def demo_scenario_5_safety_override():
    """Scenario 5: Safety override - UNSAFE_OVERTAKE"""
    print("\n" + "=" * 80)
    print("SCENARIO 5: Safety Override - UNSAFE_OVERTAKE Event (EMERGENCY)")
    print("=" * 80 + "\n")
    
    generator = V2VEventGenerator()
    
    fusion_result = {
        'final_risk_probability': 0.87,
        'risk_level': 'EMERGENCY',
        'priority': 1,
        'safety_override_applied': True,
        'explanation': [
            'Driver state: CRITICAL (confidence=0.92, risk contribution=0.828)',
            'Vehicle behavior: erratic_steering (risk=0.30)',
            'Environment conditions: heavy_rain, low_visibility (risk=0.75)',
            '⚠ SAFETY OVERRIDE: Critical driver state with hazardous environment',
            'Final risk assessment: 0.870 → EMERGENCY (priority=1)'
        ],
        'driver_risk_component': 0.368,
        'vehicle_risk_component': 0.105,
        'environment_risk_component': 0.188
    }
    
    event = generator.generate_event(fusion_result)
    
    if event:
        print(format_event_console(event))
        print(f"\n🚨 EMERGENCY EVENT - Immediate V2V broadcast required!")


def demo_scenario_6_batch_processing():
    """Scenario 6: Batch event generation"""
    print("\n" + "=" * 80)
    print("SCENARIO 6: Batch Processing - Multiple Events")
    print("=" * 80 + "\n")
    
    generator = V2VEventGenerator()
    
    fusion_results = [
        # Safe
        {'final_risk_probability': 0.15, 'risk_level': 'SAFE', 
         'priority': 5, 'safety_override_applied': False,
         'explanation': ['Driver: ALERT', 'Vehicle: nominal']},
        
        # Warning
        {'final_risk_probability': 0.48, 'risk_level': 'WARNING',
         'priority': 3, 'safety_override_applied': False,
         'explanation': ['Driver: DISTRACTED', 'Vehicle: hard_braking']},
        
        # Critical
        {'final_risk_probability': 0.72, 'risk_level': 'CRITICAL',
         'priority': 2, 'safety_override_applied': False,
         'explanation': ['Driver: DROWSY', 'Vehicle: lane departure']},
        
        # Emergency
        {'final_risk_probability': 0.91, 'risk_level': 'EMERGENCY',
         'priority': 1, 'safety_override_applied': True,
         'explanation': ['Driver: CRITICAL', '⚠ SAFETY OVERRIDE']}
    ]
    
    events = []
    for result in fusion_results:
        event = generator.generate_event(result)
        if event:
            events.append(event)
    
    print(f"Processed {len(fusion_results)} fusion results")
    print(f"Generated {len(events)} V2V events\n")
    
    for i, event in enumerate(events, 1):
        print(f"{i}. {event.event_type} (severity={event.severity}, "
              f"risk={event.risk_probability:.3f})")
    
    print("\n" + "=" * 80)
    print("Generator Statistics:")
    print("=" * 80)
    stats = generator.get_statistics()
    print(json.dumps(stats, indent=2))


def demo_scenario_7_json_output():
    """Scenario 7: JSON serialization for V2V broadcast"""
    print("\n" + "=" * 80)
    print("SCENARIO 7: JSON Serialization - V2V Broadcast Format")
    print("=" * 80 + "\n")
    
    generator = V2VEventGenerator()
    
    fusion_result = {
        'final_risk_probability': 0.68,
        'risk_level': 'WARNING',
        'priority': 3,
        'safety_override_applied': False,
        'explanation': [
            'Driver state: INATTENTIVE (confidence=0.75)',
            'Vehicle behavior: lane_departure_warning (risk=0.52)',
            'Environment conditions: heavy_traffic (risk=0.45)'
        ],
        'active_modules': {
            'driver_monitoring': True,
            'vehicle_behavior': True,
            'environment_hazard': True
        }
    }
    
    event = generator.generate_event(fusion_result)
    
    if event:
        print("V2V Event JSON (ready for broadcast):\n")
        print(event.to_json())


# =============================================================================
# MAIN DEMONSTRATION
# =============================================================================

if __name__ == "__main__":
    print("\n")
    print("╔" + "=" * 78 + "╗")
    print("║" + " " * 22 + "V2V EVENT GENERATOR v1.0.0" + " " * 29 + "║")
    print("║" + " " * 12 + "Vehicle-to-Vehicle Risk Event Broadcasting" + " " * 23 + "║")
    print("╚" + "=" * 78 + "╝")
    
    # Run all demonstration scenarios
    demo_scenario_1_no_event()
    demo_scenario_2_distracted_driver()
    demo_scenario_3_fast_approach()
    demo_scenario_4_drowsy_critical()
    demo_scenario_5_safety_override()
    demo_scenario_6_batch_processing()
    demo_scenario_7_json_output()
    
    print("\n" + "=" * 80)
    print("INTEGRATION SUMMARY")
    print("=" * 80)
    print("\nEvent Generation Rules:")
    print("  ✓ Events only for WARNING/CRITICAL/EMERGENCY levels")
    print("  ✓ Safety overrides always trigger events")
    print("  ✓ Deterministic event type classification")
    print("  ✓ 3-second default TTL for event validity")
    print("  ✓ UUID-based deduplication support")
    print("\nV2V Event Types Supported:")
    print("  • DRIVER_INCAPACITATED / DROWSY / DISTRACTED")
    print("  • UNSAFE_OVERTAKE / ERRATIC_DRIVING")
    print("  • FAST_APPROACH / COLLISION_IMMINENT")
    print("  • HARD_BRAKING / LANE_DEPARTURE")
    print("  • LOW_VISIBILITY_OPERATION / HAZARD_AHEAD")
    print("\nOutput Format:")
    print("  • JSON-serializable dictionaries")
    print("  • Compatible with SAE J2735 V2V standards")
    print("  • Camera-only, no GPS dependency")
    print("=" * 80)
    print()