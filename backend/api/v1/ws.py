"""WebSocket endpoint (Phase 14) — /ws

Streams the 7 channel types published by the orchestrator:
traffic, weather, emergency, hospital, risk, prediction, recommendation.
"""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.services.hub import ConnectionHub

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    hub: ConnectionHub = websocket.app.state.hub
    await websocket.accept()
    queue = await hub.register()
    logger.info("WS client connected (%d total)", hub.connections)
    try:
        while True:
            try:
                message = await asyncio.wait_for(queue.get(), timeout=15.0)
                await websocket.send_json(message)
            except asyncio.TimeoutError:
                # keepalive ping; also detects dead clients
                await websocket.send_json({"type": "ping", "payload": {},
                                           "timestamp": ""})
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WS handler error")
    finally:
        await hub.unregister(queue)
        logger.info("WS client disconnected (%d total)", hub.connections)
