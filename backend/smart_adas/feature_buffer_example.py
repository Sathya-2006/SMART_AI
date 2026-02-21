"""
Example Usage of FeatureBuffer Module
Demonstrates real-time ADAS feature tracking
"""

from feature_buffer import FeatureBuffer
import time


def main():
    """Demonstrate FeatureBuffer capabilities"""
    
    print("=" * 70)
    print("ADAS Feature Buffer - Example Usage")
    print("=" * 70)
    
    # Initialize buffer (30 frames at 30 fps = 1 second window)
    buffer = FeatureBuffer(buffer_size=30, fps=30.0)
    print(f"\n✓ Initialized: {buffer}")
    
    # Simulate incoming frames
    print("\n" + "-" * 70)
    print("Simulating 40 frames of data...")
    print("-" * 70)
    
    for i in range(40):
        # Simulate realistic ADAS features
        features = {
            'distance_estimate': 50.0 - (i * 0.5),  # Decreasing distance (approaching)
            'speed_estimate': 60.0 + (i * 0.3),     # Increasing speed
            'visibility_score': 0.8 - (i * 0.01)    # Slightly decreasing visibility
        }
        
        buffer.add_frame(features)
        time.sleep(0.01)  # Simulate real-time frame rate
    
    print(f"✓ Added 40 frames (buffer holds last {buffer.get_buffer_size()})")
    
    # Example 1: Moving Averages
    print("\n" + "=" * 70)
    print("EXAMPLE 1: Moving Averages")
    print("=" * 70)
    
    avg_distance = buffer.get_average('distance_estimate')
    avg_speed = buffer.get_average('speed_estimate')
    avg_visibility = buffer.get_average('visibility_score')
    
    print(f"Average Distance:   {avg_distance:.2f} meters")
    print(f"Average Speed:      {avg_speed:.2f} km/h")
    print(f"Average Visibility: {avg_visibility:.3f}")
    
    # Windowed average
    print("\nWindowed Average (last 10 frames):")
    avg_distance_10 = buffer.get_average('distance_estimate', window=10)
    print(f"Distance (10 frames): {avg_distance_10:.2f} meters")
    
    # Example 2: Trend Detection
    print("\n" + "=" * 70)
    print("EXAMPLE 2: Trend Detection")
    print("=" * 70)
    
    distance_trend = buffer.get_trend('distance_estimate', method='linear')
    speed_trend = buffer.get_trend('speed_estimate', method='linear')
    visibility_trend = buffer.get_trend('visibility_score', method='linear')
    
    print(f"Distance Trend:   {distance_trend}")
    print(f"Speed Trend:      {speed_trend}")
    print(f"Visibility Trend: {visibility_trend}")
    
    # Interpretation
    print("\n📊 Interpretation:")
    if distance_trend == 'DECREASING':
        print("  ⚠️  Distance DECREASING → Vehicle approaching!")
    if speed_trend == 'INCREASING':
        print("  ⚠️  Speed INCREASING → Accelerating!")
    
    # Example 3: Condition Duration
    print("\n" + "=" * 70)
    print("EXAMPLE 3: Condition Duration Tracking")
    print("=" * 70)
    
    # Check how long distance has been below 40 meters
    duration_close = buffer.get_duration(
        lambda f: f['distance_estimate'] < 40.0
    )
    print(f"Distance < 40m for: {duration_close:.2f} seconds")
    
    # Check how long speed has been above 65 km/h
    duration_fast = buffer.get_duration(
        lambda f: f['speed_estimate'] > 65.0
    )
    print(f"Speed > 65 km/h for: {duration_fast:.2f} seconds")
    
    # Check visibility issues
    duration_low_vis = buffer.get_duration(
        lambda f: f['visibility_score'] < 0.7
    )
    print(f"Visibility < 0.7 for: {duration_low_vis:.2f} seconds")
    
    # Example 4: Min/Max Analysis
    print("\n" + "=" * 70)
    print("EXAMPLE 4: Min/Max Analysis")
    print("=" * 70)
    
    dist_min, dist_max = buffer.get_min_max('distance_estimate')
    speed_min, speed_max = buffer.get_min_max('speed_estimate')
    
    print(f"Distance Range: {dist_min:.2f} - {dist_max:.2f} meters")
    print(f"Speed Range:    {speed_min:.2f} - {speed_max:.2f} km/h")
    
    # Example 5: Stability Check
    print("\n" + "=" * 70)
    print("EXAMPLE 5: Feature Stability")
    print("=" * 70)
    
    distance_stable = buffer.is_stable('distance_estimate', threshold=0.1)
    speed_stable = buffer.is_stable('speed_estimate', threshold=0.1)
    visibility_stable = buffer.is_stable('visibility_score', threshold=0.1)
    
    print(f"Distance Stable:   {'✓ Yes' if distance_stable else '✗ No'}")
    print(f"Speed Stable:      {'✓ Yes' if speed_stable else '✗ No'}")
    print(f"Visibility Stable: {'✓ Yes' if visibility_stable else '✗ No'}")
    
    # Example 6: Recent Frames
    print("\n" + "=" * 70)
    print("EXAMPLE 6: Recent Frames (last 5)")
    print("=" * 70)
    
    recent = buffer.get_recent_frames(n=5)
    for i, frame in enumerate(recent, 1):
        print(f"\nFrame {i} (most recent first):")
        print(f"  Distance:   {frame['distance_estimate']:.2f} m")
        print(f"  Speed:      {frame['speed_estimate']:.2f} km/h")
        print(f"  Visibility: {frame['visibility_score']:.3f}")
    
    # Example 7: Variance Analysis
    print("\n" + "=" * 70)
    print("EXAMPLE 7: Variance Analysis")
    print("=" * 70)
    
    distance_var = buffer.get_variance('distance_estimate')
    speed_var = buffer.get_variance('speed_estimate')
    
    print(f"Distance Variance: {distance_var:.2f}")
    print(f"Speed Variance:    {speed_var:.2f}")
    print("\n💡 Lower variance = more stable/predictable behavior")
    
    # Example 8: Real-time Safety Check
    print("\n" + "=" * 70)
    print("EXAMPLE 8: Real-time Safety Assessment")
    print("=" * 70)
    
    # Combine multiple conditions
    tailgating_duration = buffer.get_duration(
        lambda f: f['distance_estimate'] < 20.0 and f['speed_estimate'] > 50.0
    )
    
    low_vis_close_duration = buffer.get_duration(
        lambda f: f['visibility_score'] < 0.6 and f['distance_estimate'] < 30.0
    )
    
    print(f"⚠️  Tailgating (close + fast): {tailgating_duration:.2f} seconds")
    print(f"⚠️  Low vis + close distance:  {low_vis_close_duration:.2f} seconds")
    
    if tailgating_duration > 0.5:
        print("\n🚨 CRITICAL: Tailgating detected for > 0.5 seconds!")
    
    if low_vis_close_duration > 1.0:
        print("🚨 WARNING: Low visibility with close vehicle!")
    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Total Frames Processed: {buffer.get_total_frames()}")
    print(f"Current Buffer Size:    {buffer.get_buffer_size()}")
    print(f"Buffer Capacity:        {buffer.buffer_size}")
    print(f"Frame Duration:         {buffer.frame_duration:.4f} seconds")
    print("=" * 70)


if __name__ == "__main__":
    main()