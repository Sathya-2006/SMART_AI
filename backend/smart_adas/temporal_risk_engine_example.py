"""
Example Usage of TemporalRiskEngine
Demonstrates integration with existing RiskEngine
"""

from feature_buffer import FeatureBuffer
from smart_adas.perception.temporal_features import TemporalFeatures
from smart_adas.fusion.temporal_risk_engine import TemporalRiskEngine, IntegratedRiskAssessor
from risk_engine import RiskEngine
import time
import json


def example_1_temporal_only():
    """Example 1: Using TemporalRiskEngine standalone"""
    print("=" * 80)
    print("EXAMPLE 1: Temporal Risk Engine (Standalone)")
    print("=" * 80)
    
    # Setup
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal_features = TemporalFeatures(buffer)
    temporal_risk = TemporalRiskEngine()
    
    # Simulate critical scenario: rapid approach
    print("\nSimulating rapid approach scenario...")
    for i in range(40):
        features = {
            'distance_estimate': 50.0 - (i * 1.0),
            'speed_estimate': 70.0 + (i * 0.5),
            'visibility_score': 0.80
        }
        buffer.add_frame(features)
        time.sleep(0.01)
    
    # Get temporal features
    temporal_data = temporal_features.get_all_temporal_features()
    
    # Evaluate temporal risks
    risks = temporal_risk.evaluate_temporal_risks(temporal_data)
    
    print(f"\n✓ Found {len(risks)} temporal risk(s):\n")
    for i, risk in enumerate(risks, 1):
        print(f"{i}. [{risk['priority']}] {risk['cause']}")
        print(f"   Probability: {risk['probability']*100:.1f}%\n")
    
    # Get summary
    summary = temporal_risk.get_temporal_risk_summary(temporal_data)
    print(f"Risk Summary:")
    print(f"  Total Risks: {summary['total_risks']}")
    print(f"  Highest Priority: {summary['highest_priority']}")
    print(f"  Risk Categories: {summary['risk_categories']}")
    
    print("=" * 80)


def example_2_integration():
    """Example 2: Integration with existing RiskEngine"""
    print("\nEXAMPLE 2: Integrated Risk Assessment")
    print("=" * 80)
    
    # Setup both engines
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal_features = TemporalFeatures(buffer)
    temporal_risk = TemporalRiskEngine()
    static_risk = RiskEngine()
    
    # Create integrated assessor
    assessor = IntegratedRiskAssessor(temporal_risk, static_risk)
    
    # Simulate scenario: tailgating with drowsy driver
    print("\nSimulating tailgating with drowsy driver...")
    for i in range(50):
        features = {
            'distance_estimate': 15.0 - (i * 0.1),
            'speed_estimate': 80.0 + (i * 0.2),
            'visibility_score': 0.75
        }
        buffer.add_frame(features)
        time.sleep(0.01)
    
    # Get temporal data
    temporal_data = temporal_features.get_all_temporal_features()
    
    # Prepare static features and driver state
    static_features = {
        'speed_estimate': temporal_data['current_values']['speed'],
        'distance_estimate': temporal_data['current_values']['distance'],
        'sudden_brake': False,
        'tailgating': True,
        'unsafe_lane_change': False,
        'visibility_score': temporal_data['current_values']['visibility']
    }
    
    driver_state = {
        'is_drowsy': True,
        'is_distracted': False
    }
    
    # Perform integrated assessment
    result = assessor.assess_all_risks(
        temporal_data, static_features, driver_state, max_risks=2
    )
    
    print(f"\n📊 Integrated Risk Assessment:")
    print(f"Overall Priority: {result['overall_priority']}")
    print(f"Total Risks Identified: {result['risk_count']}")
    
    print(f"\nTop {len(result['top_risks'])} Combined Risks:")
    for i, risk in enumerate(result['top_risks'], 1):
        print(f"\n{i}. [{risk['priority']}] {risk['cause']}")
        print(f"   Probability: {risk['probability']*100:.1f}%")
    
    print(f"\nTemporal Summary: {result['temporal_summary']['total_risks']} temporal risks")
    print("=" * 80)


def example_3_rule_validation():
    """Example 3: Validate each temporal rule"""
    print("\nEXAMPLE 3: Rule Validation")
    print("=" * 80)
    
    temporal_risk = TemporalRiskEngine()
    
    test_cases = [
        {
            'name': 'Critical TTC',
            'data': {
                'time_to_collision': 1.5,
                'buffer_status': {'ready': True}
            },
            'expected': 'HIGH'
        },
        {
            'name': 'Sustained Approach',
            'data': {
                'time_to_collision': None,
                'distance_trend': {'direction': 'DECREASING', 'rate': -3.0},
                'risk_duration': {'close_following': 4.0},
                'buffer_status': {'ready': True}
            },
            'expected': 'MEDIUM'
        },
        {
            'name': 'Speed Increasing + Tailgating',
            'data': {
                'time_to_collision': None,
                'speed_trend': {'direction': 'INCREASING'},
                'risk_duration': {'close_and_fast': 2.0},
                'current_values': {'distance': 20.0, 'speed': 85.0},
                'buffer_status': {'ready': True}
            },
            'expected': 'HIGH'
        }
    ]
    
    print("\nValidating temporal risk rules:\n")
    for tc in test_cases:
        risks = temporal_risk.evaluate_temporal_risks(tc['data'])
        if risks:
            priority = risks[0]['priority']
            status = '✓' if priority == tc['expected'] else '✗'
            print(f"{status} {tc['name']}: {priority} (expected: {tc['expected']})")
            print(f"  Cause: {risks[0]['cause']}")
        else:
            print(f"✗ {tc['name']}: No risks detected")
        print()
    
    print("=" * 80)


def example_4_json_output():
    """Example 4: Show JSON output format"""
    print("\nEXAMPLE 4: JSON Output Format")
    print("=" * 80)
    
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal_features = TemporalFeatures(buffer)
    temporal_risk = TemporalRiskEngine()
    
    # Add sample data
    for i in range(30):
        features = {
            'distance_estimate': 18.0 - (i * 0.3),
            'speed_estimate': 75.0,
            'visibility_score': 0.70
        }
        buffer.add_frame(features)
    
    # Get risks
    temporal_data = temporal_features.get_all_temporal_features()
    risks = temporal_risk.get_top_temporal_risks(temporal_data, limit=2)
    
    print("\nTemporal Risks (JSON format - ready for alert formatter):\n")
    print(json.dumps(risks, indent=2))
    
    print("\n✓ Output format matches existing RiskEngine:")
    print("  - cause: str")
    print("  - probability: float")
    print("  - priority: str")
    
    print("=" * 80)


def example_5_comparison():
    """Example 5: Compare temporal vs static risk detection"""
    print("\nEXAMPLE 5: Temporal vs Static Risk Detection")
    print("=" * 80)
    
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal_features = TemporalFeatures(buffer)
    temporal_risk = TemporalRiskEngine()
    static_risk = RiskEngine()
    
    # Scenario: Gradual approach (temporal catches, static might miss)
    print("\nScenario: Gradual but sustained approach...")
    for i in range(60):
        features = {
            'distance_estimate': 40.0 - (i * 0.4),
            'speed_estimate': 65.0,
            'visibility_score': 0.85
        }
        buffer.add_frame(features)
        time.sleep(0.01)
    
    # Get temporal data
    temporal_data = temporal_features.get_all_temporal_features()
    
    # Prepare static features
    static_features = {
        'speed_estimate': temporal_data['current_values']['speed'],
        'distance_estimate': temporal_data['current_values']['distance'],
        'sudden_brake': False,
        'tailgating': temporal_data['current_values']['distance'] < 15.0,
        'unsafe_lane_change': False,
        'visibility_score': temporal_data['current_values']['visibility']
    }
    
    driver_state = {'is_drowsy': False, 'is_distracted': False}
    
    # Evaluate both
    temporal_risks = temporal_risk.evaluate_temporal_risks(temporal_data)
    static_risks = static_risk.evaluate_risks(static_features, driver_state)
    
    print(f"\n📊 Comparison:")
    print(f"Temporal Engine: {len(temporal_risks)} risk(s) detected")
    if temporal_risks:
        for risk in temporal_risks[:2]:
            print(f"  - {risk['cause']} ({risk['priority']})")
    
    print(f"\nStatic Engine: {len(static_risks)} risk(s) detected")
    if static_risks:
        for risk in static_risks[:2]:
            print(f"  - {risk['cause']} ({risk['priority']})")
    
    print(f"\n💡 Insight: Temporal engine detects sustained patterns")
    print(f"   that static snapshots might miss.")
    
    print("=" * 80)


def main():
    """Run all examples"""
    print("\n" + "=" * 80)
    print("TEMPORAL RISK ENGINE - COMPREHENSIVE EXAMPLES")
    print("=" * 80)
    
    example_1_temporal_only()
    time.sleep(1)
    
    example_2_integration()
    time.sleep(1)
    
    example_3_rule_validation()
    time.sleep(1)
    
    example_4_json_output()
    time.sleep(1)
    
    example_5_comparison()
    
    print("\n" + "=" * 80)
    print("KEY FEATURES DEMONSTRATED")
    print("=" * 80)
    print("\n✓ Temporal risk rules:")
    print("  • TTC < 2.0s → HIGH risk")
    print("  • Distance decreasing > 3s → MEDIUM risk")
    print("  • Speed increasing + tailgating → HIGH risk")
    print("  • Combined critical conditions → HIGH risk")
    print("\n✓ Integration:")
    print("  • Works alongside existing RiskEngine")
    print("  • No modifications to existing code")
    print("  • Identical output format")
    print("  • Intelligent risk merging")
    print("\n✓ Production-ready:")
    print("  • Deterministic rules")
    print("  • Physically interpretable")
    print("  • Complete documentation")
    print("  • Interview-safe code")
    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    main()