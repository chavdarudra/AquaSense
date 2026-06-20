import asyncio
import json
import logging
from typing import List, Dict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import redis.asyncio as aioredis

from backend.utils.config import settings
from backend.api import (
    auth, users, tenants, zones, meters_sensors, readings, alerts, work_orders, reports, dashboard, citizen_reporting
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("aquasense_main")

app = FastAPI(
    title="AquaSense API",
    description="Urban Water Leakage Detection Platform - Core Services MVP",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(tenants.router, prefix="/api/v1")
app.include_router(zones.router, prefix="/api/v1")
app.include_router(meters_sensors.router, prefix="/api/v1")
app.include_router(readings.router, prefix="/api/v1")
app.include_router(alerts.router, prefix="/api/v1")
app.include_router(work_orders.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(citizen_reporting.router, prefix="/api/v1")

@app.get("/health", tags=["Health"])
async def health_check() -> Dict[str, str]:
    """
    Standard health check endpoint.
    """
    return {"status": "healthy", "version": "1.0.0"}


# === WebSocket Live Alert Engine (FR-031) ===
class ConnectionManager:
    """
    Tracks and manages live WebSocket client connections.
    """
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"New WebSocket client connected. Active connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        logger.info(f"WebSocket client disconnected. Active connections: {len(self.active_connections)}")

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                # Handle connection drop silently during broadcast
                pass

manager = ConnectionManager()

@app.websocket("/ws/alerts")
async def websocket_alerts_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for operators to receive real-time leak alerts on their dashboard.
    """
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive, listen for any client messages (sends are async via pub/sub)
            data = await websocket.receive_text()
            # Echo or process client pong/messages if needed
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# === Redis Pub/Sub Background Listener for Live Alerts ===
async def redis_alerts_listener():
    """
    Background loop that listens to Redis Pub/Sub channel 'live_alerts'
    and broadcasts incoming alerts to active WebSocket clients.
    """
    logger.info("Starting Redis Pub/Sub live alerts listener...")
    while True:
        try:
            redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            pubsub = redis.pubsub()
            await pubsub.subscribe("live_alerts")
            
            async for message in pubsub.listen():
                if message and message["type"] == "message":
                    alert_json = message["data"]
                    logger.info(f"Received live alert from Redis: {alert_json}")
                    # Broadcast alert to all active WebSocket operators
                    await manager.broadcast(alert_json)
        except Exception as e:
            logger.error(f"Redis Pub/Sub error: {str(e)}. Reconnecting in 5 seconds...")
            await asyncio.sleep(5)

@app.on_event("startup")
async def startup_event():
    """
    Runs tasks on application startup, starting the Redis listener task in the background.
    """
    # Start Redis listener task
    asyncio.create_task(redis_alerts_listener())
