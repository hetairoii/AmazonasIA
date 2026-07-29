"""
storage/db.py - Factory de conexiones SQLite (WAL, thread-local).

SQLite no permite compartir una conexion entre hilos (por defecto), asi
que se abre UNA conexion por hilo (thread-local) contra el mismo archivo.
WAL permite que el hilo escritor (writer.py) inserte mientras la API de
reportes (repository.py, desde hilos de FastAPI/uvicorn) lee en paralelo.
"""

import logging
import os
import sqlite3
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

_SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

_DEFAULT_DB_PATH = str(
    Path(__file__).resolve().parents[3] / "output" / "amazonas.db"
)


def get_db_path() -> str:
    return os.environ.get("REPORTS_DB_PATH", _DEFAULT_DB_PATH).strip()


class Database:
    """Envuelve una ruta de archivo SQLite y entrega conexiones thread-local."""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or get_db_path()
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._init_lock = threading.Lock()
        self._initialized = False
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self.db_path,
            timeout=30.0,
            isolation_level=None,  # autocommit; usamos BEGIN/COMMIT explicitos donde hace falta
            check_same_thread=True,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @property
    def conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "conn", None)
        if c is None:
            c = self._connect()
            self._local.conn = c
        return c

    def _ensure_schema(self):
        with self._init_lock:
            if self._initialized:
                return
            schema_sql = _SCHEMA_PATH.read_text(encoding="utf-8")
            conn = self._connect()
            try:
                conn.executescript(schema_sql)
            finally:
                conn.close()
            self._initialized = True
            logger.info("Esquema SQLite verificado en %s", self.db_path)

    def close(self):
        c = getattr(self._local, "conn", None)
        if c is not None:
            c.close()
            self._local.conn = None


_default_db: Database = None
_default_db_lock = threading.Lock()


def get_default_db() -> Database:
    global _default_db
    if _default_db is None:
        with _default_db_lock:
            if _default_db is None:
                _default_db = Database()
    return _default_db
