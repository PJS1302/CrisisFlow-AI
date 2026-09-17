"""WebSocket connection hub (Phase 14).

Thread-safe queue-per-connection design: the simulator cycle (sync, possibly
in a worker thread) publishes into queues; each WebSocket handler task drains
its own queue on the event loop. No cross-thread await attempts.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

CHANNELS = ("traffic_update", "weather_update", "emergency_update",
            "hospital_update", "risk_update", "prediction_update",
            "recommendation_update")


class ConnectionHub:
    def __init__(self) -> None:
        self._queues: set[asyncio.Queue] = set()
        self._lock = asyncio.Lock()

    async def register(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=256)
        async with self._lock:
            self._queues.add(q)
        return q

    async def unregister(self, q: asyncio.Queue) -> None:
        async with self._lock:
            self._queues.discard(q)

    def publish(self, channel: str, payload: dict) -> None:
        """Sync-safe publish from the simulation cycle."""
        message = {"type": channel, "payload": payload,
                   "timestamp": datetime.now(timezone.utc).isoformat()}
        dead = []
        for q in list(self._queues):
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                dead.append(q)
            except Exception:
                dead.append(q)
        for q in dead:
            self._queues.discard(q)

    @property
    def connections(self) -> int:
        return len(self._queues)

    @staticmethod
    def encode(message: dict) -> str:
        return json.dumps(message, default=str)
