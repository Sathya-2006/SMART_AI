import cv2
import asyncio
import numpy as np
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import random
import time


app = FastAPI(title="ADAS Camera Stream Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CameraManager:
    """Manage camera capture devices"""
    def __init__(self):
        self.exterior_camera = None
        self.interior_camera = None
        self.exterior_active = False
        self.interior_active = False
        
    def initialize_cameras(self):
        """Initialize camera capture devices"""
        try:
            self.exterior_camera = cv2.VideoCapture(0)
            if self.exterior_camera.isOpened():
                self.exterior_camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self.exterior_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                self.exterior_camera.set(cv2.CAP_PROP_FPS, 30)
                self.exterior_active = True
                print("Exterior camera initialized")
            else:
                print("Warning: Could not open exterior camera (index 0)")
        except Exception as e:
            print(f"Error initializing exterior camera: {e}")
        
        try:
            self.interior_camera = cv2.VideoCapture(0)
            if self.interior_camera.isOpened():
                self.interior_camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self.interior_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                self.interior_camera.set(cv2.CAP_PROP_FPS, 30)
                self.interior_active = True
                print("Interior camera initialized")
            else:
                print("Warning: Could not open interior camera (index 1)")
        except Exception as e:
            print(f"Error initializing interior camera: {e}")
    
    def release_cameras(self):
        """Release camera resources"""
        if self.exterior_camera is not None:
            self.exterior_camera.release()
            print("Exterior camera released")
        if self.interior_camera is not None:
            self.interior_camera.release()
            print("Interior camera released")
    
    def get_exterior_frame(self):
        """Capture frame from exterior camera"""
        if self.exterior_camera is not None and self.exterior_active:
            ret, frame = self.exterior_camera.read()
            if ret:
                return frame
        return self.generate_placeholder_frame("EXTERIOR CAMERA", "Hazard Detection")
    
    def get_interior_frame(self):
        """Capture frame from interior camera"""
        if self.interior_camera is not None and self.interior_active:
            ret, frame = self.interior_camera.read()
            if ret:
                return frame
        return self.generate_placeholder_frame("INTERIOR CAMERA", "Driver Monitoring")
    
    @staticmethod
    def generate_placeholder_frame(title: str, subtitle: str):
        """Generate placeholder frame when camera is unavailable"""
        frame = cv2.imread("placeholder.jpg")
        if frame is None:
            frame = cv2.cvtColor(
                cv2.imread("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", cv2.IMREAD_COLOR),
                cv2.COLOR_BGR2RGB
            ) if False else None
        
        if frame is None:
            frame = cv2.cvtColor(
                (cv2.numpy.ones((480, 640, 3)) * 20).astype('uint8'),
                cv2.COLOR_RGB2BGR
            )
        
        height, width = frame.shape[:2]
        
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (width, height), (15, 15, 15), -1)
        frame = cv2.addWeighted(overlay, 0.9, frame, 0.1, 0)
        
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.2
        font_thickness = 2
        
        text_size = cv2.getTextSize(title, font, font_scale, font_thickness)[0]
        text_x = (width - text_size[0]) // 2
        text_y = (height - text_size[1]) // 2
        
        cv2.putText(frame, title, (text_x, text_y), font, font_scale, (100, 200, 255), font_thickness, cv2.LINE_AA)
        
        subtitle_scale = 0.6
        subtitle_thickness = 1
        subtitle_size = cv2.getTextSize(subtitle, font, subtitle_scale, subtitle_thickness)[0]
        subtitle_x = (width - subtitle_size[0]) // 2
        subtitle_y = text_y + 40
        
        cv2.putText(frame, subtitle, (subtitle_x, subtitle_y), font, subtitle_scale, (150, 150, 150), subtitle_thickness, cv2.LINE_AA)
        
        status_text = "NO SIGNAL"
        status_scale = 0.5
        status_thickness = 1
        status_size = cv2.getTextSize(status_text, font, status_scale, status_thickness)[0]
        status_x = (width - status_size[0]) // 2
        status_y = height - 30
        
        cv2.putText(frame, status_text, (status_x, status_y), font, status_scale, (80, 80, 80), status_thickness, cv2.LINE_AA)
        
        return frame


camera_manager = CameraManager()


def encode_frame(frame):
    """Encode frame to JPEG format"""
    encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 85]
    ret, buffer = cv2.imencode('.jpg', frame, encode_param)
    if not ret:
        return None
    return buffer.tobytes()




# Make sure metrics dictionary already exists globally
# Example:
# metrics = {
#     "collisionRisk": 0,
#     "laneDeparture": 0,
#     "environmentRisk": 0,
#     "v2vRisk": 0,
#     "overtakeRisk": 0,
#     "overallRisk": 0,
#     "systemAlert": "SAFE"
# }

def smooth(old_value, new_value, alpha=0.2):
    return old_value * (1 - alpha) + new_value * alpha


def calculate_collision_risk(detections=None):
    # Placeholder for future YOLO-based distance logic
    return random.randint(0, 100)


async def generate_exterior_stream():

    while True:
        try:
            frame = camera_manager.get_exterior_frame()

            # ---- RISK CALC ----
            raw_collision = calculate_collision_risk()
            raw_lane = random.randint(0, 100)
            raw_environment = random.randint(0, 100)
            raw_v2v = random.randint(0, 100)
            raw_overtake = random.randint(0, 100)
            metrics = {
                "collisionRisk": 0.0,
                "laneDeparture": 0.0,
                "environmentRisk": 0.0,
                "v2vRisk": 0.0,
                "overtakeRisk": 0.0,
                "overallRisk": 0.0,
                "systemAlert": "SAFE"
            }


            metrics["collisionRisk"] = smooth(metrics["collisionRisk"], raw_collision)
            metrics["laneDeparture"] = smooth(metrics["laneDeparture"], raw_lane)
            metrics["environmentRisk"] = smooth(metrics["environmentRisk"], raw_environment)
            metrics["v2vRisk"] = smooth(metrics["v2vRisk"], raw_v2v)
            metrics["overtakeRisk"] = smooth(metrics["overtakeRisk"], raw_overtake)

            overall_risk = (
                0.35 * metrics["collisionRisk"] +
                0.20 * metrics["laneDeparture"] +
                0.15 * metrics["environmentRisk"] +
                0.15 * metrics["v2vRisk"] +
                0.15 * metrics["overtakeRisk"]
            )

            metrics["overallRisk"] = round(overall_risk, 2)

            if metrics["collisionRisk"] > 80:
                metrics["systemAlert"] = "HIGH COLLISION RISK"
            elif metrics["laneDeparture"] > 75:
                metrics["systemAlert"] = "LANE DEPARTURE WARNING"
            elif metrics["overallRisk"] > 70:
                metrics["systemAlert"] = "CRITICAL DRIVING CONDITION"
            else:
                metrics["systemAlert"] = "SAFE"

            # ---- DRAW ----
            cv2.putText(frame, f"Overall: {int(metrics['overallRisk'])}%",
                        (20, 40), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (0, 255, 255), 2)

            jpeg_frame = encode_frame(frame)

            if jpeg_frame:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' +
                       jpeg_frame + b'\r\n')

            await asyncio.sleep(0.033)

        except Exception as e:
            print(f"Exterior stream error: {e}")
            await asyncio.sleep(0.1)


async def generate_interior_stream():
    """Generate MJPEG stream for interior camera"""
    while True:
        try:
            frame = camera_manager.get_interior_frame()
            
            if frame is not None:
                jpeg_frame = encode_frame(frame)
                
                if jpeg_frame:
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + jpeg_frame + b'\r\n')
            
            await asyncio.sleep(0.033)
            
        except Exception as e:
            print(f"Error in interior stream: {e}")
            await asyncio.sleep(0.1)


@app.on_event("startup")
async def startup_event():
    """Initialize cameras on server startup"""
    camera_manager.initialize_cameras()
    print("Camera Stream Server started")


@app.on_event("shutdown")
async def shutdown_event():
    """Release cameras on server shutdown"""
    camera_manager.release_cameras()
    print("Camera Stream Server shutdown")


@app.get("/exterior_feed")
async def exterior_feed():
    """MJPEG stream endpoint for exterior camera"""
    return StreamingResponse(
        generate_exterior_stream(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.get("/interior_feed")
async def interior_feed():
    """MJPEG stream endpoint for interior camera"""
    return StreamingResponse(
        generate_interior_stream(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.get("/")
async def root():
    """Health check and camera status endpoint"""
    return {
        "status": "online",
        "service": "ADAS Camera Stream Server",
        "cameras": {
            "exterior": {
                "active": camera_manager.exterior_active,
                "endpoint": "/exterior_feed"
            },
            "interior": {
                "active": camera_manager.interior_active,
                "endpoint": "/interior_feed"
            }
        }
    }


@app.get("/camera/status")
async def get_camera_status():
    """Get detailed camera status"""
    exterior_props = {}
    interior_props = {}
    
    if camera_manager.exterior_camera is not None and camera_manager.exterior_active:
        exterior_props = {
            "width": int(camera_manager.exterior_camera.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(camera_manager.exterior_camera.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps": int(camera_manager.exterior_camera.get(cv2.CAP_PROP_FPS))
        }
    
    if camera_manager.interior_camera is not None and camera_manager.interior_active:
        interior_props = {
            "width": int(camera_manager.interior_camera.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(camera_manager.interior_camera.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps": int(camera_manager.interior_camera.get(cv2.CAP_PROP_FPS))
        }
    
    return {
        "exterior_camera": {
            "active": camera_manager.exterior_active,
            "properties": exterior_props
        },
        "interior_camera": {
            "active": camera_manager.interior_active,
            "properties": interior_props
        }
    }


@app.post("/camera/restart")
async def restart_cameras():
    """Restart camera connections"""
    camera_manager.release_cameras()
    await asyncio.sleep(1)
    camera_manager.initialize_cameras()
    
    return {
        "status": "restarted",
        "exterior_active": camera_manager.exterior_active,
        "interior_active": camera_manager.interior_active
    }


if __name__ == "__main__":
    uvicorn.run(
        "camera_stream:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )