"""
scripts/benchmark_resolution.py - Mide el impacto de la resolucion de
camara sobre deteccion de personas y clasificacion demografica.

Toma un video de muestra, lo remuestrea a varias resoluciones tipicas
de CCTV (nativa, 480p, 360p, 240p) y corre el pipeline completo
(PersonAmazonas.process_frame) en cada una, reportando:

  - FPS de procesamiento en CPU
  - Tracks de persona vistos y % con clasificacion de genero/edad
    ("cobertura")
  - Distribucion agregada de genero/edad por resolucion

Limitacion honesta: cada resolucion se trackea de forma INDEPENDIENTE
(BoTSORT no comparte estado entre corridas), asi que los track_id NO
corresponden 1:1 entre resoluciones. Esto NO es un benchmark de
"misma persona, distintas resoluciones" con ground-truth por individuo;
es una comparacion de cobertura y distribucion agregada, que es la
metrica relevante para el requisito de "funciona en camaras de baja
resolucion" (si la cobertura se desploma en 360p, el reporte del
dashboard quedaria vacio en la practica).

Uso:
    python scripts/benchmark_resolution.py
    python scripts/benchmark_resolution.py --video otro.mp4 --frames 200
"""

import argparse
import sys
import time
from pathlib import Path

import cv2

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parent
sys.path.insert(0, str(ROOT))

from src.analityc.core.person_amazona_inference import PersonAmazonas  # noqa: E402

# (label, target_size_or_None). None = resolucion nativa del video.
RESOLUTIONS = [
    ("nativa", None),
    ("480p", (854, 480)),
    ("360p", (640, 360)),
    ("240p", (426, 240)),
]


def run_resolution(video_path: str, target_size, max_frames: int, label: str) -> dict:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"No se pudo abrir el video: {video_path}")

    processor = PersonAmazonas(
        client_id=f"bench_{label}", device="cpu",
        min_time_in_roi=1, exit_frames_threshold=1,
    )

    n = 0
    t0 = time.time()
    last_shape = None
    last_meta = None
    while n < max_frames:
        ok, frame = cap.read()
        if not ok:
            break
        if target_size is not None:
            frame = cv2.resize(frame, target_size, interpolation=cv2.INTER_AREA)
        last_shape = frame.shape
        _, last_meta = processor.process_frame(
            frame, roi=None, activate_roi=False, camera_id=1
        )
        n += 1
    cap.release()

    elapsed = time.time() - t0
    fps = (n / elapsed) if elapsed > 0 else 0.0

    # OJO: processor._demographics NO sirve aqui. PersonAmazonas mantiene
    # estado por camara (_get_cam_state/_push_state/_pop_state) y
    # restaura los atributos "placeholder" del __init__ al salir de
    # process_frame -- el _demographics real que acumulo las cuentas
    # vive en processor.camera_states[camera_id], y la metadata que
    # process_frame() devuelve ya trae ese get_counts() empaquetado.
    counts = (last_meta or {}).get("demographics") or {
        "gender": {}, "age": {}, "combined": {},
        "total_classified": 0, "total_pending": 0, "total_unknown": 0,
    }
    classified = counts["total_classified"]
    unknown = counts["total_unknown"]
    pending = counts["total_pending"]
    total_tracks = classified + unknown + pending
    coverage_pct = (100.0 * classified / total_tracks) if total_tracks else 0.0

    h = last_shape[0] if last_shape is not None else 0
    w = last_shape[1] if last_shape is not None else 0

    return {
        "label": label,
        "resolution": f"{w}x{h}",
        "frames": n,
        "elapsed_sec": elapsed,
        "fps": fps,
        "tracks_total": total_tracks,
        "classified": classified,
        "unknown": unknown,
        "pending": pending,
        "coverage_pct": coverage_pct,
        "gender_counts": counts["gender"],
        "age_counts": counts["age"],
    }


def print_report(results: list):
    print("\n" + "=" * 104)
    print(
        f"{'Resolucion':<12}{'Frames':>8}{'FPS':>8}{'Tracks':>9}"
        f"{'Clasific.':>11}{'Cobertura%':>12}{'Hombres':>9}{'Mujeres':>9}"
    )
    print("-" * 104)
    for r in results:
        print(
            f"{r['resolution']:<12}{r['frames']:>8}{r['fps']:>8.2f}"
            f"{r['tracks_total']:>9}{r['classified']:>11}"
            f"{r['coverage_pct']:>12.1f}"
            f"{r['gender_counts'].get('Hombre', 0):>9}"
            f"{r['gender_counts'].get('Mujer', 0):>9}"
        )
    print("=" * 104)

    print("\nDistribucion de edad por resolucion:")
    for r in results:
        print(f"  {r['resolution']:<10} {r['age_counts']}")

    baseline = results[0]
    print(f"\nReferencia (mayor resolucion disponible): {baseline['resolution']}")
    for r in results[1:]:
        delta_cov = r["coverage_pct"] - baseline["coverage_pct"]
        print(
            f"  {r['resolution']:<10} cobertura {r['coverage_pct']:.1f}% "
            f"({delta_cov:+.1f} pts vs referencia), fps={r['fps']:.2f}"
        )

    print(
        "\nNota: cada resolucion trackea de forma independiente (BoTSORT no\n"
        "comparte estado entre corridas), asi que los track_id NO corresponden\n"
        "1:1 entre resoluciones. Esta tabla compara cobertura de clasificacion\n"
        "y distribucion agregada, no un match por persona/track individual."
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Benchmark de deteccion/clasificacion por resolucion"
    )
    parser.add_argument(
        "--video", default=str(ROOT / "159458-818908448.mp4"),
        help="Ruta al video de prueba (default: video de muestra del repo)",
    )
    parser.add_argument(
        "--frames", type=int, default=120,
        help="Numero de frames a procesar por resolucion (default: 120)",
    )
    args = parser.parse_args()

    if not Path(args.video).exists():
        print(f"[ERR] Video no encontrado: {args.video}")
        return 1

    results = []
    for label, size in RESOLUTIONS:
        print(f"\n[*] Procesando resolucion '{label}'...")
        r = run_resolution(args.video, size, args.frames, label)
        results.append(r)
        print(
            f"    frames={r['frames']} fps={r['fps']:.2f} "
            f"tracks={r['tracks_total']} clasificados={r['classified']} "
            f"({r['coverage_pct']:.1f}%) desconocidos={r['unknown']} "
            f"pendientes={r['pending']}"
        )

    print_report(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
