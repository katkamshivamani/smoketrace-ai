"""WebSocket and Server-Sent Events endpoints for live simulation updates."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from app.services.simulation_engine import ws_manager

router = APIRouter(tags=["Realtime"])


@router.websocket("/api/ws/simulation")
async def websocket_simulation(websocket: WebSocket):
    await ws_manager.connect_ws(websocket)
    try:
        while True:
            # Keep connection alive; ignore client pings or echo
            _ = await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_ws(websocket)
    except Exception:
        ws_manager.disconnect_ws(websocket)


@router.get("/api/stream/simulation")
async def sse_simulation():
    queue = ws_manager.subscribe_sse()

    async def event_generator():
        try:
            yield f"data: {json.dumps({'type': 'connected'})}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(msg)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            ws_manager.unsubscribe_sse(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
