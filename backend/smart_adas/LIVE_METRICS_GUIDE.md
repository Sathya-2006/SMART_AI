# SMART ADAS - Live Metrics Integration Guide

## 🎯 Goal
Make your dashboard display real-time, dynamic data with:
- ✅ Changing speed and risk levels
- ✅ Dynamic GPS movement
- ✅ Real-time alerts
- ✅ Realistic driving scenarios

---

## 📦 What You Have

I've created three files for you:

1. **`metrics_generator.py`** - Core logic for realistic metrics
2. **`websocket_injector.py`** - Connects generator to WebSocket services
3. **This guide** - Step-by-step instructions

---

## 🚀 Quick Start (2 Methods)

### **Method 1: Standalone Testing (Fastest)**

This runs the metrics generator independently so you can see the data:

```bash
# Copy the file
cp metrics_generator.py ~/Desktop/SMART_AI/backend/smart_adas/

# Run it
cd ~/Desktop/SMART_AI/backend/smart_adas
python3 metrics_generator.py
```

**What you'll see:**
```
[10:30:15] Speed: 65.3 km/h | Risk: 28.5% | Scenario: normal
[10:30:20] Speed: 68.1 km/h | Risk: 32.1% | Scenario: normal
[10:30:25] Speed: 95.2 km/h | Risk: 54.3% | Scenario: highway
  → ⚠️ High collision risk detected
```

This shows you the metrics being generated, but won't yet send to the dashboard.

---

### **Method 2: Full Integration (Recommended)**

This connects the generator to your existing WebSocket services.

#### Step 1: Copy Files

```bash
# Copy both files
cp metrics_generator.py ~/Desktop/SMART_AI/backend/smart_adas/
cp websocket_injector.py ~/Desktop/SMART_AI/backend/smart_adas/
```

#### Step 2: Update Your WebSocket Services

You need to modify your WebSocket services to use the generated data.

##### **Option A: Modify websocket/metrics_ws.py**

Add this at the top:
```python
import os
import json
from pathlib import Path

STATE_DIR = "/tmp/adas_state"
```

Then update your broadcast loop to read from shared state:
```python
async def broadcast_metrics():
    while True:
        try:
            # Read from shared state
            metrics_file = Path(STATE_DIR) / "metrics.json"
            if metrics_file.exists():
                with open(metrics_file, 'r') as f:
                    metrics = json.load(f)
            else:
                # Fallback to default metrics
                metrics = {
                    'collisionRisk': 0.0,
                    'laneDeparture': 0.0,
                    # ... your defaults
                }
            
            # Broadcast to all connected clients
            if clients:
                await asyncio.gather(
                    *[client.send_json(metrics) for client in clients],
                    return_exceptions=True
                )
        except Exception as e:
            print(f"Error broadcasting metrics: {e}")
        
        await asyncio.sleep(1)
```

##### **Option B: Modify websocket/gps_ws.py**

Similar pattern:
```python
async def broadcast_gps():
    while True:
        try:
            gps_file = Path(STATE_DIR) / "gps.json"
            if gps_file.exists():
                with open(gps_file, 'r') as f:
                    gps_data = json.load(f)
            else:
                gps_data = {'lat': 37.7749, 'lng': -122.4194, 'speed': 0.0}
            
            if clients:
                await asyncio.gather(
                    *[client.send_json(gps_data) for client in clients],
                    return_exceptions=True
                )
        except Exception as e:
            print(f"Error broadcasting GPS: {e}")
        
        await asyncio.sleep(1)
```

##### **Option C: Modify websocket/alerts_ws.py**

```python
async def broadcast_alerts():
    while True:
        try:
            alerts_file = Path(STATE_DIR) / "alerts.json"
            if alerts_file.exists():
                with open(alerts_file, 'r') as f:
                    alert_data = json.load(f)
            else:
                alert_data = {
                    'alerts': [{
                        'level': 'SAFE',
                        'message': 'All systems nominal',
                        'severity': 'safe'
                    }]
                }
            
            if clients:
                await asyncio.gather(
                    *[client.send_json(alert_data) for client in clients],
                    return_exceptions=True
                )
        except Exception as e:
            print(f"Error broadcasting alerts: {e}")
        
        await asyncio.sleep(1)
```

#### Step 3: Start Everything

**Terminal 1 - Metrics Generator:**
```bash
cd ~/Desktop/SMART_AI/backend/smart_adas
python3 websocket_injector.py
```

**Terminal 2 - Backend Services:**
```bash
cd ~/Desktop/SMART_AI/backend
python3 smart_adas/main.py
```

**Terminal 3 - Frontend:**
```bash
cd ~/Desktop/SMART_AI/frontend
python3 -m http.server 8888
```

**Browser:**
```
http://localhost:8888
```

---

## 🎮 **Easiest Method: Direct Frontend Connection**

If modifying WebSocket services is complex, here's the EASIEST way:

### Update Frontend to Connect Directly

**In `frontend/dashboard.js`, add:**

```javascript
// Direct Metrics Simulator (add to dashboard.js)
class MetricsSimulator {
    constructor() {
        this.speed = 60;
        this.scenario = 'normal';
        this.driverAlertness = 100;
        this.heading = 0;
        this.lat = 37.7749;
        this.lng = -122.4194;
    }
    
    update() {
        // Update speed
        if (this.scenario === 'highway') {
            this.speed += (Math.random() - 0.3) * 5;
            this.speed = Math.min(120, Math.max(90, this.speed));
        } else {
            this.speed += (Math.random() - 0.5) * 3;
            this.speed = Math.min(80, Math.max(40, this.speed));
        }
        
        // Change scenario occasionally
        if (Math.random() < 0.02) {
            this.scenario = ['normal', 'highway', 'city', 'dangerous'][Math.floor(Math.random() * 4)];
            console.log('Scenario changed to:', this.scenario);
        }
        
        // Update position
        const distanceKm = (this.speed / 3600);
        this.lat += distanceKm * Math.cos(this.heading) * 0.009;
        this.lng += distanceKm * Math.sin(this.heading) * 0.009;
        
        // Driver alertness decreases
        this.driverAlertness -= 0.05;
        if (Math.random() < 0.01) this.driverAlertness = 100; // Coffee break!
        
        return this.generateMetrics();
    }
    
    generateMetrics() {
        const collisionRisk = Math.max(0, Math.min(100, 
            (this.speed > 100 ? (this.speed - 100) * 0.5 : 0) + 
            Math.random() * 30 + 
            (this.scenario === 'dangerous' ? 50 : 0)
        ));
        
        const laneDeparture = Math.max(0, Math.min(100,
            (100 - this.driverAlertness) * 0.5 +
            Math.random() * 20 +
            (this.scenario === 'dangerous' ? 40 : 0)
        ));
        
        const driverDrowsiness = 100 - this.driverAlertness;
        const environmentRisk = Math.random() * 30;
        const v2vRisk = Math.random() * 40;
        const overtakeRisk = Math.random() * 35;
        
        const overallRisk = (
            collisionRisk * 0.3 +
            laneDeparture * 0.2 +
            driverDrowsiness * 0.2 +
            environmentRisk * 0.15 +
            v2vRisk * 0.1 +
            overtakeRisk * 0.05
        );
        
        return {
            speed: Math.round(this.speed * 10) / 10,
            collisionRisk: Math.round(collisionRisk * 10) / 10,
            laneDeparture: Math.round(laneDeparture * 10) / 10,
            driverDrowsiness: Math.round(driverDrowsiness * 10) / 10,
            environmentRisk: Math.round(environmentRisk * 10) / 10,
            v2vRisk: Math.round(v2vRisk * 10) / 10,
            overtakeRisk: Math.round(overtakeRisk * 10) / 10,
            overallRisk: Math.round(overallRisk * 10) / 10,
            gps: {
                lat: this.lat.toFixed(6),
                lng: this.lng.toFixed(6),
                speed: Math.round(this.speed * 10) / 10
            }
        };
    }
}

// Initialize and start simulator
const metricsSimulator = new MetricsSimulator();

// Update every second
setInterval(() => {
    const data = metricsSimulator.update();
    
    // Update dashboard with this data
    // (You'll need to call your dashboard update functions here)
    console.log('Metrics:', data);
    
    // Example: Update speed display
    document.getElementById('metric-speed-value').textContent = data.speed;
    document.getElementById('metric-collision-value').textContent = data.collisionRisk;
    document.getElementById('metric-lane-value').textContent = data.laneDeparture;
    // ... update other elements
    
}, 1000);
```

Just add this to your `dashboard.js` and reload the page - instant live data!

---

## 🎯 Which Method Should You Use?

### **Use Method 1 (Standalone)** if:
- You want to see metrics generation working
- You're debugging
- You want to understand the data first

### **Use Method 2 (Full Integration)** if:
- You're comfortable modifying WebSocket code
- You want proper architecture
- You want the backend to control data

### **Use Method 3 (Frontend Only)** if:
- You want the FASTEST result
- You just want to see the dashboard come alive
- You'll integrate properly later

---

## 🎨 What You'll See

Once running, your dashboard will show:

- 📈 **Speed changing dynamically** (60-120 km/h)
- 🎯 **Risk levels fluctuating** based on scenario
- 🗺️ **GPS coordinates moving** across the map
- 🚨 **Alerts appearing** when risk is high
- ⚡ **System mode changing** (SAFE → CAUTION → ALERT)
- 💤 **Driver drowsiness increasing** over time

---

## 🔥 Scenarios You'll Experience

The simulator creates realistic scenarios:

1. **Normal Driving** - Moderate speed, low risk
2. **Highway** - High speed (90-120 km/h)
3. **City Driving** - Lower speed, moderate risk
4. **Dangerous** - High risk, multiple alerts

---

## ⚡ Quick Test

Want to see it work RIGHT NOW?

```bash
# Run this ONE command:
cd ~/Desktop/SMART_AI/backend/smart_adas
python3 metrics_generator.py
```

Watch the console - you'll see realistic driving metrics updating every second!

---

## 🆘 Troubleshooting

### "Module not found"
```bash
# Make sure you're in the right directory
cd ~/Desktop/SMART_AI/backend/smart_adas
python3 metrics_generator.py
```

### "No data showing in dashboard"
- Check browser console for errors (F12)
- Verify WebSocket connections are working
- Try the Frontend Only method (easiest)

### "Want to customize scenarios"
Edit the `DrivingSimulator` class in `metrics_generator.py`:
```python
# Make highway scenario more frequent
self.scenario = random.choice(["highway", "highway", "normal", "city"])

# Increase speed limits
self.target_speed = random.uniform(100, 140)  # Faster!
```

---

## 📊 Next Steps

Once you have metrics working:

1. **Add real hazard detection** - Connect to camera AI
2. **Implement real GPS** - Use device GPS instead of simulation
3. **Create custom scenarios** - Add weather, traffic, time of day
4. **Store metrics** - Save to Firebase for analysis
5. **Add machine learning** - Predict risks before they happen

---

Which method do you want to try first? I recommend **Method 3 (Frontend Only)** for the fastest result!