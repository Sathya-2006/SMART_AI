import asyncio
import json
import time
from typing import Set, Dict, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn


app = FastAPI(title="ADAS Alerts WebSocket Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AlertLevel(Enum):
    """Alert severity levels"""
    SAFE = "SAFE"
    WARNING = "WARNING"
    DANGER = "DANGER"


class AlertType(Enum):
    """Alert categories"""
    COLLISION = "collision"
    LANE_DEPARTURE = "lane_departure"
    DRIVER_FATIGUE = "driver_fatigue"
    ENVIRONMENT = "environment"
    V2V = "v2v"
    SYSTEM = "system"


@dataclass
class Alert:
    """Alert data structure"""
    level: str
    message: str
    timestamp: int
    alert_type: str
    priority: int
    
    def to_dict(self) -> dict:
        """Convert to JSON-serializable dictionary"""
        return {
            "level": self.level,
            "message": self.message,
            "timestamp": self.timestamp,
            "alert_type": self.alert_type,
            "priority": self.priority
        }


class AlertsState:
    """Global alerts state management with anti-spam logic"""
    
    PRIORITY_MAP = {
        AlertLevel.DANGER: 1,
        AlertLevel.WARNING: 2,
        AlertLevel.SAFE: 3
    }
    
    COOLDOWN_SECONDS = {
        AlertLevel.DANGER: 5,
        AlertLevel.WARNING: 10,
        AlertLevel.SAFE: 15
    }
    
    def __init__(self):
        self.active_alerts: List[Alert] = []
        self.alert_history: Dict[str, datetime] = {}
        self.last_risk_values: Dict[str, float] = {
            "collision": 0.0,
            "lane": 0.0,
            "drowsiness": 0.0,
            "environment": 0.0,
            "v2v": 0.0,
            "overall": 0.0
        }
    
    def should_emit_alert(self, alert_key: str, level: AlertLevel) -> bool:
        """Check if alert should be emitted based on cooldown period"""
        if alert_key not in self.alert_history:
            return True
        
        last_alert_time = self.alert_history[alert_key]
        cooldown = timedelta(seconds=self.COOLDOWN_SECONDS[level])
        
        return datetime.now() - last_alert_time > cooldown
    
    def update_risk_values(self, risk_data: Dict[str, float]):
        """Process risk values and generate alerts"""
        new_alerts = []
        
        collision_risk = risk_data.get("collisionRisk", 0.0)
        if self._risk_level_changed("collision", collision_risk):
            alert = self._create_collision_alert(collision_risk)
            if alert:
                new_alerts.append(alert)
        
        lane_risk = risk_data.get("laneDeparture", 0.0)
        if self._risk_level_changed("lane", lane_risk):
            alert = self._create_lane_alert(lane_risk)
            if alert:
                new_alerts.append(alert)
        
        drowsiness_risk = risk_data.get("driverDrowsiness", 0.0)
        if self._risk_level_changed("drowsiness", drowsiness_risk):
            alert = self._create_drowsiness_alert(drowsiness_risk)
            if alert:
                new_alerts.append(alert)
        
        environment_risk = risk_data.get("environmentRisk", 0.0)
        if self._risk_level_changed("environment", environment_risk):
            alert = self._create_environment_alert(environment_risk)
            if alert:
                new_alerts.append(alert)
        
        v2v_risk = risk_data.get("v2vRisk", 0.0)
        if self._risk_level_changed("v2v", v2v_risk):
            alert = self._create_v2v_alert(v2v_risk)
            if alert:
                new_alerts.append(alert)
        
        overall_risk = risk_data.get("overallRisk", 0.0)
        if self._risk_level_changed("overall", overall_risk):
            alert = self._create_overall_alert(overall_risk)
            if alert:
                new_alerts.append(alert)
        
        self.last_risk_values = {
            "collision": collision_risk,
            "lane": lane_risk,
            "drowsiness": drowsiness_risk,
            "environment": environment_risk,
            "v2v": v2v_risk,
            "overall": overall_risk
        }
        
        if new_alerts:
            self.active_alerts = self._prioritize_alerts(new_alerts)
    
    def _risk_level_changed(self, risk_type: str, new_value: float) -> bool:
        """Check if risk level category changed (SAFE/WARNING/DANGER)"""
        old_value = self.last_risk_values.get(risk_type, 0.0)
        old_category = self._get_risk_category(old_value)
        new_category = self._get_risk_category(new_value)
        return old_category != new_category
    
    def _get_risk_category(self, value: float) -> str:
        """Get risk category based on threshold"""
        if value < 0.3:
            return "SAFE"
        elif value < 0.6:
            return "WARNING"
        else:
            return "DANGER"
    
    def _create_collision_alert(self, risk: float) -> Optional[Alert]:
        """Create collision risk alert"""
        if risk >= 0.6:
            level = AlertLevel.DANGER
            message = "Imminent collision detected - Take evasive action"
        elif risk >= 0.3:
            level = AlertLevel.WARNING
            message = "Collision risk elevated - Maintain safe distance"
        else:
            level = AlertLevel.SAFE
            message = "Collision detection nominal"
        
        alert_key = f"collision_{level.value}"
        if not self.should_emit_alert(alert_key, level):
            return None
        
        self.alert_history[alert_key] = datetime.now()
        
        return Alert(
            level=level.value,
            message=message,
            timestamp=int(time.time() * 1000),
            alert_type=AlertType.COLLISION.value,
            priority=self.PRIORITY_MAP[level]
        )
    
    def _create_lane_alert(self, risk: float) -> Optional[Alert]:
        """Create lane departure alert"""
        if risk >= 0.6:
            level = AlertLevel.DANGER
            message = "Critical lane departure - Correct steering immediately"
        elif risk >= 0.3:
            level = AlertLevel.WARNING
            message = "Lane departure detected - Stay in lane"
        else:
            level = AlertLevel.SAFE
            message = "Lane keeping active"
        
        alert_key = f"lane_{level.value}"
        if not self.should_emit_alert(alert_key, level):
            return None
        
        self.alert_history[alert_key] = datetime.now()
        
        return Alert(
            level=level.value,
            message=message,
            timestamp=int(time.time() * 1000),
            alert_type=AlertType.LANE_DEPARTURE.value,
            priority=self.PRIORITY_MAP[level]
        )
    
    def _create_drowsiness_alert(self, risk: float) -> Optional[Alert]:
        """Create driver drowsiness alert"""
        if risk >= 0.6:
            level = AlertLevel.DANGER
            message = "Critical driver fatigue - Pull over safely"
        elif risk >= 0.3:
            level = AlertLevel.WARNING
            message = "Driver attention reduced - Take a break soon"
        else:
            level = AlertLevel.SAFE
            message = "Driver monitoring active"
        
        alert_key = f"drowsiness_{level.value}"
        if not self.should_emit_alert(alert_key, level):
            return None
        
        self.alert_history[alert_key] = datetime.now()
        
        return Alert(
            level=level.value,
            message=message,
            timestamp=int(time.time() * 1000),
            alert_type=AlertType.DRIVER_FATIGUE.value,
            priority=self.PRIORITY_MAP[level]
        )
    
    def _create_environment_alert(self, risk: float) -> Optional[Alert]:
        """Create environment risk alert"""
        if risk >= 0.6:
            level = AlertLevel.DANGER
            message = "Hazardous conditions - Reduce speed immediately"
        elif risk >= 0.3:
            level = AlertLevel.WARNING
            message = "Adverse conditions detected - Drive cautiously"
        else:
            level = AlertLevel.SAFE
            message = "Environmental monitoring active"
        
        alert_key = f"environment_{level.value}"
        if not self.should_emit_alert(alert_key, level):
            return None
        
        self.alert_history[alert_key] = datetime.now()
        
        return Alert(
            level=level.value,
            message=message,
            timestamp=int(time.time() * 1000),
            alert_type=AlertType.ENVIRONMENT.value,
            priority=self.PRIORITY_MAP[level]
        )
    
    def _create_v2v_alert(self, risk: float) -> Optional[Alert]:
        """Create V2V communication alert"""
        if risk >= 0.6:
            level = AlertLevel.DANGER
            message = "Critical vehicle proximity - Maintain distance"
        elif risk >= 0.3:
            level = AlertLevel.WARNING
            message = "Vehicle nearby - Monitor surroundings"
        else:
            level = AlertLevel.SAFE
            message = "V2V communication active"
        
        alert_key = f"v2v_{level.value}"
        if not self.should_emit_alert(alert_key, level):
            return None
        
        self.alert_history[alert_key] = datetime.now()
        
        return Alert(
            level=level.value,
            message=message,
            timestamp=int(time.time() * 1000),
            alert_type=AlertType.V2V.value,
            priority=self.PRIORITY_MAP[level]
        )
    
    def _create_overall_alert(self, risk: float) -> Optional[Alert]:
        """Create overall system alert"""
        if risk >= 0.6:
            level = AlertLevel.DANGER
            message = "Multiple hazards detected - Emergency intervention required"
        elif risk >= 0.3:
            level = AlertLevel.WARNING
            message = "Increased attention required - Multiple warnings active"
        else:
            level = AlertLevel.SAFE
            message = "All systems nominal"
        
        alert_key = f"overall_{level.value}"
        if not self.should_emit_alert(alert_key, level):
            return None
        
        self.alert_history[alert_key] = datetime.now()
        
        return Alert(
            level=level.value,
            message=message,
            timestamp=int(time.time() * 1000),
            alert_type=AlertType.SYSTEM.value,
            priority=self.PRIORITY_MAP[level]
        )
    
    def _prioritize_alerts(self, alerts: List[Alert]) -> List[Alert]:
        """Sort alerts by priority (DANGER first, then WARNING, then SAFE)"""
        return sorted(alerts, key=lambda x: x.priority)
    
    def get_active_alerts(self) -> List[dict]:
        """Get current active alerts"""
        return [alert.to_dict() for alert in self.active_alerts]


class ConnectionManager:
    """Manage active WebSocket connections"""
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        print(f"Client connected. Total connections: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        print(f"Client disconnected. Total connections: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """Send message to all connected clients"""
        disconnected = set()
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"Error sending to client: {e}")
                disconnected.add(connection)
        
        for conn in disconnected:
            self.disconnect(conn)


alerts_state = AlertsState()
manager = ConnectionManager()


def simulate_decision_engine_input():
    """
    Mock decision engine input (placeholder for actual decision_engine)
    Replace this with actual decision_engine integration
    """
    import random
    
    base_risk = random.random() * 0.5
    
    return {
        "collisionRisk": base_risk + random.uniform(-0.2, 0.3),
        "laneDeparture": base_risk + random.uniform(-0.15, 0.25),
        "driverDrowsiness": base_risk + random.uniform(-0.1, 0.2),
        "environmentRisk": base_risk + random.uniform(-0.1, 0.15),
        "v2vRisk": base_risk + random.uniform(-0.15, 0.2),
        "overallRisk": base_risk + random.uniform(-0.1, 0.2)
    }


async def alerts_processing_loop():
    """Background task: Process risk data and emit alerts"""
    while True:
        try:
            risk_data = simulate_decision_engine_input()
            
            alerts_state.update_risk_values(risk_data)
            
            active_alerts = alerts_state.get_active_alerts()
            
            if active_alerts and manager.active_connections:
                await manager.broadcast({"alerts": active_alerts})
            
            await asyncio.sleep(1.0)
            
        except Exception as e:
            print(f"Error in alerts processing loop: {e}")
            await asyncio.sleep(1.0)


@app.on_event("startup")
async def startup_event():
    """Start background alerts processing task on server startup"""
    asyncio.create_task(alerts_processing_loop())
    print("ADAS Alerts WebSocket Server started")


@app.websocket("/ws/alerts")
async def alerts_websocket(websocket: WebSocket):
    """WebSocket endpoint for alerts streaming"""
    await manager.connect(websocket)
    
    try:
        initial_alerts = alerts_state.get_active_alerts()
        await websocket.send_json({"alerts": initial_alerts})
        
        while True:
            await websocket.receive_text()
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "service": "ADAS Alerts WebSocket Server",
        "active_alerts": alerts_state.get_active_alerts(),
        "active_connections": len(manager.active_connections)
    }


@app.get("/alerts/current")
async def get_current_alerts():
    """REST endpoint to get current active alerts"""
    return {"alerts": alerts_state.get_active_alerts()}


@app.post("/alerts/trigger")
async def trigger_custom_alert(
    level: str,
    message: str,
    alert_type: str = "system"
):
    """
    Manual alert trigger endpoint (for testing/integration)
    """
    try:
        alert_level = AlertLevel[level.upper()]
        priority = AlertsState.PRIORITY_MAP[alert_level]
        
        custom_alert = Alert(
            level=alert_level.value,
            message=message,
            timestamp=int(time.time() * 1000),
            alert_type=alert_type,
            priority=priority
        )
        
        alerts_state.active_alerts = [custom_alert]
        
        if manager.active_connections:
            await manager.broadcast({"alerts": [custom_alert.to_dict()]})
        
        return {
            "status": "triggered",
            "alert": custom_alert.to_dict()
        }
    except KeyError:
        return {
            "status": "error",
            "message": "Invalid alert level. Use SAFE, WARNING, or DANGER"
        }


@app.get("/alerts/history")
async def get_alert_history():
    """Get alert history with last emission times"""
    history = {}
    for alert_key, timestamp in alerts_state.alert_history.items():
        history[alert_key] = timestamp.isoformat()
    return {"history": history}


if __name__ == "__main__":
    uvicorn.run(
        "alerts_ws:app",
        host="0.0.0.0",
        port=8003,
        reload=True,
        log_level="info"
    )