"""
scripts/backfill_from_csv.py - Importa el historico legado
(output/visitas.csv + output/analytics_log.jsonl) a la base de datos
SQLite, para que el dashboard tenga datos desde el primer arranque en
un despliegue que ya vino corriendo con el logging anterior.

LIMITACION IMPORTANTE (visitas.csv): el CSV legado
(Genero, Edad, Tiempo total de permanencia) NO tiene timestamp -- solo
duracion. No hay forma de reconstruir CUANDO ocurrio cada visita. Este
script le asigna la fecha de modificacion del archivo CSV a TODAS las
filas (mismo dia), lo cual es una aproximacion honesta, no un
timestamp real. Es preferible a perder los datos, pero el dashboard
mostrara todas esas visitas agrupadas en un solo dia.

analytics_log.jsonl SI tiene timestamp real por evento
(demographic_classified), asi que esas filas se importan con su fecha
correcta, aunque sin duracion (dwell_seconds=0, source='jsonl_backfill')
porque ese log no registra permanencia.

Uso:
    python scripts/backfill_from_csv.py
    python scripts/backfill_from_csv.py --csv output/visitas.csv --jsonl output/analytics_log.jsonl
"""

import argparse
import csv
import datetime
import json
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parent
sys.path.insert(0, str(ROOT))

from src.analityc.storage.models import VisitRecord  # noqa: E402
from src.analityc.storage.repository import VisitRepository  # noqa: E402

UNKNOWN = "Desconocido"


def parse_duration(hhmmss: str) -> int:
    parts = [int(p) for p in hhmmss.strip().split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    h, m, s = parts[-3:]
    return h * 3600 + m * 60 + s


def import_csv(csv_path: Path, repo: VisitRepository) -> int:
    if not csv_path.exists():
        print(f"[*] {csv_path} no existe, se omite")
        return 0

    mtime = datetime.datetime.fromtimestamp(
        csv_path.stat().st_mtime, tz=datetime.timezone.utc
    )
    count = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                dwell = parse_duration(row["Tiempo total de permanencia"])
            except Exception:
                continue
            gender = row.get("Genero", UNKNOWN) or UNKNOWN
            age_range = row.get("Edad", UNKNOWN) or UNKNOWN

            record = VisitRecord(
                camera_id="legacy",
                started_at=mtime - datetime.timedelta(seconds=dwell),
                ended_at=mtime,
                dwell_seconds=dwell,
                gender=gender,
                age_range=age_range,
                source="csv_backfill",
            )
            repo.insert_visit(record)
            count += 1
    print(f"[OK] {count} visitas importadas de {csv_path} "
          f"(fecha aproximada: {mtime.date().isoformat()}, sin timestamp real en el CSV)")
    return count


def import_jsonl(jsonl_path: Path, repo: VisitRepository) -> int:
    """El log JSONL emite 'demographic_classified' repetidamente por
    track_id mientras el voting converge (potencialmente cientos de
    veces por track). Para no inflar el conteo de visitas, solo se
    importa UN registro por track_id: el ULTIMO evento visto (la
    clasificacion mas refinada antes de que el track terminara)."""
    if not jsonl_path.exists():
        print(f"[*] {jsonl_path} no existe, se omite")
        return 0

    last_by_track: dict = {}
    with open(jsonl_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("event") != "demographic_classified":
                continue
            data = entry.get("data", {})
            track_id = data.get("track_id")
            if track_id is None:
                continue
            try:
                ts = datetime.datetime.fromisoformat(entry["timestamp"])
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=datetime.timezone.utc)
            except Exception:
                continue
            # Sobrescribe: el ultimo evento leido para este track_id gana.
            last_by_track[track_id] = (ts, data)

    count = 0
    for track_id, (ts, data) in last_by_track.items():
        record = VisitRecord(
            camera_id="legacy",
            track_id=track_id,
            started_at=ts,
            ended_at=ts,
            dwell_seconds=0,
            gender=data.get("gender") or UNKNOWN,
            age_range=data.get("age_range") or UNKNOWN,
            source="jsonl_backfill",
        )
        repo.insert_visit(record)
        count += 1
    print(f"[OK] {count} tracks unicos importados de {jsonl_path} "
          f"(1 por track_id, ultima clasificacion; timestamp real, sin duracion)")
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=str(ROOT / "output" / "visitas.csv"))
    parser.add_argument("--jsonl", default=str(ROOT / "output" / "analytics_log.jsonl"))
    args = parser.parse_args()

    repo = VisitRepository()
    total = 0
    total += import_csv(Path(args.csv), repo)
    total += import_jsonl(Path(args.jsonl), repo)

    print(f"\n[*] Listo. {total} registros importados en total.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
