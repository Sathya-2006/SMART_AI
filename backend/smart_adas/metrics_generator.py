#!/usr/bin/env python3
"""
SMART ADAS - Real-Time Metrics Generator
Generates realistic ADAS metrics and broadcasts them to the dashboard
"""

import asyncio
import websockets
import json
import random
import math
from datetime import datetime
from typing import Dict, List
import time

class DrivingSimulator:
    """Simulates realistic driving scenarios"""
    
    def __init__(self):
        # Vehicle state
        self.speed = 60.0  # km/h
        self.acceleration = 0.0
        self.target_speed = 60.0
        
        # Position (starting in San Francisco)
        self.lat = 37.7749
        self.lng = -122.4194
        self.heading = random.uniform(0, 360)
        
        # Driver state
        self.driver_alertness = 100.0
        self.time_driving = 0  # minutes
        
        # Environment
        self.traffic_density = random.uniform(0.3, 0.7)
        self.weather_condition = "clear"  # clear, rain, fog
        
        # Scenario mode
        self.scenario = "normal"  # normal, highway, city, dangerous
        self.scenario_timer = 0
    
    def update(self, dt=1.0):
        """Update simulation state (dt in seconds)"""
        
        # Update driving time
        self.time_driving += dt / 60.0
        
        # Change scenarios occasionally
        self.scenario_timer += dt
        if self.scenario_timer > random.uniform(30, 60):
            self.scenario = random.choice(["normal", "normal", "highway", "city", "dangerous"])
            self.scenario_timer = 0
            print(f"[SCENARIO] Switching to: {self.scenario}")
        
        # Update speed based on scenario
        if self.scenario == "highway":
            self.target_speed = random.uniform(90, 120)
        elif self.scenario == "city":
            self.target_speed = random.uniform(30, 50)
        elif self.scenario == "dangerous":
            self.target_speed = random.uniform(80, 100)
        else:
            self.target_speed = random.uniform(50, 80)
        
        # Smooth speed changes
        speed_diff = self.target_speed - self.speed
        self.acceleration = speed_diff * 0.1
        self.speed += self.acceleration * dt
        self.speed = max(0, min(140, self.speed))  # Clamp speed
        
        # Update position
        distance_km = (self.speed / 3600) * dt  # Distance traveled in km
        self.lat += distance_km * math.cos(math.radians(self.heading)) * 0.009  # Approx degrees
        self.lng += distance_km * math.sin(math.radians(self.heading)) * 0.009
        
        # Occasionally change direction
        if random.random() < 0.05:
            self.heading += random.uniform(-30, 30)
            self.heading %= 360
        
        # Driver alertness decreases over time
        self.driver_alertness -= dt / 300.0  # Decreases slowly
        self.driver_alertness = max(0, min(100, self.driver_alertness))
        
        # Random alertness boosts (coffee break?)
        if random.random() < 0.01:
            self.driver_alertness = min(100, self.driver_alertness + 30)
            print("[DRIVER] Alertness boosted!")
        
        # Update traffic and weather
        if random.random() < 0.02:
            self.traffic_density = random.uniform(0.2, 0.9)
        
        if random.random() < 0.01:
            self.weather_condition = random.choice(["clear", "clear", "rain", "fog"])


class MetricsCalculator:
    """Calculates realistic ADAS metrics"""
    
    def __init__(self, simulator: DrivingSimulator):
        self.sim = simulator
    
    def calculate_collision_risk(self) -> float:
        """Calculate collision risk percentage"""
        risk = 0.0
        
        # Speed factor (higher speed = higher risk)
        if self.sim.speed > 100:
            risk += (self.sim.speed - 100) * 0.5
        elif self.sim.speed > 80:
            risk += (self.sim.speed - 80) * 0.3
        
        # Traffic density factor
        risk += self.sim.traffic_density * 30
        
        # Scenario-based risk
        if self.sim.scenario == "dangerous":
            risk += random.uniform(40, 60)
        elif self.sim.scenario == "city":
            risk += random.uniform(10, 25)
        elif self.sim.scenario == "highway":
            risk += random.uniform(5, 15)
        
        # Random fluctuations
        risk += random.uniform(-10, 10)
        
        return max(0, min(100, risk))
    
    def calculate_lane_departure(self) -> float:
        """Calculate lane departure risk"""
        risk = 0.0
        
        # Driver alertness (tired driver = more lane drift)
        if self.sim.driver_alertness < 50:
            risk += (50 - self.sim.driver_alertness) * 0.8
        
        # Speed factor (very high or very low speed)
        if self.sim.speed > 120 or self.sim.speed < 20:
            risk += 20
        
        # Scenario-based
        if self.sim.scenario == "dangerous":
            risk += random.uniform(30, 50)
        else:
            risk += random.uniform(0, 15)
        
        # Random spikes (distraction)
        if random.random() < 0.05:
            risk += random.uniform(40, 70)
        
        return max(0, min(100, risk))
    
    def calculate_driver_drowsiness(self) -> float:
        """Calculate driver drowsiness"""
        # Based on alertness
        drowsiness = 100 - self.sim.driver_alertness
        
        # Add random variation
        drowsiness += random.uniform(-10, 10)
        
        return max(0, min(100, drowsiness))
    
    def calculate_environment_risk(self) -> float:
        """Calculate environmental risk"""
        risk = 0.0
        
        # Weather conditions
        if self.sim.weather_condition == "rain":
            risk += 30
        elif self.sim.weather_condition == "fog":
            risk += 50
        
        # Traffic density
        risk += self.sim.traffic_density * 25
        
        # Time-based (simulating night/day)
        hour = datetime.now().hour
        if hour < 6 or hour > 20:
            risk += 15  # Night driving
        
        # Random variations
        risk += random.uniform(-5, 5)
        
        return max(0, min(100, risk))
    
    def calculate_v2v_risk(self) -> float:
        """Calculate vehicle-to-vehicle risk"""
        risk = 0.0
        
        # Traffic density
        risk += self.sim.traffic_density * 40
        
        # Speed differential (if we're much faster/slower than traffic)
        if self.sim.scenario == "highway" and self.sim.speed < 80:
            risk += 30  # Slow on highway
        elif self.sim.scenario == "city" and self.sim.speed > 60:
            risk += 25  # Fast in city
        
        # Random nearby vehicle events
        if random.random() < 0.1:
            risk += random.uniform(30, 60)
        
        risk += random.uniform(-5, 10)
        
        return max(0, min(100, risk))
    
    def calculate_overtake_risk(self) -> float:
        """Calculate overtaking risk"""
        risk = 0.0
        
        # Can't overtake safely at very high speeds
        if self.sim.speed > 100:
            risk += (self.sim.speed - 100) * 0.8
        
        # Traffic density
        risk += self.sim.traffic_density * 50
        
        # Weather
        if self.sim.weather_condition != "clear":
            risk += 30
        
        # Scenario-based
        if self.sim.scenario == "dangerous":
            risk += random.uniform(50, 80)
        elif self.sim.scenario == "city":
            risk += 40  # Hard to overtake in city
        
        risk += random.uniform(-10, 10)
        
        return max(0, min(100, risk))
    
    def calculate_overall_risk(self, metrics: Dict) -> float:
        """Calculate overall risk from all metrics"""
        weights = {
            'collisionRisk': 0.30,
            'laneDeparture': 0.20,
            'driverDrowsiness': 0.20,
            'environmentRisk': 0.15,
            'v2vRisk': 0.10,
            'overtakeRisk': 0.05
        }
        
        overall = sum(metrics[key] * weight for key, weight in weights.items())
        return round(overall, 1)


class ADASMetricsGenerator:
    """Main metrics generator"""
    
    def __init__(self):
        self.simulator = DrivingSimulator()
        self.calculator = MetricsCalculator(self.simulator)
        self.last_update = time.time()
    
    def generate_metrics(self) -> Dict:
        """Generate complete metrics package"""
        
        # Update simulation
        now = time.time()
        dt = now - self.last_update
        self.last_update = now
        self.simulator.update(dt)
        
        # Calculate all metrics
        metrics = {
            'speed': round(self.simulator.speed, 1),
            'collisionRisk': round(self.calculator.calculate_collision_risk(), 1),
            'laneDeparture': round(self.calculator.calculate_lane_departure(), 1),
            'driverDrowsiness': round(self.calculator.calculate_driver_drowsiness(), 1),
            'environmentRisk': round(self.calculator.calculate_environment_risk(), 1),
            'v2vRisk': round(self.calculator.calculate_v2v_risk(), 1),
            'overtakeRisk': round(self.calculator.calculate_overtake_risk(), 1),
            'timestamp': datetime.now().isoformat()
        }
        
        # Calculate overall risk
        metrics['overallRisk'] = self.calculator.calculate_overall_risk(metrics)
        
        return metrics
    
    def generate_gps_data(self) -> Dict:
        """Generate GPS data"""
        return {
            'lat': round(self.simulator.lat, 6),
            'lng': round(self.simulator.lng, 6),
            'speed': round(self.simulator.speed, 1),
            'heading': round(self.simulator.heading, 1),
            'timestamp': datetime.now().isoformat()
        }
    
    def generate_alerts(self, metrics: Dict) -> List[Dict]:
        """Generate alerts based on metrics"""
        alerts = []
        
        # Critical collision risk
        if metrics['collisionRisk'] > 75:
            alerts.append({
                'level': 'CRITICAL',
                'message': '🚨 COLLISION IMMINENT - BRAKE NOW!',
                'severity': 'critical',
                'sound': True,
                'timestamp': datetime.now().isoformat()
            })
        elif metrics['collisionRisk'] > 50:
            alerts.append({
                'level': 'WARNING',
                'message': '⚠️ High collision risk detected',
                'severity': 'warning',
                'sound': True,
                'timestamp': datetime.now().isoformat()
            })
        
        # Lane departure
        if metrics['laneDeparture'] > 60:
            alerts.append({
                'level': 'WARNING',
                'message': '🛣️ Lane departure detected - Steering correction needed',
                'severity': 'warning',
                'sound': True,
                'timestamp': datetime.now().isoformat()
            })
        
        # Driver drowsiness
        if metrics['driverDrowsiness'] > 70:
            alerts.append({
                'level': 'CRITICAL',
                'message': '😴 DRIVER FATIGUE DETECTED - TAKE A BREAK!',
                'severity': 'critical',
                'sound': True,
                'timestamp': datetime.now().isoformat()
            })
        elif metrics['driverDrowsiness'] > 50:
            alerts.append({
                'level': 'WARNING',
                'message': '⚠️ Driver showing signs of drowsiness',
                'severity': 'warning',
                'sound': False,
                'timestamp': datetime.now().isoformat()
            })
        
        # Overtake risk
        if metrics['overtakeRisk'] > 80:
            alerts.append({
                'level': 'CRITICAL',
                'message': '🚫 UNSAFE TO OVERTAKE!',
                'severity': 'critical',
                'sound': True,
                'timestamp': datetime.now().isoformat()
            })
        
        # High speed warning
        if metrics['speed'] > 120:
            alerts.append({
                'level': 'WARNING',
                'message': f'⚡ Excessive speed: {metrics["speed"]} km/h',
                'severity': 'warning',
                'sound': False,
                'timestamp': datetime.now().isoformat()
            })
        
        # If no alerts, return safe status
        if not alerts:
            alerts.append({
                'level': 'SAFE',
                'message': '✓ All systems nominal',
                'severity': 'safe',
                'sound': False,
                'timestamp': datetime.now().isoformat()
            })
        
        return alerts


async def broadcast_to_websocket(uri: str, data: Dict):
    """Send data to a WebSocket endpoint"""
    try:
        async with websockets.connect(uri) as websocket:
            await websocket.send(json.dumps(data))
    except Exception as e:
        # Silently fail if WebSocket not available
        pass


async def main():
    """Main loop - generates and broadcasts metrics"""
    
    print("\n" + "="*60)
    print("SMART ADAS - REAL-TIME METRICS GENERATOR")
    print("="*60)
    print("\nGenerating realistic driving metrics...")
    print("Press Ctrl+C to stop\n")
    print("Metrics updating every second")
    print("="*60 + "\n")
    
    generator = ADASMetricsGenerator()
    
    loop_count = 0
    
    try:
        while True:
            loop_count += 1
            
            # Generate all data
            metrics = generator.generate_metrics()
            gps_data = generator.generate_gps_data()
            alerts = generator.generate_alerts(metrics)
            
            # Print summary every 5 seconds
            if loop_count % 5 == 0:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                      f"Speed: {metrics['speed']:.1f} km/h | "
                      f"Risk: {metrics['overallRisk']:.1f}% | "
                      f"Scenario: {generator.simulator.scenario}")
                
                # Print any critical alerts
                for alert in alerts:
                    if alert['severity'] in ['critical', 'warning']:
                        print(f"  → {alert['message']}")
            
            # TODO: Broadcast to WebSocket servers
            # When integrated with your WebSocket servers, uncomment:
            # await broadcast_to_websocket('ws://localhost:8002', metrics)
            # await broadcast_to_websocket('ws://localhost:8001', gps_data)
            # await broadcast_to_websocket('ws://localhost:8003', {'alerts': alerts})
            
            # For now, just simulate the updates
            await asyncio.sleep(1.0)
            
    except KeyboardInterrupt:
        print("\n\n" + "="*60)
        print("Metrics generator stopped")
        print("="*60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())