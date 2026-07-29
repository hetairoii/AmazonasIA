"""
scripts/seed_demo_data.py - Genera N dias de visitas sinteticas
realistas para poder demostrar el dashboard sin dejar una camara
corriendo dias enteros.

Distribucion: mas trafico en horas pico (12-14h, 18-20h), mezcla de
genero/edad plausible para retail, ~12% sin clasificar (simula la
cobertura real de camaras de distinta calidad), 2-3 camaras.

Uso:
    python scripts/seed_demo_data.py --days 30
    python scripts/seed_demo_data.py --days 7 --cameras 1,2,3 --reset
"""

import argparse
import datetime
import random
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parent
sys.path.insert(0, str(ROOT))

from src.analityc.storage.db import get_default_db  # noqa: E402
from src.analityc.storage.models import VisitRecord, new_person_uid  # noqa: E402
from src.analityc.storage.repository import VisitRepository  # noqa: E402

AGE_RANGES = ['0-12', '13-17', '18-25', '26-35', '36-50', '51-65', '65+']
AGE_WEIGHTS = [0.04, 0.06, 0.22, 0.28, 0.22, 0.13, 0.05]

# Trafico esperado por hora (0-23), pesos relativos. Pico mediodia y tarde.
HOUR_WEIGHTS = [
    0, 0, 0, 0, 0, 0,           # 0-5: cerrado
    1, 2, 4, 6, 7, 8,           # 6-11
    10, 9, 8, 7, 7, 8,          # 12-17
    10, 9, 6, 3, 1, 0,          # 18-23
]

UNKNOWN_RATE = 0.12


def weighted_choice(items, weights):
    return random.choices(items, weights=weights, k=1)[0]


def gen_visits_for_day(date: datetime.date, camera_ids: list, repo: VisitRepository,
                       reidentifier_pool: dict):
    total_hour_weight = sum(HOUR_WEIGHTS)
    n_visits = random.randint(60, 140)

    for _ in range(n_visits):
        hour = weighted_choice(list(range(24)), HOUR_WEIGHTS)
        if HOUR_WEIGHTS[hour] == 0:
            continue
        minute = random.randint(0, 59)
        second = random.randint(0, 59)
        local_naive = datetime.datetime.combine(
            date, datetime.time(hour, minute, second)
        )
        # Asumimos que la maquina local ya esta en la TZ de reporte;
        # convertimos a UTC sumando un offset fijo aproximado (esto es
        # solo para datos DEMO, no afecta produccion real).
        started_at_utc = local_naive.astimezone(datetime.timezone.utc)

        dwell = int(random.lognormvariate(4.2, 0.8))  # ~35s a varios min
        dwell = max(3, min(dwell, 3600))
        ended_at_utc = started_at_utc + datetime.timedelta(seconds=dwell)

        camera_id = random.choice(camera_ids)
        is_unknown = random.random() < UNKNOWN_RATE

        if is_unknown:
            gender = 'Desconocido'
            age_range = 'Desconocido'
            gender_conf = None
            age_years = None
            native_face_w = round(random.uniform(15, 35), 1)
        else:
            gender = 'Hombre' if random.random() < 0.52 else 'Mujer'
            age_range = weighted_choice(AGE_RANGES, AGE_WEIGHTS)
            gender_conf = round(random.uniform(0.78, 0.99), 3)
            lo, hi = (
                (0, 12) if age_range == '0-12' else
                (13, 17) if age_range == '13-17' else
                (18, 25) if age_range == '18-25' else
                (26, 35) if age_range == '26-35' else
                (36, 50) if age_range == '36-50' else
                (51, 65) if age_range == '51-65' else
                (65, 85)
            )
            age_years = round(random.uniform(lo, hi), 1)
            native_face_w = round(random.uniform(40, 140), 1)

        frame_w, frame_h = random.choice(
            [(1280, 720), (1280, 720), (854, 480), (640, 360)]
        )
        resolution_tier = 'high' if frame_h > 720 else (
            'medium' if frame_h > 480 else 'low'
        )

        # ~40% de las visitas reusan un person_uid ya visto ese dia
        # (personas recurrentes / re-identificadas), simulando Re-ID.
        pool_key = camera_id
        pool = reidentifier_pool.setdefault(pool_key, [])
        if pool and random.random() < 0.4:
            person_uid = random.choice(pool)
        else:
            person_uid = new_person_uid()
            pool.append(person_uid)
            if len(pool) > 200:
                pool.pop(0)

        record = VisitRecord(
            camera_id=str(camera_id),
            person_uid=person_uid,
            track_id=random.randint(100000, 999999),
            started_at=started_at_utc,
            ended_at=ended_at_utc,
            dwell_seconds=dwell,
            gender=gender,
            gender_confidence=gender_conf,
            age_range=age_range,
            age_years=age_years,
            samples=random.randint(3, 40),
            native_face_w=native_face_w,
            frame_width=frame_w,
            frame_height=frame_h,
            resolution_tier=resolution_tier,
            source=random.choice(['exit_roi', 'exit_roi', 'track_timeout']),
        )
        repo.insert_visit(record)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=30, help='Dias hacia atras a generar')
    parser.add_argument('--cameras', default='1,2', help='IDs de camara separados por coma')
    parser.add_argument('--reset', action='store_true', help='Borra la tabla visits antes de sembrar')
    parser.add_argument('--seed', type=int, default=42, help='Semilla aleatoria (reproducible)')
    args = parser.parse_args()

    random.seed(args.seed)
    camera_ids = [c.strip() for c in args.cameras.split(',') if c.strip()]

    db = get_default_db()
    if args.reset:
        db.conn.execute("DELETE FROM visits")
        db.conn.execute("DELETE FROM cameras")
        print("[*] Tabla visits/cameras limpiada")

    repo = VisitRepository(db)
    today = datetime.date.today()
    reidentifier_pool: dict = {}

    for i in range(args.days):
        date = today - datetime.timedelta(days=args.days - 1 - i)
        gen_visits_for_day(date, camera_ids, repo, reidentifier_pool)
        print(f"  [OK] {date.isoformat()}")

    total = db.conn.execute("SELECT COUNT(*) AS c FROM visits").fetchone()["c"]
    print(f"\n[*] Listo. {total} visitas totales en la base de datos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
