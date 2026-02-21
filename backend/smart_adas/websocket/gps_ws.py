import asyncio
import json
import random
from typing import Set
from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn


app = FastAPI(title="ADAS GPS WebSocket Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GPSState:
    """Global GPS state management"""
    def __init__(self):
        self.latitude: float = 37.7749
        self.longitude: float = -122.4194
        self.speed: float = 0.0
        self.last_update: datetime = datetime.now()
    
    def update(self, lat: float = None, lng: float = None, speed: float = None):
        """Update GPS coordinates and speed"""
        if lat is not None:
            self.latitude = lat
        if lng is not None:
            self.longitude = lng
        if speed is not None:
            self.speed = speed
        self.last_update = datetime.now()
    
    def to_dict(self) -> dict:
        """Convert state to JSON-serializable dict"""
        return {
            "lat": round(self.latitude, 6),
            "lng": round(self.longitude, 6),
            "speed": round(self.speed, 2)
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


gps_state = GPSState()
manager = ConnectionManager()


def simulate_gps_update():
    """
    Simulate GPS data updates (mock visual odometry)
    Replace this function with actual visual odometry integration later
    """
    speed_change = random.uniform(-5, 5)
    gps_state.speed = max(0, min(120, gps_state.speed + speed_change))
    
    speed_factor = gps_state.speed / 100000.0
    
    lat_change = random.uniform(-1, 1) * speed_factor
    lng_change = random.uniform(-1, 1) * speed_factor
    
    gps_state.latitude += lat_change
    gps_state.longitude += lng_change
    
    gps_state.latitude = max(-90, min(90, gps_state.latitude))
    gps_state.longitude = max(-180, min(180, gps_state.longitude))


async def gps_update_loop():
    """Background task: Update GPS data every 1 second"""
    while True:
        try:
            simulate_gps_update()
            
            gps_data = gps_state.to_dict()
            
            if manager.active_connections:
                await manager.broadcast(gps_data)
            
            await asyncio.sleep(1.0)
            
        except Exception as e:
            print(f"Error in GPS update loop: {e}")
            await asyncio.sleep(1.0)


@app.on_event("startup")
async def startup_event():
    """Start background GPS update task on server startup"""
    asyncio.create_task(gps_update_loop())
    print("GPS WebSocket Server started")
    print(f"Initial position: {gps_state.to_dict()}")


@app.websocket("/ws/gps")
async def gps_websocket(websocket: WebSocket):
    """WebSocket endpoint for GPS data streaming"""
    await manager.connect(websocket)
    
    try:
        initial_data = gps_state.to_dict()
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
        "service": "ADAS GPS WebSocket Server",
        "current_position": gps_state.to_dict(),
        "active_connections": len(manager.active_connections)
    }


@app.get("/gps/current")
async def get_current_gps():
    """REST endpoint to get current GPS state"""
    return gps_state.to_dict()


@app.post("/gps/set")
async def set_gps_position(lat: float, lng: float, speed: float = None):
    """
    Manual GPS position override (for testing/calibration)
    In production, this would be replaced by visual odometry input
    """
    gps_state.update(lat=lat, lng=lng, speed=speed)
    return {
        "status": "updated",
        "position": gps_state.to_dict()
    }


if __name__ == "__main__":
    uvicorn.run(
        "gps_ws:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
        log_level="info"
    )