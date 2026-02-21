import asyncio
import json
import random
from typing import Set, Dict
from datetime import datetime
from dataclasses import dataclass, asdict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn



app = FastAPI(title="ADAS Metrics WebSocket Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@dataclass
class ADASMetrics:
    """ADAS risk metrics data structure"""
    collisionRisk: float = 0.0
    laneDeparture: float = 0.0
    driverDrowsiness: float = 0.0
    environmentRisk: float = 0.0
    v2vRisk: float = 0.0
    overallRisk: float = 0.0
    timestamp: str = ""
    # SAFE ADD — no side effects
    overtakeRisk: float = 0.0

    
    def to_dict(self) -> dict:
        """Convert to JSON-serializable dictionary"""
        return {
            "collisionRisk": round(self.collisionRisk, 3),
            "laneDeparture": round(self.laneDeparture, 3),
            "driverDrowsiness": round(self.driverDrowsiness, 3),
            "environmentRisk": round(self.environmentRisk, 3),
            "v2vRisk": round(self.v2vRisk, 3),
            "overallRisk": round(self.overallRisk, 3),
            "timestamp": self.timestamp,
            "overtakeRisk": round(self.overtakeRisk, 3)

        }
    def _calculate_overtake_risk(self):
        """
        SAFE: Derived metric from existing risks
        No external dependency
        """
        risk = (
            self.metrics.collisionRisk * 0.5 +
            self.metrics.laneDeparture * 0.3 +
            self.metrics.v2vRisk * 0.2
        )
        self.metrics.overtakeRisk = self._clamp(risk)


class MetricsState:
    """Global ADAS metrics state management"""
    def __init__(self):
        self.metrics = ADASMetrics()
        self.last_update = datetime.now()
    
    def _calculate_overtake_risk(self):
        risk = (
            self.metrics.collisionRisk * 0.5 +
            self.metrics.laneDeparture * 0.3 +
            self.metrics.v2vRisk * 0.2
    )
        self.metrics.overtakeRisk = self._clamp(risk)

    
    def update(self, **kwargs):
        """Update metrics values"""
        for key, value in kwargs.items():
            if hasattr(self.metrics, key):
                setattr(self.metrics, key, self._clamp(value))
        self._calculate_overtake_risk() 
        self._calculate_overall_risk()
        self.metrics.timestamp = datetime.now().isoformat()
        self.last_update = datetime.now()
    
    def _clamp(self, value: float) -> float:
        """Ensure value is between 0.0 and 1.0"""
        return max(0.0, min(1.0, value))
    
    def _calculate_overall_risk(self):
        """Calculate weighted overall risk score"""
        weights = {
            "collisionRisk": 0.35,
            "laneDeparture": 0.20,
            "driverDrowsiness": 0.25,
            "environmentRisk": 0.10,
            "v2vRisk": 0.10
        }
        
        total_risk = (
            self.metrics.collisionRisk * weights["collisionRisk"] +
            self.metrics.laneDeparture * weights["laneDeparture"] +
            self.metrics.driverDrowsiness * weights["driverDrowsiness"] +
            self.metrics.environmentRisk * weights["environmentRisk"] +
            self.metrics.v2vRisk * weights["v2vRisk"]
        )
        
        self.metrics.overallRisk = self._clamp(total_risk)
    
    def get_metrics(self) -> dict:
        """Get current metrics as dictionary"""
        return self.metrics.to_dict()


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


metrics_state = MetricsState()
manager = ConnectionManager()


def simulate_metrics_update():
    """
    Mock risk calculation (placeholder for master_fusion_engine)
    Replace this function with actual fusion engine integration
    """
    collision = metrics_state.metrics.collisionRisk + random.uniform(-0.15, 0.15)
    lane = metrics_state.metrics.laneDeparture + random.uniform(-0.12, 0.12)
    drowsiness = metrics_state.metrics.driverDrowsiness + random.uniform(-0.10, 0.10)
    environment = metrics_state.metrics.environmentRisk + random.uniform(-0.08, 0.08)
    v2v = metrics_state.metrics.v2vRisk + random.uniform(-0.10, 0.10)
    # SAFE demo spike — no override
    if random.random() < 0.03:
        collision = max(collision, random.uniform(0.6, 0.85))
        lane = max(lane, random.uniform(0.4, 0.7))

    
    if random.random() < 0.05:
        collision = random.uniform(0.7, 0.95)
    
    if random.random() < 0.03:
        drowsiness = random.uniform(0.75, 0.90)
    
    metrics_state.update(
        collisionRisk=collision,
        laneDeparture=lane,
        driverDrowsiness=drowsiness,
        environmentRisk=environment,
        v2vRisk=v2v
    )


async def metrics_update_loop():
    """Background task: Update metrics every 1 second"""
    while True:
        try:
            simulate_metrics_update()
            
            metrics_data = metrics_state.get_metrics()
            
            if manager.active_connections:
                await manager.broadcast(metrics_data)
            
            await asyncio.sleep(1.0)
            
        except Exception as e:
            print(f"Error in metrics update loop: {e}")
            await asyncio.sleep(1.0)


@app.on_event("startup")
async def startup_event():
    """Start background metrics update task on server startup"""
    asyncio.create_task(metrics_update_loop())
    print("ADAS Metrics WebSocket Server started")
    print(f"Initial metrics: {metrics_state.get_metrics()}")


@app.websocket("/ws/metrics")
async def metrics_websocket(websocket: WebSocket):
    """WebSocket endpoint for ADAS metrics streaming"""
    await manager.connect(websocket)
    
    try:
        initial_data = metrics_state.get_metrics()
        await websocket.send_json(initial_data)
        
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
        "service": "ADAS Metrics WebSocket Server",
        "current_metrics": metrics_state.get_metrics(),
        "active_connections": len(manager.active_connections)
    }


@app.get("/metrics/current")
async def get_current_metrics():
    """REST endpoint to get current metrics state"""
    return metrics_state.get_metrics()


@app.post("/metrics/update")
async def update_metrics(
    collisionRisk: float = None,
    laneDeparture: float = None,
    driverDrowsiness: float = None,
    environmentRisk: float = None,
    v2vRisk: float = None
):
    """
    Manual metrics update endpoint (for testing/integration)
    In production, this receives data from master_fusion_engine
    """
    update_data = {}
    if collisionRisk is not None:
        update_data["collisionRisk"] = collisionRisk
    if laneDeparture is not None:
        update_data["laneDeparture"] = laneDeparture
    if driverDrowsiness is not None:
        update_data["driverDrowsiness"] = driverDrowsiness
    if environmentRisk is not None:
        update_data["environmentRisk"] = environmentRisk
    if v2vRisk is not None:
        update_data["v2vRisk"] = v2vRisk
    
    metrics_state.update(**update_data)
    
    return {
        "status": "updated",
        "metrics": metrics_state.get_metrics()
    }


@app.get("/metrics/risk-levels")
async def get_risk_levels():
    """Get categorized risk levels for each metric"""
    metrics = metrics_state.get_metrics()
    
    def categorize(value: float) -> str:
        if value < 0.3:
            return "SAFE"
        elif value < 0.6:
            return "WARNING"
        else:
            return "DANGER"
    
    return {
        "collisionRisk": {"value": metrics["collisionRisk"], "level": categorize(metrics["collisionRisk"])},
        "laneDeparture": {"value": metrics["laneDeparture"], "level": categorize(metrics["laneDeparture"])},
        "driverDrowsiness": {"value": metrics["driverDrowsiness"], "level": categorize(metrics["driverDrowsiness"])},
        "environmentRisk": {"value": metrics["environmentRisk"], "level": categorize(metrics["environmentRisk"])},
        "v2vRisk": {"value": metrics["v2vRisk"], "level": categorize(metrics["v2vRisk"])},
        "overallRisk": {"value": metrics["overallRisk"], "level": categorize(metrics["overallRisk"])}
    }


if __name__ == "__main__":
    uvicorn.run(
        "metrics_ws:app",
        host="0.0.0.0",
        port=8002,
        reload=True,
        log_level="info"
    )