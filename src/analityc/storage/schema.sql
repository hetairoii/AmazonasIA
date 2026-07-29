-- ============================================================================
-- storage/schema.sql - Esquema SQLite para el historico de visitas/detecciones.
-- ============================================================================
-- Diseno: cada fila de `visits` es UNA visita completa (una persona que entro
-- y salio del area, o cuyo track expiro). Se persisten TAMBIEN las visitas
-- sin clasificar (`classified=0`, gender/age_range='Desconocido') para poder
-- medir cobertura de clasificacion -- esto es intencional y distinto del CSV
-- legado (visitas.csv), que descarta esas filas.
-- ============================================================================

CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cameras (
    camera_id       TEXT PRIMARY KEY,
    label           TEXT,
    first_seen_at   TEXT NOT NULL,
    last_seen_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS visits (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    person_uid          TEXT,               -- UUID de Re-ID (ArcFace), NULL si no disponible
    track_id            INTEGER,
    camera_id           TEXT NOT NULL,
    started_at          TEXT NOT NULL,      -- ISO8601 UTC
    ended_at            TEXT NOT NULL,      -- ISO8601 UTC
    local_date          TEXT NOT NULL,      -- YYYY-MM-DD en REPORT_TIMEZONE (precalculado)
    local_hour          INTEGER NOT NULL,   -- 0-23 en REPORT_TIMEZONE (precalculado)
    dwell_seconds       INTEGER NOT NULL,
    gender              TEXT NOT NULL,      -- 'Hombre' | 'Mujer' | 'Desconocido'
    gender_confidence   REAL,
    age_range           TEXT NOT NULL,      -- '0-12'..'65+' | 'Desconocido'
    age_years           REAL,
    age_confidence      REAL,
    classified          INTEGER NOT NULL,   -- 0/1: 0 si gender o age_range son 'Desconocido'
    samples             INTEGER,
    native_face_w        REAL,              -- ancho de cara nativo (sin upscale) en px
    frame_width         INTEGER,
    frame_height        INTEGER,
    resolution_tier     TEXT,               -- 'low' | 'medium' | 'high'
    source              TEXT NOT NULL,      -- 'exit_roi' | 'track_timeout'
    created_at          TEXT NOT NULL       -- ISO8601 UTC, momento de insercion
);

CREATE INDEX IF NOT EXISTS idx_visits_local_date        ON visits(local_date);
CREATE INDEX IF NOT EXISTS idx_visits_date_camera        ON visits(local_date, camera_id);
CREATE INDEX IF NOT EXISTS idx_visits_date_gender        ON visits(local_date, gender);
CREATE INDEX IF NOT EXISTS idx_visits_date_age           ON visits(local_date, age_range);
CREATE INDEX IF NOT EXISTS idx_visits_person             ON visits(person_uid);
CREATE INDEX IF NOT EXISTS idx_visits_started_at         ON visits(started_at);
