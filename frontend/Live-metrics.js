// SMART ADAS - Live Metrics Simulator
// Add this to your dashboard to see real-time data

class LiveMetricsSimulator {
    constructor() {
        this.speed = 60;
        this.scenario = 'normal';
        this.driverAlertness = 100;
        this.heading = 0;
        this.lat = 37.7749;
        this.lng = -122.4194;
        this.timeElapsed = 0;
    }
    
    update() {
        this.timeElapsed += 1;
        
        // Update driver alertness (decreases over time)
        this.driverAlertness -= 0.05;
        if (Math.random() < 0.01) {
            this.driverAlertness = 100; // Coffee break!
            console.log('☕ Driver alertness boosted!');
        }
        this.driverAlertness = Math.max(0, Math.min(100, this.driverAlertness));
        
        // Change scenario occasionally
        if (Math.random() < 0.02) {
            const scenarios = ['normal', 'highway', 'city', 'dangerous'];
            this.scenario = scenarios[Math.floor(Math.random() * scenarios.length)];
            console.log(`🚗 Scenario changed to: ${this.scenario}`);
        }
        
        // Update speed based on scenario
        let targetSpeed = 60;
        if (this.scenario === 'highway') {
            targetSpeed = 90 + Math.random() * 30;
        } else if (this.scenario === 'city') {
            targetSpeed = 30 + Math.random() * 20;
        } else if (this.scenario === 'dangerous') {
            targetSpeed = 80 + Math.random() * 20;
        } else {
            targetSpeed = 50 + Math.random() * 30;
        }
        
        // Smooth speed changes
        this.speed += (targetSpeed - this.speed) * 0.1;
        this.speed = Math.max(0, Math.min(140, this.speed));
        
        // Update position (GPS)
        const distanceKm = (this.speed / 3600);
        this.lat += distanceKm * Math.cos(this.heading) * 0.009;
        this.lng += distanceKm * Math.sin(this.heading) * 0.009;
        
        // Occasionally change direction
        if (Math.random() < 0.05) {
            this.heading += (Math.random() - 0.5) * 60;
        }
        
        return this.generateMetrics();
    }
    
    generateMetrics() {
        // Collision Risk
        let collisionRisk = 0;
        if (this.speed > 100) {
            collisionRisk += (this.speed - 100) * 0.5;
        }
        if (this.scenario === 'dangerous') {
            collisionRisk += 40 + Math.random() * 20;
        } else if (this.scenario === 'city') {
            collisionRisk += 10 + Math.random() * 15;
        } else if (this.scenario === 'highway') {
            collisionRisk += 5 + Math.random() * 10;
        }
        collisionRisk += Math.random() * 10;
        collisionRisk = Math.max(0, Math.min(100, collisionRisk));
        
        // Lane Departure
        let laneDeparture = 0;
        if (this.driverAlertness < 50) {
            laneDeparture += (50 - this.driverAlertness) * 0.8;
        }
        if (this.scenario === 'dangerous') {
            laneDeparture += 30 + Math.random() * 20;
        } else {
            laneDeparture += Math.random() * 15;
        }
        // Occasional spikes (distraction)
        if (Math.random() < 0.05) {
            laneDeparture += 40 + Math.random() * 30;
        }
        laneDeparture = Math.max(0, Math.min(100, laneDeparture));
        
        // Driver Drowsiness
        let driverDrowsiness = 100 - this.driverAlertness;
        driverDrowsiness += Math.random() * 10 - 5;
        driverDrowsiness = Math.max(0, Math.min(100, driverDrowsiness));
        
        // Environment Risk
        let environmentRisk = Math.random() * 20;
        if (this.scenario === 'dangerous') {
            environmentRisk += 20;
        }
        environmentRisk = Math.max(0, Math.min(100, environmentRisk));
        
        // V2V Risk
        let v2vRisk = Math.random() * 30;
        if (this.scenario === 'city') {
            v2vRisk += 20;
        }
        if (Math.random() < 0.1) {
            v2vRisk += 30; // Nearby vehicle event
        }
        v2vRisk = Math.max(0, Math.min(100, v2vRisk));
        
        // Overtake Risk
        let overtakeRisk = Math.random() * 20;
        if (this.speed > 100) {
            overtakeRisk += (this.speed - 100) * 0.8;
        }
        if (this.scenario === 'city') {
            overtakeRisk += 40;
        } else if (this.scenario === 'dangerous') {
            overtakeRisk += 50;
        }
        overtakeRisk = Math.max(0, Math.min(100, overtakeRisk));
        
        // Overall Risk (weighted average)
        const overallRisk = (
            collisionRisk * 0.30 +
            laneDeparture * 0.20 +
            driverDrowsiness * 0.20 +
            environmentRisk * 0.15 +
            v2vRisk * 0.10 +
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
            },
            scenario: this.scenario,
            alerts: this.generateAlerts(collisionRisk, laneDeparture, driverDrowsiness, overtakeRisk)
        };
    }
    
    generateAlerts(collisionRisk, laneDeparture, driverDrowsiness, overtakeRisk) {
        const alerts = [];
        
        // Critical collision risk
        if (collisionRisk > 75) {
            alerts.push({
                level: 'CRITICAL',
                message: '🚨 COLLISION IMMINENT - BRAKE NOW!',
                severity: 'critical'
            });
        } else if (collisionRisk > 50) {
            alerts.push({
                level: 'WARNING',
                message: '⚠️ High collision risk detected',
                severity: 'warning'
            });
        }
        
        // Lane departure
        if (laneDeparture > 60) {
            alerts.push({
                level: 'WARNING',
                message: '🛣️ Lane departure detected',
                severity: 'warning'
            });
        }
        
        // Driver drowsiness
        if (driverDrowsiness > 70) {
            alerts.push({
                level: 'CRITICAL',
                message: '😴 DRIVER FATIGUE - TAKE A BREAK!',
                severity: 'critical'
            });
        } else if (driverDrowsiness > 50) {
            alerts.push({
                level: 'WARNING',
                message: '⚠️ Driver drowsiness detected',
                severity: 'warning'
            });
        }
        
        // Overtake risk
        if (overtakeRisk > 80) {
            alerts.push({
                level: 'CRITICAL',
                message: '🚫 UNSAFE TO OVERTAKE!',
                severity: 'critical'
            });
        }
        
        // Speed warning
        if (this.speed > 120) {
            alerts.push({
                level: 'WARNING',
                message: `⚡ Excessive speed: ${Math.round(this.speed)} km/h`,
                severity: 'warning'
            });
        }
        
        // Safe status
        if (alerts.length === 0) {
            alerts.push({
                level: 'SAFE',
                message: '✓ All systems nominal',
                severity: 'safe'
            });
        }
        
        return alerts;
    }
}

// Initialize simulator
const metricsSimulator = new LiveMetricsSimulator();

// Function to update dashboard with metrics
function updateDashboardMetrics(data) {
    // Update speed
    const speedElement = document.getElementById('metric-speed-value');
    if (speedElement) {
        speedElement.textContent = data.speed;
    }
    
    // Update collision risk
    const collisionElement = document.getElementById('metric-collision-value');
    if (collisionElement) {
        collisionElement.textContent = data.collisionRisk;
    }
    
    // Update lane departure
    const laneElement = document.getElementById('metric-lane-value');
    if (laneElement) {
        laneElement.textContent = data.laneDeparture;
    }
    
    // Update driver drowsiness
    const drowsinessElement = document.getElementById('metric-drowsiness-value');
    if (drowsinessElement) {
        drowsinessElement.textContent = data.driverDrowsiness;
    }
    
    // Update environment risk
    const envElement = document.getElementById('metric-environment-value');
    if (envElement) {
        envElement.textContent = data.environmentRisk;
    }
    
    // Update V2V risk
    const v2vElement = document.getElementById('metric-v2v-value');
    if (v2vElement) {
        v2vElement.textContent = data.v2vRisk;
    }
    
    // Update overtake risk
    const overtakeElement = document.getElementById('metric-overtake-value');
    if (overtakeElement) {
        overtakeElement.textContent = data.overtakeRisk;
    }
    
    // Update overall risk gauge
    const overallRiskValue = document.getElementById('overall-risk-value');
    if (overallRiskValue) {
        overallRiskValue.textContent = Math.round(data.overallRisk);
    }
    
    // Update risk gauge circle
    const gaugeProgress = document.getElementById('gauge-progress');
    if (gaugeProgress) {
        const circumference = 2 * Math.PI * 85; // radius is 85
        const offset = circumference - (data.overallRisk / 100) * circumference;
        gaugeProgress.style.strokeDasharray = `${circumference} ${circumference}`;
        gaugeProgress.style.strokeDashoffset = offset;
        
        // Change color based on risk
        if (data.overallRisk < 30) {
            gaugeProgress.style.stroke = '#22c55e'; // Green
        } else if (data.overallRisk < 60) {
            gaugeProgress.style.stroke = '#eab308'; // Yellow
        } else {
            gaugeProgress.style.stroke = '#ef4444'; // Red
        }
    }
    
    // Update GPS data
    const gpsLat = document.getElementById('gps-lat');
    const gpsLng = document.getElementById('gps-lng');
    const gpsSpeed = document.getElementById('gps-speed');
    
    if (gpsLat) gpsLat.textContent = data.gps.lat;
    if (gpsLng) gpsLng.textContent = data.gps.lng;
    if (gpsSpeed) gpsSpeed.textContent = data.gps.speed;
    
    // Update system mode
    const systemMode = document.getElementById('system-mode');
    if (systemMode) {
        if (data.overallRisk < 30) {
            systemMode.textContent = 'SAFE';
            systemMode.className = 'system-mode safe';
        } else if (data.overallRisk < 60) {
            systemMode.textContent = 'CAUTION';
            systemMode.className = 'system-mode caution';
        } else {
            systemMode.textContent = 'ALERT';
            systemMode.className = 'system-mode alert';
        }
    }
    
    // Update alerts
    updateAlerts(data.alerts);
    
    // Show overtake alert popup if high risk
    const overtakeAlert = document.getElementById('overtake-alert');
    if (overtakeAlert) {
        if (data.overtakeRisk > 80) {
            overtakeAlert.classList.remove('hidden');
        } else {
            overtakeAlert.classList.add('hidden');
        }
    }
}

function updateAlerts(alerts) {
    const alertsList = document.getElementById('alerts-list');
    if (!alertsList) return;
    
    // Clear existing alerts
    alertsList.innerHTML = '';
    
    // Add new alerts
    alerts.forEach(alert => {
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert-item alert-${alert.severity}`;
        
        alertDiv.innerHTML = `
            <div class="alert-icon">${alert.severity === 'safe' ? '✓' : alert.severity === 'critical' ? '🚨' : '⚠️'}</div>
            <div class="alert-content">
                <div class="alert-level">${alert.level}</div>
                <div class="alert-message">${alert.message}</div>
            </div>
        `;
        
        alertsList.appendChild(alertDiv);
        
        // Play sound for critical alerts
        if (alert.severity === 'critical') {
            const audio = document.getElementById('collisionAlertSound');
            if (audio) {
                audio.play().catch(e => console.log('Audio play failed:', e));
            }
        }
    });
}

// Start the simulation
console.log('🚗 SMART ADAS - Live Metrics Simulator Started');
console.log('📊 Metrics updating every second');

setInterval(() => {
    const data = metricsSimulator.update();
    updateDashboardMetrics(data);
    
    // Log to console every 5 seconds
    if (metricsSimulator.timeElapsed % 5 === 0) {
        console.log(`[${new Date().toLocaleTimeString()}] Speed: ${data.speed} km/h | Risk: ${data.overallRisk}% | Scenario: ${data.scenario}`);
    }
}, 1000);