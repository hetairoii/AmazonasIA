"""
storage/writer.py - Cola + hilo escritor para persistir visitas sin
bloquear el hilo de inferencia.

`visit_store` es un singleton a nivel de modulo (mismo patron que
`device_hardware` en hardware_available.py): se importa y usa
directamente desde person_amazona_inference.py en los puntos donde hoy
se llama a AnalyticsLogger.log_visit_csv().
"""

import datetime
import logging
import queue
import threading
from typing import Optional

from .models import VisitRecord
from .repository import VisitRepository

logger = logging.getLogger(__name__)


class VisitWriter:
    """Un solo hilo consumidor escribe en SQLite; producers nunca bloquean."""

    def __init__(self, repository: Optional[VisitRepository] = None,
                 maxsize: int = 10_000):
        self._repository = repository
        self._queue: "queue.Queue[VisitRecord]" = queue.Queue(maxsize=maxsize)
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def _ensure_started(self):
        if self._thread is not None and self._thread.is_alive():
            return
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            if self._repository is None:
                self._repository = VisitRepository()
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run, name="visit-writer", daemon=True
            )
            self._thread.start()

    def record_visit(self, **kwargs) -> None:
        """Encola una visita para persistir. No bloquea al llamador
        (excepto en el caso extremo de cola llena, donde descarta la
        mas antigua para no perder throughput de inferencia)."""
        self._ensure_started()
        try:
            record = VisitRecord(**kwargs)
        except Exception:
            logger.exception("VisitRecord invalido, descartado: %s", kwargs)
            return
        try:
            self._queue.put_nowait(record)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait(record)
            except queue.Full:
                logger.warning("Cola de visitas llena, se descarta visita")

    def _run(self):
        while not self._stop_event.is_set() or not self._queue.empty():
            try:
                record = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self._repository.insert_visit(record)
            except Exception:
                logger.exception("Error insertando visita en SQLite")
            finally:
                self._queue.task_done()

    def flush(self, timeout: float = 5.0):
        """Espera a que la cola se vacie (best-effort)."""
        self._queue.join()

    def stop(self):
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)


visit_store = VisitWriter()
