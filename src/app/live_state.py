"""
app/live_state.py - Estado en memoria de la ultima metadata procesada por
camara, para alimentar /api/v1/live/stats y /api/v1/live/stream (SSE).

Se actualiza desde el loop del websocket (app.py) tras cada frame
procesado con exito. Asume que update_camera() siempre se llama desde
el hilo del event loop de asyncio (cierto en nuestro caso: se llama
dentro de la corrutina del endpoint websocket), asi que los
suscriptores (asyncio.Queue) pueden recibir put_nowait() directo sin
cruzar hilos.
"""

import threading
import time
from typing import Any, Dict, Set

import asyncio


class LiveState:
    def __init__(self):
        self._lock = threading.Lock()
        self._cameras: Dict[str, Dict[str, Any]] = {}
        self._subscribers: Set["asyncio.Queue"] = set()

    def update_camera(self, camera_id: Any, metadata: Dict[str, Any]) -> None:
        snapshot = {
            "camera_id": str(camera_id),
            "timestamp": time.time(),
            "persons_inside": metadata.get("persons_inside"),
            "persons_in_area": metadata.get("persons_in_area"),
            "active_tracks": metadata.get("active_tracks"),
            "entry_counts": metadata.get("entry_counts"),
            "demographics": metadata.get("demographics"),
            "people_counter": metadata.get("people_counter"),
        }
        with self._lock:
            self._cameras[str(camera_id)] = snapshot
        for q in list(self._subscribers):
            try:
                q.put_nowait(snapshot)
            except Exception:
                pass

    def snapshot(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {k: dict(v) for k, v in self._cameras.items()}

    def subscribe(self) -> "asyncio.Queue":
        q = asyncio.Queue(maxsize=100)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: "asyncio.Queue") -> None:
        self._subscribers.discard(q)


live_state = LiveState()
