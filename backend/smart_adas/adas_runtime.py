"""
ADAS Backend Server
Clean Production Version
"""

import sys
import os

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)
sys.path.append(PROJECT_ROOT)

import asyncio
import cv2
import uvicorn

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from smart_adas.adas_runtime import ADASRuntime
from backend.websocket_server import manager



app = FastAPI()

runtime = ADASRuntime()


# -----------------------------------------
# STARTUP
# -----------------------------------------

@app.on_event("startup")
async def startup_event():
    print("🚀 Starting ADAS Runtime...")
    runtime.start()
    asyncio.create_task(broadcast_loop())


# -----------------------------------------
# BASIC ROUTE
# -----------------------------------------

@app.get("/")
async def root():
    return {"status": "ADAS running"}


# -----------------------------------------
# WEBSOCKET
# -----------------------------------------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# -----------------------------------------
# BROADCAST LOOP
# -----------------------------------------

async def broadcast_loop():
    while True:
        state = runtime.get_state()
        await manager.broadcast(state)
        await asyncio.sleep(0.1)


# -----------------------------------------
# EXTERIOR VIDEO FEED
# -----------------------------------------

@app.get("/exterior_feed")
def exterior_feed():

    def generate():
        while True:
            frame = runtime.get_exterior_frame()
            if frame is None:
                continue

            _, buffer = cv2.imencode(".jpg", frame)
            frame_bytes = buffer.tobytes()

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"
                + frame_bytes
                + b"\r\n"
            )

    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


# -----------------------------------------
# INTERIOR VIDEO FEED
# -----------------------------------------

@app.get("/interior_feed")
def interior_feed():

    def generate():
        while True:
            frame = runtime.get_interior_frame()
            if frame is None:
                continue

            _, buffer = cv2.imencode(".jpg", frame)
            frame_bytes = buffer.tobytes()

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"
                + frame_bytes
                + b"\r\n"
            )

    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


# -----------------------------------------
# RUN SERVER
# -----------------------------------------

if __name__ == "__main__":
    uvicorn.run(
        "run_server:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
