"""
storage - Persistencia SQLite del historico de visitas/detecciones.

Submodulos:
    db          - Factory de conexiones (WAL, thread-local)
    models      - Dataclasses VisitRecord / VisitFilters
    repository  - VisitRepository (consultas de reportes)
    writer      - VisitWriter (cola + hilo escritor, no bloqueante)
"""

from .repository import VisitRepository
from .writer import visit_store
from .models import VisitRecord, VisitFilters

__all__ = ["VisitRepository", "visit_store", "VisitRecord", "VisitFilters"]
