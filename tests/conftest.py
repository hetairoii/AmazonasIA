"""
tests/conftest.py - fixtures compartidas.

IMPORTANTE: fija REPORTS_DB_PATH (y REPORT_TIMEZONE) ANTES de que
cualquier test module importe src.app.app o src.analityc.storage --
ambos crean su base de datos en el primer import/uso. pytest carga
conftest.py antes de coleccionar los tests, asi que esto se ejecuta
primero y garantiza que la API (TestClient) y los tests de
repositorio usen la misma base de datos de prueba, separada de
output/amazonas.db (la real).
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_TEST_DB = ROOT / "output" / "test_amazonas.db"
_TEST_DB.parent.mkdir(parents=True, exist_ok=True)
for suffix in ("", "-wal", "-shm"):
    p = Path(str(_TEST_DB) + suffix)
    if p.exists():
        p.unlink()

os.environ["REPORTS_DB_PATH"] = str(_TEST_DB)
os.environ.setdefault("REPORT_TIMEZONE", "America/Caracas")

import pytest  # noqa: E402

from src.analityc.storage.db import Database  # noqa: E402
from src.analityc.storage.repository import VisitRepository  # noqa: E402


@pytest.fixture
def db(tmp_path):
    """Base de datos SQLite aislada por test (archivo temporal propio)."""
    return Database(db_path=str(tmp_path / "test.db"))


@pytest.fixture
def repo(db):
    return VisitRepository(db)
