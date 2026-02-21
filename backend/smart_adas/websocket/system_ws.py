import asyncio
import random
import time
from typing import Set, Dict, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
from smart_adas.enums.component_status import ComponentStatus

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn


app = FastAPI(title="ADAS System Status WebSocket Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
import inspect
print("ComponentStatus loaded from:", inspect.getfile(ComponentStatus))
print("ComponentStatus members:", list(ComponentStatus))


class SystemMode(Enum):
    """ADAS system operational modes"""
    SAFE = "SAFE"
    ASSIST = "ASSIST"
    EMERGENCY = "EMERGENCY"





class ConnectionStatus(Enum):
    """Network connection status"""
    CONNECTED = "CONNECTED"
    DISCONNECTED = "DISCONNECTED"
    LOST = "LOST"
    RECONNECTING = "RECONNECTING"


@dataclass
class SystemStatus:
    """ADAS system status data structure"""
    cameraStatus: str = ComponentStatus.ACTIVE.value
    adasStatus: str = ComponentStatus.ACTIVE.value
    gpsStatus: str = ConnectionStatus.CONNECTED.value
    latency: int = 0
    mode: str = SystemMode.SAFE.value
    timestamp: int = 0
    uptime: int = 0
    
    def to_dict(self) -> dict:
        """Convert to JSON-serializable dictionary"""
        return {
            "cameraStatus": self.cameraStatus,
            "adasStatus": self.adasStatus,
            "gpsStatus": self.gpsStatus,
            "latency": self.latency,
            "mode": self.mode,
            "timestamp": self.timestamp,
            "uptime": self.uptime
        }


class SystemState:
    """Global system state management"""
    
    MODE_THRESHOLDS = {
        "SAFE": 0.3,
        "ASSIST": 0.6,
        "EMERGENCY": 1.0
    }
    
    def __init__(self):
        self.status = SystemStatus()
        self.start_time = datetime.now()
        self.last_heartbeat: Dict[str, datetime] = {
            "camera": datetime.now(),
            "adas": datetime.now(),
            "gps": datetime.now()
        }
        self.component_health: Dict[str, bool] = {
            "camera": True,
            "adas": True,
            "gps": True
        }
        self.latency_samples: list = []
        self.max_latency_samples = 10
    
    def update_heartbeat(self, component: str):
        """Update component heartbeat timestamp"""
        if component in self.last_heartbeat:
            self.last_heartbeat[component] = datetime.now()
            self.component_health[component] = True
    
    def check_component_health(self):
        """Check if components are responding (heartbeat monitoring)"""
        now = datetime.now()
        timeout = timedelta(seconds=5)
        
        for component, last_beat in self.last_heartbeat.items():
            if now - last_beat > timeout:
                self.component_health[component] = False
            else:
                self.component_health[component] = True
    
    def update_camera_status(self):
        """Update camera system status"""
        if not self.component_health["camera"]:
            self.status.cameraStatus = ComponentStatus.ERROR.value
        else:
            self.status.cameraStatus = ComponentStatus.ACTIVE.value
    
    def update_adas_status(self):
        """Update ADAS system status"""
        if not self.component_health["adas"]:
            self.status.adasStatus = ComponentStatus.ERROR.value
        else:
            self.status.adasStatus = "ACTIVE"
    
    def update_gps_status(self):
        """Update GPS connection status"""
        if not self.component_health["gps"]:
            self.status.gpsStatus = ConnectionStatus.LOST.value
        else:
            self.status.gpsStatus = ConnectionStatus.CONNECTED.value
    
    def update_latency(self, latency_ms: int):
        """Update network latency with moving average"""
        self.latency_samples.append(latency_ms)
        if len(self.latency_samples) > self.max_latency_samples:
            self.latency_samples.pop(0)
        
        self.status.latency = int(sum(self.latency_samples) / len(self.latency_samples))
    
    def update_mode(self, overall_risk: float):
        """Update system mode based on overall risk level"""
        if overall_risk < self.MODE_THRESHOLDS["SAFE"]:
            self.status.mode = SystemMode.SAFE.value
        elif overall_risk < self.MODE_THRESHOLDS["ASSIST"]:
            self.status.mode = SystemMode.ASSIST.value
        else:
            self.status.mode = SystemMode.EMERGENCY.value
    
    def update_uptime(self):
        """Calculate system uptime in seconds"""
        uptime = datetime.now() - self.start_time
        self.status.uptime = int(uptime.total_seconds())
    
    def update_timestamp(self):
        """Update current timestamp"""
        self.status.timestamp = int(time.time() * 1000)
    
    def get_status(self) -> dict:
        """Get current system status"""
        return self.status.to_dict()
    
    def get_detailed_status(self) -> dict:
        """Get detailed system status with component health"""
        return {
            "status": self.status.to_dict(),
            "component_health": self.component_health.copy(),
            "last_heartbeat": {
                k: v.isoformat() for k, v in self.last_heartbeat.items()
            }
        }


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


system_state = SystemState()
manager = ConnectionManager()


def simulate_pipeline_heartbeat():
    """
    Mock pipeline heartbeat and health monitoring
    Replace this with actual pipeline health checks
    """
    if random.random() > 0.05:
        system_state.update_heartbeat("camera")
    
    if random.random() > 0.03:
        system_state.update_heartbeat("adas")
    
    if random.random() > 0.02:
        system_state.update_heartbeat("gps")


def simulate_latency_measurement() -> int:
    """
    Mock latency measurement
    Replace this with actual network latency monitoring
    """
    base_latency = 25
    variance = random.randint(-10, 20)
    return max(5, base_latency + variance)


def simulate_overall_risk() -> float:
    """
    Mock overall risk for mode calculation
    Replace this with actual risk engine input
    """
    return random.random()


async def system_status_update_loop():
    """Background task: Update system status every 1 second"""
    while True:
        try:
            simulate_pipeline_heartbeat()
            
            system_state.check_component_health()
            
            system_state.update_camera_status()
            system_state.update_adas_status()
            system_state.update_gps_status()
            
            latency = simulate_latency_measurement()
            system_state.update_latency(latency)
            
            overall_risk = simulate_overall_risk()
            system_state.update_mode(overall_risk)
            
            system_state.update_uptime()
            system_state.update_timestamp()
            
            status_data = system_state.get_status()
            
            if manager.active_connections:
                await manager.broadcast(status_data)
            
            await asyncio.sleep(1.0)
            
        except Exception as e:
            print(f"Error in system status update loop: {e}")
            await asyncio.sleep(1.0)


@app.on_event("startup")
async def startup_event():
    """Start background system status monitoring on server startup"""
    asyncio.create_task(system_status_update_loop())
    print("ADAS System Status WebSocket Server started")
    print(f"Initial status: {system_state.get_status()}")


@app.websocket("/ws/system")
async def system_websocket(websocket: WebSocket):
    """WebSocket endpoint for system status streaming"""
    await manager.connect(websocket)
    
    try:
        initial_status = system_state.get_status()
        await websocket.send_json(initial_status)
        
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
        "service": "ADAS System Status WebSocket Server",
        "current_status": system_state.get_status(),
        "active_connections": len(manager.active_connections)
    }


@app.get("/system/status")
async def get_system_status():
    """REST endpoint to get current system status"""
    return system_state.get_status()


@app.get("/system/detailed")
async def get_detailed_status():
    """REST endpoint to get detailed system status with diagnostics"""
    return system_state.get_detailed_status()


@app.post("/system/heartbeat/{component}")
async def component_heartbeat(component: str):
    """
    Component heartbeat endpoint
    In production, each pipeline component calls this periodically
    """
    valid_components = ["camera", "adas", "gps"]
    
    if component not in valid_components:
        return {
            "status": "error",
            "message": f"Invalid component. Must be one of: {valid_components}"
        }
    
    system_state.update_heartbeat(component)
    
    return {
        "status": "acknowledged",
        "component": component,
        "timestamp": datetime.now().isoformat()
    }


@app.post("/system/set-mode")
async def set_system_mode(mode: str, overall_risk: float = None):
    """
    Manual system mode override (for testing)
    """
    try:
        system_mode = SystemMode[mode.upper()]
        system_state.status.mode = system_mode.value
        
        return {
            "status": "updated",
            "mode": system_state.status.mode
        }
    except KeyError:
        return {
            "status": "error",
            "message": "Invalid mode. Use SAFE, ASSIST, or EMERGENCY"
        }


@app.post("/system/set-component-status")
async def set_component_status(
    component: str,
    status: str
):
    """
    Manual component status override (for testing/diagnostics)
    """
    valid_components = ["camera", "adas", "gps"]
    
    if component not in valid_components:
        return {
            "status": "error",
            "message": f"Invalid component. Must be one of: {valid_components}"
        }
    
    if component == "camera":
        system_state.status.cameraStatus = status
    elif component == "adas":
        system_state.status.adasStatus = status
    elif component == "gps":
        system_state.status.gpsStatus = status
    
    return {
        "status": "updated",
        "component": component,
        "new_status": status
    }


@app.get("/system/health")
async def get_system_health():
    """Get component health summary"""
    health_summary = {
        "overall_health": all(system_state.component_health.values()),
        "components": system_state.component_health.copy(),
        "uptime_seconds": system_state.status.uptime,
        "current_mode": system_state.status.mode
    }
    
    return health_summary


@app.post("/system/reset")
async def reset_system():
    """Reset system state (for testing/recovery)"""
    system_state.start_time = datetime.now()
    system_state.last_heartbeat = {
        "camera": datetime.now(),
        "adas": datetime.now(),
        "gps": datetime.now()
    }
    system_state.component_health = {
        "camera": True,
        "adas": True,
        "gps": True
    }
    system_state.latency_samples = []
    
    system_state.status = SystemStatus()
    
    return {
        "status": "reset_complete",
        "timestamp": datetime.now().isoformat()
    }


if __name__ == "__main__":
    uvicorn.run(
        "system_ws:app",
        host="0.0.0.0",
        port=8004,
        reload=True,
        log_level="info"
    )