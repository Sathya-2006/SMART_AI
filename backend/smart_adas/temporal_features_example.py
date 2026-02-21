"""
Example Usage of TemporalFeatures Module
Demonstrates real-time temporal analysis for ADAS
"""

from feature_buffer import FeatureBuffer
from smart_adas.perception.temporal_features import TemporalFeatures
import time
import json


def simulate_approaching_vehicle():
    """Simulate a vehicle approaching from behind"""
    print("=" * 80)
    print("SCENARIO 1: Vehicle Approaching from Behind")
    print("=" * 80)
    
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal = TemporalFeatures(buffer)
    
    print("\nSimulating 60 frames...")
    for i in range(60):
        # Simulate vehicle getting closer (approaching)
        features = {
            'distance_estimate': 80.0 - (i * 1.2),  # Decreasing: 80m → 8m
            'speed_estimate': 50.0 + (i * 0.3),     # Increasing speed
            'visibility_score': 0.85
        }
        buffer.add_frame(features)
        time.sleep(0.01)
        
        # Print updates every 15 frames
        if i > 0 and i % 15 == 0:
            results = temporal.get_all_temporal_features()
            print(f"\n--- Frame {i} ---")
            print(f"Distance: {results['current_values']['distance']:.1f}m")
            print(f"Speed: {results['current_values']['speed']:.1f} km/h")
            
            if results['time_to_collision']:
                print(f"⚠️  TTC: {results['time_to_collision']:.2f}s")
            
            print(f"Distance Trend: {results['distance_trend']['direction']}")
            print(f"  Rate: {results['distance_trend']['rate']:.2f} m/s")
            
            rec = temporal.get_safety_recommendation()
            print(f"\n🚨 {rec['priority']}: {rec['action']}")
            print(f"   Reason: {rec['reason']}")
    
    print("\n" + "=" * 80)


def simulate_stable_following():
    """Simulate stable following distance"""
    print("\nSCENARIO 2: Stable Following at Safe Distance")
    print("=" * 80)
    
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal = TemporalFeatures(buffer)
    
    print("\nSimulating 40 frames...")
    for i in range(40):
        # Stable distance with minor fluctuations
        features = {
            'distance_estimate': 35.0 + (i % 5 - 2) * 0.5,  # Stable around 35m
            'speed_estimate': 60.0 + (i % 3 - 1) * 0.2,     # Stable speed
            'visibility_score': 0.90
        }
        buffer.add_frame(features)
        time.sleep(0.01)
    
    results = temporal.get_all_temporal_features()
    
    print("\n--- Analysis Results ---")
    print(f"Distance: {results['current_values']['distance']:.1f}m")
    print(f"Speed: {results['current_values']['speed']:.1f} km/h")
    print(f"Visibility: {results['current_values']['visibility']:.2f}")
    
    print(f"\nDistance Trend: {results['distance_trend']['direction']}")
    print(f"Speed Stability: {'✓ Stable' if results['speed_trend']['is_stable'] else '✗ Unstable'}")
    
    collision_risk = results['collision_risk']
    print(f"\nCollision Risk Score: {collision_risk['score']:.2f} ({collision_risk['level']})")
    print(f"  TTC Risk: {collision_risk['components']['ttc_risk']:.2f}")
    print(f"  Distance Risk: {collision_risk['components']['distance_risk']:.2f}")
    print(f"  Speed Risk: {collision_risk['components']['speed_risk']:.2f}")
    
    rec = temporal.get_safety_recommendation()
    print(f"\n✓ {rec['priority']}: {rec['action']}")
    
    print("=" * 80)


def simulate_emergency_braking():
    """Simulate front vehicle sudden braking"""
    print("\nSCENARIO 3: Front Vehicle Emergency Braking")
    print("=" * 80)
    
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal = TemporalFeatures(buffer)
    
    print("\nSimulating 50 frames...")
    
    # Normal following
    for i in range(20):
        features = {
            'distance_estimate': 30.0 - (i * 0.2),
            'speed_estimate': 65.0,
            'visibility_score': 0.85
        }
        buffer.add_frame(features)
        time.sleep(0.01)
    
    print("\n⚠️  Front vehicle braking detected!\n")
    
    # Sudden approach (front vehicle braking)
    for i in range(30):
        features = {
            'distance_estimate': 26.0 - (i * 0.8),  # Rapid decrease
            'speed_estimate': 65.0 + (i * 1.5),     # Relative speed increasing
            'visibility_score': 0.85
        }
        buffer.add_frame(features)
        time.sleep(0.01)
        
        if i % 10 == 0:
            results = temporal.get_all_temporal_features()
            print(f"--- Frame {20 + i} ---")
            print(f"Distance: {results['current_values']['distance']:.1f}m")
            
            ttc = results['time_to_collision']
            if ttc:
                print(f"🚨 TTC: {ttc:.2f}s")
            
            print(f"Distance Rate: {results['distance_trend']['rate']:.2f} m/s")
            print(f"Acceleration: {results['distance_trend']['acceleration']:.2f} m/s²")
            
            rec = temporal.get_safety_recommendation()
            print(f"\n🚨 {rec['priority']}: {rec['action']}")
            print(f"   {rec['reason']}\n")
    
    print("=" * 80)


def simulate_low_visibility():
    """Simulate driving in low visibility conditions"""
    print("\nSCENARIO 4: Low Visibility Conditions")
    print("=" * 80)
    
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal = TemporalFeatures(buffer)
    
    print("\nSimulating fog/rain conditions...")
    for i in range(40):
        features = {
            'distance_estimate': 25.0 - (i * 0.1),
            'speed_estimate': 70.0,
            'visibility_score': 0.45 - (i * 0.005)  # Decreasing visibility
        }
        buffer.add_frame(features)
        time.sleep(0.01)
    
    results = temporal.get_all_temporal_features()
    durations = results['risk_duration']
    
    print("\n--- Risk Duration Analysis ---")
    print(f"Low Visibility Duration: {durations['low_visibility']:.2f}s")
    print(f"Low Vis + Close Vehicle: {durations['low_vis_close']:.2f}s")
    print(f"Close Following Duration: {durations['close_following']:.2f}s")
    
    collision_risk = results['collision_risk']
    print(f"\nCollision Risk: {collision_risk['level']} ({collision_risk['score']:.2f})")
    print(f"  Visibility Risk: {collision_risk['components']['visibility_risk']:.2f}")
    
    rec = temporal.get_safety_recommendation()
    print(f"\n🌫️  {rec['priority']}: {rec['action']}")
    print(f"   {rec['reason']}")
    
    print("=" * 80)


def demonstrate_json_output():
    """Show JSON output ready for risk engine"""
    print("\nJSON OUTPUT FOR RISK ENGINE INTEGRATION")
    print("=" * 80)
    
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    temporal = TemporalFeatures(buffer)
    
    # Add sample data
    for i in range(30):
        features = {
            'distance_estimate': 20.0 - (i * 0.3),
            'speed_estimate': 75.0,
            'visibility_score': 0.70
        }
        buffer.add_frame(features)
    
    # Get all features
    all_features = temporal.get_all_temporal_features()
    
    print("\nComplete Temporal Features Dictionary:")
    print(json.dumps(all_features, indent=2, default=str))
    
    print("\n" + "=" * 80)


def main():
    """Run all demonstration scenarios"""
    print("\n" + "=" * 80)
    print("TEMPORAL FEATURES MODULE - DEMONSTRATION")
    print("Camera-Only ADAS System")
    print("=" * 80)
    
    # Run scenarios
    simulate_approaching_vehicle()
    time.sleep(1)
    
    simulate_stable_following()
    time.sleep(1)
    
    simulate_emergency_braking()
    time.sleep(1)
    
    simulate_low_visibility()
    time.sleep(1)
    
    demonstrate_json_output()
    
    print("\n" + "=" * 80)
    print("DEMONSTRATION COMPLETE")
    print("=" * 80)
    print("\nKey Features Demonstrated:")
    print("  ✓ Time to Collision (TTC) calculation")
    print("  ✓ Distance trend analysis with rate & acceleration")
    print("  ✓ Speed trend detection")
    print("  ✓ Risk duration tracking")
    print("  ✓ Collision risk scoring")
    print("  ✓ Safety recommendations")
    print("  ✓ JSON output for risk engine integration")
    print("\nAll calculations are deterministic and explainable!")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()