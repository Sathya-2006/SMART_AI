import asyncio
import signal
import sys
import os
from typing import Dict, List
from datetime import datetime
import multiprocessing as mp
from contextlib import asynccontextmanager

# ADD THIS: Fix Python path to allow imports
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(CURRENT_DIR)  # Go up to 'backend' directory
sys.path.insert(0, BACKEND_DIR)

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from enum import Enum


def run_camera_stream():
    """Top-level function: Camera stream service"""
    # FIXED: Use relative imports
    from vision.camera_stream import app as camera_app
    uvicorn.run(camera_app, host="0.0.0.0", port=8000, log_level="warning")


def run_gps_ws():
    """Top-level function: GPS WebSocket service"""
    # FIXED: Use relative imports
    from websocket.gps_ws import app as gps_app
    uvicorn.run(gps_app, host="0.0.0.0", port=8001, log_level="warning")


def run_metrics_ws():
    """Top-level function: Metrics WebSocket service"""
    # FIXED: Use relative imports
    from websocket.metrics_ws import app as metrics_app
    uvicorn.run(metrics_app, host="0.0.0.0", port=8002, log_level="warning")


def run_alerts_ws():
    """Top-level function: Alerts WebSocket service"""
    # FIXED: Use relative imports
    from websocket.alerts_ws import app as alerts_app
    uvicorn.run(alerts_app, host="0.0.0.0", port=8003, log_level="warning")


def run_system_ws():
    """Top-level function: System status WebSocket service"""
    # FIXED: Use relative imports
    from websocket.system_ws import app as system_app
    uvicorn.run(system_app, host="0.0.0.0", port=8004, log_level="warning")


class ServiceProcess:
    """Wrapper for managing service processes"""
    def __init__(self, name: str, target, port: int, args=None):
        self.name = name
        self.target = target
        self.port = port
        self.args = args or ()
        self.process: mp.Process = None
        self.start_time = None
    
    def start(self):
        """Start the service process"""
        try:
            self.process = mp.Process(
                target=self.target,
                args=self.args,
                name=self.name,
                daemon=True
            )
            self.process.start()
            self.start_time = datetime.now()
            print(f"[STARTED] {self.name} on port {self.port} (PID: {self.process.pid})")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to start {self.name}: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def stop(self):
        """Stop the service process"""
        if self.process and self.process.is_alive():
            print(f"[STOPPING] {self.name}...")
            self.process.terminate()
            self.process.join(timeout=5)
            if self.process.is_alive():
                print(f"[FORCE KILL] {self.name}")
                self.process.kill()
            print(f"[STOPPED] {self.name}")
    
    def is_alive(self) -> bool:
        """Check if service is running"""
        return self.process is not None and self.process.is_alive()
    
    def get_uptime(self) -> int:
        """Get service uptime in seconds"""
        if self.start_time:
            return int((datetime.now() - self.start_time).total_seconds())
        return 0


class AdasSystemController:
    """Main ADAS system orchestrator"""
    
    def __init__(self):
        self.services: Dict[str, ServiceProcess] = {}
        self.running = False
        self.vision_pipeline_task = None
        self.health_monitor_task = None
    
    def register_service(self, name: str, target, port: int, args=None):
        """Register a service to be managed"""
        service = ServiceProcess(name, target, port, args)
        self.services[name] = service
    
    async def start_all_services(self):
        """Start all registered services"""
        print("\n" + "="*60)
        print("ADAS SYSTEM CONTROLLER - INITIALIZATION")
        print("="*60 + "\n")
        
        for name, service in self.services.items():
            success = service.start()
            if not success:
                print(f"[WARNING] {name} failed to start")
            await asyncio.sleep(0.5)
        
        await asyncio.sleep(2)
        
        print("\n" + "="*60)
        print("SERVICE STATUS")
        print("="*60)
        for name, service in self.services.items():
            status = "RUNNING" if service.is_alive() else "FAILED"
            print(f"{name:20s} | Port: {service.port:5d} | Status: {status}")
        print("="*60 + "\n")
    
    def stop_all_services(self):
        """Stop all running services"""
        print("\n" + "="*60)
        print("ADAS SYSTEM CONTROLLER - SHUTDOWN")
        print("="*60 + "\n")
        
        for name, service in self.services.items():
            service.stop()
        
        print("\n[SHUTDOWN] All services stopped")
    
    async def vision_pipeline_loop(self):
        """
        Main vision processing pipeline loop
        Coordinates data flow between services
        """
        print("[VISION PIPELINE] Started")
        
        loop_counter = 0
        
        while self.running:
            try:
                loop_counter += 1
                
                if loop_counter % 10 == 0:
                    print(f"[VISION PIPELINE] Processing cycle {loop_counter}")
                
                await asyncio.sleep(1.0)
                
            except asyncio.CancelledError:
                print("[VISION PIPELINE] Shutdown requested")
                break
            except Exception as e:
                print(f"[VISION PIPELINE ERROR] {e}")
                await asyncio.sleep(1.0)
        
        print("[VISION PIPELINE] Stopped")
    
    async def health_monitor_loop(self):
        """Monitor service health and restart if needed"""
        print("[HEALTH MONITOR] Started")
        
        while self.running:
            try:
                dead_services = []
                
                for name, service in self.services.items():
                    if not service.is_alive():
                        dead_services.append(name)
                        print(f"[HEALTH MONITOR] {name} is down")
                
                if dead_services:
                    print(f"[HEALTH MONITOR] Detected {len(dead_services)} failed services")
                
                await asyncio.sleep(5.0)
                
            except asyncio.CancelledError:
                print("[HEALTH MONITOR] Shutdown requested")
                break
            except Exception as e:
                print(f"[HEALTH MONITOR ERROR] {e}")
                await asyncio.sleep(5.0)
        
        print("[HEALTH MONITOR] Stopped")
    
    async def start_background_tasks(self):
        """Start all background processing tasks"""
        self.running = True
        
        self.vision_pipeline_task = asyncio.create_task(self.vision_pipeline_loop())
        self.health_monitor_task = asyncio.create_task(self.health_monitor_loop())
        
        print("[CONTROLLER] Background tasks started")
    
    async def stop_background_tasks(self):
        """Stop all background processing tasks"""
        self.running = False
        
        if self.vision_pipeline_task:
            self.vision_pipeline_task.cancel()
            try:
                await self.vision_pipeline_task
            except asyncio.CancelledError:
                pass
        
        if self.health_monitor_task:
            self.health_monitor_task.cancel()
            try:
                await self.health_monitor_task
            except asyncio.CancelledError:
                pass
        
        print("[CONTROLLER] Background tasks stopped")
    
    def get_system_status(self) -> dict:
        """Get current system status"""
        services_status = {}
        
        for name, service in self.services.items():
            services_status[name] = {
                "running": service.is_alive(),
                "port": service.port,
                "uptime_seconds": service.get_uptime(),
                "pid": service.process.pid if service.process else None
            }
        
        return {
            "system_running": self.running,
            "total_services": len(self.services),
            "running_services": sum(1 for s in self.services.values() if s.is_alive()),
            "services": services_status
        }


controller = AdasSystemController()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    
    controller.register_service("Camera Stream", run_camera_stream, 8000)
    controller.register_service("GPS WebSocket", run_gps_ws, 8001)
    controller.register_service("Metrics WebSocket", run_metrics_ws, 8002)
    controller.register_service("Alerts WebSocket", run_alerts_ws, 8003)
    controller.register_service("System WebSocket", run_system_ws, 8004)
    
    await controller.start_all_services()
    
    await controller.start_background_tasks()
    
    yield
    
    await controller.stop_background_tasks()
    
    controller.stop_all_services()


app = FastAPI(
    title="ADAS System Controller",
    description="Main orchestrator for ADAS infotainment system",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Main controller health endpoint"""
    return {
        "status": "online",
        "service": "ADAS System Controller",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/system/status")
async def get_system_status():
    """Get complete system status"""
    return controller.get_system_status()


@app.get("/system/services")
async def get_services():
    """List all managed services"""
    services = []
    for name, service in controller.services.items():
        services.append({
            "name": name,
            "port": service.port,
            "running": service.is_alive(),
            "uptime": service.get_uptime(),
            "endpoint": f"http://localhost:{service.port}"
        })
    return {"services": services}


@app.post("/system/restart")
async def restart_system():
    """Restart all services"""
    print("[API] System restart requested")
    
    await controller.stop_background_tasks()
    
    controller.stop_all_services()
    
    await asyncio.sleep(3)
    
    await controller.start_all_services()
    
    await controller.start_background_tasks()
    
    return {
        "status": "restarted",
        "timestamp": datetime.now().isoformat()
    }


@app.post("/system/shutdown")
async def shutdown_system():
    """Graceful system shutdown"""
    print("[API] System shutdown requested")
    
    asyncio.create_task(_delayed_shutdown())
    
    return {
        "status": "shutting_down",
        "message": "System will shutdown in 2 seconds"
    }


async def _delayed_shutdown():
    """Delayed shutdown to allow response to be sent"""
    await asyncio.sleep(2)
    
    await controller.stop_background_tasks()
    controller.stop_all_services()
    
    import os
    os.kill(os.getpid(), signal.SIGTERM)


@app.get("/health")
async def health_check():
    """Kubernetes-style health check"""
    status = controller.get_system_status()
    
    all_running = status["running_services"] == status["total_services"]
    
    return {
        "status": "healthy" if all_running else "degraded",
        "services_running": status["running_services"],
        "services_total": status["total_services"],
        "timestamp": datetime.now().isoformat()
    }


def signal_handler(sig, frame):
    """Handle shutdown signals"""
    print("\n[SIGNAL] Shutdown signal received")
    controller.stop_all_services()
    sys.exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("\n" + "="*60)
    print("ADAS SYSTEM CONTROLLER")
    print("="*60)
    print("Main Controller Port: 8080")
    print("="*60 + "\n")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080,
        log_level="info",
        access_log=False
    )