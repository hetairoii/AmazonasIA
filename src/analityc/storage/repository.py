"""
storage/repository.py - Consultas de reportes sobre la tabla `visits`.

Todas las consultas de agregacion usan las columnas precalculadas
`local_date` / `local_hour` (materializadas en insercion, ver models.py)
para poder filtrar "por dia" con un simple BETWEEN sobre un indice, sin
recalcular zona horaria en cada consulta.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from .db import Database, get_default_db
from .models import VisitFilters, VisitRecord

logger = logging.getLogger(__name__)

_EXPORT_HARD_CAP = 200_000

_VALID_ORDER_COLUMNS = {
    "started_at", "ended_at", "dwell_seconds", "gender", "age_range",
    "camera_id", "id",
}


class VisitRepository:
    def __init__(self, db: Optional[Database] = None):
        self._db = db or get_default_db()

    # -- Escritura -------------------------------------------------------

    def insert_visit(self, record: VisitRecord) -> int:
        row = record.to_row()
        self.upsert_camera(row["camera_id"])
        cols = ", ".join(row.keys())
        placeholders = ", ".join("?" for _ in row)
        sql = f"INSERT INTO visits ({cols}) VALUES ({placeholders})"
        conn = self._db.conn
        cur = conn.execute(sql, list(row.values()))
        return cur.lastrowid

    def upsert_camera(self, camera_id: str, label: Optional[str] = None):
        conn = self._db.conn
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO cameras (camera_id, label, first_seen_at, last_seen_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(camera_id) DO UPDATE SET
                last_seen_at = excluded.last_seen_at,
                label = COALESCE(cameras.label, excluded.label)
            """,
            (str(camera_id), label, now, now),
        )

    # -- Lectura -----------------------------------------------------------

    def query_visits(
        self,
        filters: VisitFilters,
        limit: int = 50,
        offset: int = 0,
        order_by: str = "started_at",
        order_dir: str = "desc",
    ) -> Tuple[List[Dict[str, Any]], int]:
        where_sql, params = filters.where_clause()
        order_by = order_by if order_by in _VALID_ORDER_COLUMNS else "started_at"
        order_dir = "ASC" if str(order_dir).lower() == "asc" else "DESC"
        limit = max(1, min(int(limit), 1000))
        offset = max(0, int(offset))

        conn = self._db.conn
        total = conn.execute(
            f"SELECT COUNT(*) AS c FROM visits WHERE {where_sql}", params
        ).fetchone()["c"]

        rows = conn.execute(
            f"""
            SELECT * FROM visits
            WHERE {where_sql}
            ORDER BY {order_by} {order_dir}
            LIMIT ? OFFSET ?
            """,
            params + [limit, offset],
        ).fetchall()

        return [dict(r) for r in rows], total

    def export_rows(self, filters: VisitFilters) -> List[Dict[str, Any]]:
        where_sql, params = filters.where_clause()
        conn = self._db.conn
        rows = conn.execute(
            f"""
            SELECT * FROM visits
            WHERE {where_sql}
            ORDER BY started_at ASC
            LIMIT ?
            """,
            params + [_EXPORT_HARD_CAP],
        ).fetchall()
        return [dict(r) for r in rows]

    def summary(self, filters: VisitFilters) -> Dict[str, Any]:
        where_sql, params = filters.where_clause()
        conn = self._db.conn

        row = conn.execute(
            f"""
            SELECT
                COUNT(*) AS total_visits,
                COUNT(DISTINCT CASE WHEN person_uid IS NOT NULL
                                    THEN person_uid END) AS unique_persons,
                SUM(classified) AS total_classified,
                AVG(dwell_seconds) AS avg_dwell_seconds,
                SUM(CASE WHEN gender = 'Hombre' THEN 1 ELSE 0 END) AS total_men,
                SUM(CASE WHEN gender = 'Mujer' THEN 1 ELSE 0 END) AS total_women
            FROM visits
            WHERE {where_sql}
            """,
            params,
        ).fetchone()

        peak_row = conn.execute(
            f"""
            SELECT local_hour, COUNT(*) AS c
            FROM visits
            WHERE {where_sql}
            GROUP BY local_hour
            ORDER BY c DESC
            LIMIT 1
            """,
            params,
        ).fetchone()

        total_visits = row["total_visits"] or 0
        total_classified = row["total_classified"] or 0
        classified_pct = (
            round(100.0 * total_classified / total_visits, 1)
            if total_visits else 0.0
        )

        return {
            "total_visits": total_visits,
            "unique_persons": row["unique_persons"] or 0,
            "classified_visits": total_classified,
            "classified_pct": classified_pct,
            "avg_dwell_seconds": round(row["avg_dwell_seconds"] or 0.0, 1),
            "total_men": row["total_men"] or 0,
            "total_women": row["total_women"] or 0,
            "peak_hour": peak_row["local_hour"] if peak_row else None,
        }

    def timeseries(
        self, filters: VisitFilters, granularity: str = "hour"
    ) -> List[Dict[str, Any]]:
        where_sql, params = filters.where_clause()
        conn = self._db.conn

        if granularity == "day":
            bucket_expr = "local_date"
        else:
            bucket_expr = "local_date || ' ' || printf('%02d', local_hour) || ':00'"

        rows = conn.execute(
            f"""
            SELECT
                {bucket_expr} AS bucket,
                COUNT(*) AS total,
                SUM(classified) AS classified,
                SUM(CASE WHEN gender = 'Hombre' THEN 1 ELSE 0 END) AS men,
                SUM(CASE WHEN gender = 'Mujer' THEN 1 ELSE 0 END) AS women
            FROM visits
            WHERE {where_sql}
            GROUP BY bucket
            ORDER BY bucket ASC
            """,
            params,
        ).fetchall()

        return [dict(r) for r in rows]

    def breakdown(self, filters: VisitFilters, by: str = "gender") -> List[Dict[str, Any]]:
        column = {
            "gender": "gender",
            "age_range": "age_range",
            "camera": "camera_id",
        }.get(by, "gender")

        where_sql, params = filters.where_clause()
        conn = self._db.conn
        rows = conn.execute(
            f"""
            SELECT {column} AS key, COUNT(*) AS count,
                   AVG(dwell_seconds) AS avg_dwell_seconds
            FROM visits
            WHERE {where_sql}
            GROUP BY {column}
            ORDER BY count DESC
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    def gender_age_matrix(self, filters: VisitFilters) -> List[Dict[str, Any]]:
        where_sql, params = filters.where_clause()
        conn = self._db.conn
        rows = conn.execute(
            f"""
            SELECT gender, age_range, COUNT(*) AS count
            FROM visits
            WHERE {where_sql}
            GROUP BY gender, age_range
            ORDER BY gender, age_range
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    def list_cameras(self) -> List[Dict[str, Any]]:
        conn = self._db.conn
        rows = conn.execute(
            "SELECT * FROM cameras ORDER BY last_seen_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def _now_iso() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
