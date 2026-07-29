"""
storage/models.py - Dataclasses de dominio para la capa de persistencia.

VisitRecord representa UNA fila de la tabla `visits`. VisitFilters agrupa
los parametros de filtrado que aceptan todos los endpoints de reportes.
"""

import datetime
import os
import uuid
from dataclasses import dataclass, field
from typing import List, Optional
from zoneinfo import ZoneInfo

UNKNOWN = "Desconocido"


def get_report_timezone() -> ZoneInfo:
    name = os.environ.get("REPORT_TIMEZONE", "America/Caracas").strip()
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo("America/Caracas")


def utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def to_local(dt_utc: datetime.datetime) -> datetime.datetime:
    if dt_utc.tzinfo is None:
        dt_utc = dt_utc.replace(tzinfo=datetime.timezone.utc)
    return dt_utc.astimezone(get_report_timezone())


def local_date_and_hour(dt_utc: datetime.datetime) -> "tuple[str, int]":
    local = to_local(dt_utc)
    return local.strftime("%Y-%m-%d"), local.hour


@dataclass
class VisitRecord:
    """Una visita completa (entrada + salida, o track expirado)."""

    camera_id: str
    started_at: datetime.datetime
    ended_at: datetime.datetime
    dwell_seconds: int
    gender: str = UNKNOWN
    gender_confidence: Optional[float] = None
    age_range: str = UNKNOWN
    age_years: Optional[float] = None
    age_confidence: Optional[float] = None
    samples: Optional[int] = None
    native_face_w: Optional[float] = None
    frame_width: Optional[int] = None
    frame_height: Optional[int] = None
    resolution_tier: Optional[str] = None
    source: str = "exit_roi"
    person_uid: Optional[str] = None
    track_id: Optional[int] = None

    @property
    def classified(self) -> bool:
        return self.gender != UNKNOWN and self.age_range != UNKNOWN

    def to_row(self) -> dict:
        local_date, local_hour = local_date_and_hour(self.ended_at)
        return {
            "person_uid": self.person_uid,
            "track_id": self.track_id,
            "camera_id": str(self.camera_id),
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat(),
            "local_date": local_date,
            "local_hour": local_hour,
            "dwell_seconds": int(self.dwell_seconds),
            "gender": self.gender or UNKNOWN,
            "gender_confidence": self.gender_confidence,
            "age_range": self.age_range or UNKNOWN,
            "age_years": self.age_years,
            "age_confidence": self.age_confidence,
            "classified": 1 if self.classified else 0,
            "samples": self.samples,
            "native_face_w": self.native_face_w,
            "frame_width": self.frame_width,
            "frame_height": self.frame_height,
            "resolution_tier": self.resolution_tier,
            "source": self.source,
            "created_at": utc_now_iso(),
        }


@dataclass
class VisitFilters:
    """Filtros comunes a todos los endpoints de /reports y /visits."""

    date_from: Optional[str] = None   # 'YYYY-MM-DD', inclusive
    date_to: Optional[str] = None     # 'YYYY-MM-DD', inclusive
    camera_id: Optional[str] = None
    genders: List[str] = field(default_factory=list)
    age_ranges: List[str] = field(default_factory=list)
    include_unknown: bool = True
    min_dwell: int = 0

    def __post_init__(self):
        today = datetime.datetime.now(get_report_timezone()).strftime("%Y-%m-%d")
        if not self.date_from and not self.date_to:
            self.date_from = today
            self.date_to = today
        elif self.date_from and not self.date_to:
            self.date_to = self.date_from
        elif self.date_to and not self.date_from:
            self.date_from = self.date_to
        if self.date_from > self.date_to:
            self.date_from, self.date_to = self.date_to, self.date_from

    def where_clause(self) -> "tuple[str, list]":
        clauses = ["local_date >= ?", "local_date <= ?"]
        params: list = [self.date_from, self.date_to]

        if self.camera_id:
            clauses.append("camera_id = ?")
            params.append(str(self.camera_id))

        if self.genders:
            placeholders = ",".join("?" for _ in self.genders)
            clauses.append(f"gender IN ({placeholders})")
            params.extend(self.genders)

        if self.age_ranges:
            placeholders = ",".join("?" for _ in self.age_ranges)
            clauses.append(f"age_range IN ({placeholders})")
            params.extend(self.age_ranges)

        if not self.include_unknown:
            clauses.append("classified = 1")

        if self.min_dwell:
            clauses.append("dwell_seconds >= ?")
            params.append(int(self.min_dwell))

        return " AND ".join(clauses), params


def new_person_uid() -> str:
    return str(uuid.uuid4())
