#!/usr/bin/env python3
"""
SMART ADAS - WebSocket Metrics Injector
Integrates the metrics generator with your existing WebSocket services
"""

import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from metrics_generator import ADASMetricsGenerator
from datetime import datetime
import json


class WebSocketMetricsInjector:
    """Injects real-time metrics into WebSocket broadcasts"""
    
    def __init__(self):
        self.generator = ADASMetricsGenerator()
        self.running = False
        
        # Store connected clients for each service
        self.metrics_clients = set()
        self.gps_clients = set()
        self.alerts_clients = set()
        self.system_clients = set()
    
    async def start(self):
        """Start the metrics injection loop"""
        self.running = True
        print("\n" + "="*60)
        print("WEBSOCKET METRICS INJECTOR - STARTED")
        print("="*60)
        print("\nInjecting real-time metrics into WebSocket services...")
        print("="*60 + "\n")
        
        await self.metrics_loop()
    
    async def metrics_loop(self):
        """Main loop that generates and injects metrics"""
        loop_count = 0
        
        try:
            while self.running:
                loop_count += 1
                
                # Generate data
                metrics = self.generator.generate_metrics()
                gps_data = self.generator.generate_gps_data()
                alerts = self.generator.generate_alerts(metrics)
                
                # Create system status
                system_status = {
                    'cameraStatus': 'active',
                    'adasStatus': 'active' if metrics['overallRisk'] < 70 else 'warning',
                    'gpsStatus': 'CONNECTED',
                    'latency': int(10 + (metrics['overallRisk'] * 0.5)),
                    'mode': self._get_system_mode(metrics['overallRisk']),
                    'timestamp': int(datetime.now().timestamp() * 1000),
                    'uptime': loop_count
                }
                
                # Print status every 5 seconds
                if loop_count % 5 == 0:
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] "
                          f"Speed: {metrics['speed']:.1f} km/h | "
                          f"Overall Risk: {metrics['overallRisk']:.1f}% | "
                          f"Mode: {system_status['mode']}")
                    
                    # Print critical alerts
                    for alert in alerts:
                        if alert['severity'] in ['critical', 'warning']:
                            print(f"  🚨 {alert['message']}")
                
                # Here you would broadcast to actual WebSocket clients
                # This depends on how your WebSocket servers are structured
                
                # For now, we'll write to a shared state file that 
                # WebSocket services can read
                await self._write_shared_state(metrics, gps_data, alerts, system_status)
                
                await asyncio.sleep(1.0)
                
        except KeyboardInterrupt:
            print("\n\nMetrics injector stopped\n")
    
    def _get_system_mode(self, overall_risk: float) -> str:
        """Determine system mode based on risk"""
        if overall_risk < 30:
            return "SAFE"
        elif overall_risk < 60:
            return "CAUTION"
        else:
            return "ALERT"
    
    async def _write_shared_state(self, metrics, gps_data, alerts, system_status):
        """Write metrics to shared state files"""
        
        state_dir = "/tmp/adas_state"
        os.makedirs(state_dir, exist_ok=True)
        
        # Write metrics
        with open(f"{state_dir}/metrics.json", 'w') as f:
            json.dump(metrics, f)
        
        # Write GPS
        with open(f"{state_dir}/gps.json", 'w') as f:
            json.dump(gps_data, f)
        
        # Write alerts
        with open(f"{state_dir}/alerts.json", 'w') as f:
            json.dump({'alerts': alerts}, f)
        
        # Write system status
        with open(f"{state_dir}/system.json", 'w') as f:
            json.dump(system_status, f)


async def main():
    """Main entry point"""
    injector = WebSocketMetricsInjector()
    await injector.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutdown complete")