"""
app/api/reports.py - API de reportes historicos (/api/v1) para el
dashboard. Consulta la capa de persistencia (storage.repository) y
expone tambien estado en vivo (live_state) via polling y SSE.

Todos los endpoints de reportes aceptan los mismos filtros:
    date_from, date_to    'YYYY-MM-DD' (default: hoy, en REPORT_TIMEZONE)
    camera_id             string
    gender                repetible: ?gender=Hombre&gender=Mujer
    age_range              repetible: ?age_range=18-25&age_range=26-35
    include_unknown        bool (default true)
    min_dwell              segundos minimos de permanencia
"""

import asyncio
import csv
import io
import json
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ...analityc.storage import VisitFilters, VisitRepository
from ..live_state import live_state

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["reports"])

_repo = VisitRepository()


def get_filters(
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    camera_id: Optional[str] = Query(None),
    gender: List[str] = Query(default=[]),
    age_range: List[str] = Query(default=[]),
    include_unknown: bool = Query(True),
    min_dwell: int = Query(0, ge=0),
) -> VisitFilters:
    return VisitFilters(
        date_from=date_from,
        date_to=date_to,
        camera_id=camera_id,
        genders=gender,
        age_ranges=age_range,
        include_unknown=include_unknown,
        min_dwell=min_dwell,
    )


# ----------------------------------------------------------------------------
# Modelos de respuesta
# ----------------------------------------------------------------------------

class SummaryResponse(BaseModel):
    total_visits: int
    unique_persons: int
    classified_visits: int
    classified_pct: float
    avg_dwell_seconds: float
    total_men: int
    total_women: int
    peak_hour: Optional[int]
    date_from: str
    date_to: str


class TimeseriesPoint(BaseModel):
    bucket: str
    total: int
    classified: int
    men: int
    women: int


class BreakdownItem(BaseModel):
    key: Optional[str]
    count: int
    avg_dwell_seconds: Optional[float]


class GenderAgeCell(BaseModel):
    gender: str
    age_range: str
    count: int


class VisitItem(BaseModel):
    id: int
    person_uid: Optional[str]
    track_id: Optional[int]
    camera_id: str
    started_at: str
    ended_at: str
    local_date: str
    local_hour: int
    dwell_seconds: int
    gender: str
    gender_confidence: Optional[float]
    age_range: str
    age_years: Optional[float]
    classified: int
    samples: Optional[int]
    native_face_w: Optional[float]
    frame_width: Optional[int]
    frame_height: Optional[int]
    resolution_tier: Optional[str]
    source: str


class VisitsPage(BaseModel):
    items: List[VisitItem]
    total: int
    limit: int
    offset: int


class CameraItem(BaseModel):
    camera_id: str
    label: Optional[str]
    first_seen_at: str
    last_seen_at: str


# ----------------------------------------------------------------------------
# Endpoints de reportes
# ----------------------------------------------------------------------------

@router.get("/reports/summary", response_model=SummaryResponse)
def get_summary(filters: VisitFilters = Depends(get_filters)):
    data = _repo.summary(filters)
    data["date_from"] = filters.date_from
    data["date_to"] = filters.date_to
    return data


@router.get("/reports/timeseries", response_model=List[TimeseriesPoint])
def get_timeseries(
    granularity: str = Query("hour", pattern="^(hour|day)$"),
    filters: VisitFilters = Depends(get_filters),
):
    return _repo.timeseries(filters, granularity=granularity)


@router.get("/reports/breakdown", response_model=List[BreakdownItem])
def get_breakdown(
    by: str = Query("gender", pattern="^(gender|age_range|camera)$"),
    filters: VisitFilters = Depends(get_filters),
):
    return _repo.breakdown(filters, by=by)


@router.get("/reports/gender-age-matrix", response_model=List[GenderAgeCell])
def get_gender_age_matrix(filters: VisitFilters = Depends(get_filters)):
    return _repo.gender_age_matrix(filters)


@router.get("/visits", response_model=VisitsPage)
def list_visits(
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    order_by: str = Query("started_at"),
    order_dir: str = Query("desc", pattern="^(asc|desc)$"),
    filters: VisitFilters = Depends(get_filters),
):
    items, total = _repo.query_visits(
        filters, limit=limit, offset=offset,
        order_by=order_by, order_dir=order_dir,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/cameras", response_model=List[CameraItem])
def list_cameras():
    return _repo.list_cameras()


@router.get("/export/visits.csv")
def export_visits_csv(filters: VisitFilters = Depends(get_filters)):
    rows = _repo.export_rows(filters)

    buf = io.StringIO()
    fieldnames = [
        "id", "person_uid", "track_id", "camera_id", "started_at", "ended_at",
        "local_date", "local_hour", "dwell_seconds", "gender",
        "gender_confidence", "age_range", "age_years", "classified",
        "samples", "native_face_w", "frame_width", "frame_height",
        "resolution_tier", "source",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    buf.seek(0)

    filename = f"visitas_{filters.date_from}_a_{filters.date_to}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ----------------------------------------------------------------------------
# Estado en vivo
# ----------------------------------------------------------------------------

@router.get("/live/stats")
def get_live_stats():
    return live_state.snapshot()


@router.get("/live/stream")
async def stream_live():
    queue = live_state.subscribe()

    async def event_generator():
        try:
            # Snapshot inicial para que el cliente no espere al primer frame
            for snap in live_state.snapshot().values():
                yield f"data: {json.dumps(snap)}\n\n"
            while True:
                try:
                    snap = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(snap)}\n\n"
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            live_state.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
