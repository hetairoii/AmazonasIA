"""Descarga el modelo YOLO de personas (yolo11m.pt) a models/base/.

Ultralytics descarga automaticamente el modelo desde el release oficial
de github si no existe localmente. Este script aprovecha eso y luego
mueve el archivo al directorio canonico del proyecto.

Con --openvino, tambien exporta el modelo a formato OpenVINO FP16 --
en teoria da ~2-3x mas FPS en CPUs Intel. ADVERTENCIA: en pruebas en el
hardware de referencia (i7-1195G7 + Windows) la combinacion ultralytics
8.3.228 + openvino 2025.2.0 produjo un segmentation fault nativo al
correr inferencia sobre este backend. El export en si (este script) es
inofensivo -- solo escribe archivos -- pero USARLO en produccion
requiere setear AMAZONAS_USE_OPENVINO=true explicitamente (ver
runtime_profile.py) y validar primero en tu maquina especifica que no
crashea. Por eso NO se activa automaticamente aunque no haya GPU.

Uso:
    python scripts/setup_models.py                # solo descarga el .pt
    python scripts/setup_models.py --openvino      # tambien exporta OpenVINO
"""

import argparse
import os
import shutil
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = THIS_DIR.parent
MODELS_BASE = PROJECT_ROOT / "models" / "base"
YOLO_NAME = "yolo11m.pt"
YOLO_DEST = MODELS_BASE / YOLO_NAME


def step(m): print(f"\n[*] {m}")
def ok(m):   print(f"  [OK] {m}")
def err(m):  print(f"  [ERR] {m}")


def download_yolo() -> int:
    if YOLO_DEST.exists():
        size_mb = YOLO_DEST.stat().st_size / 1e6
        ok(f"Modelo ya existe: {YOLO_DEST} ({size_mb:.0f}MB)")
        return 0

    MODELS_BASE.mkdir(parents=True, exist_ok=True)

    step(f"Descargando {YOLO_NAME} via ultralytics")
    try:
        from ultralytics import YOLO
    except ImportError:
        err("ultralytics no instalado. Corre: pip install -r requirements.txt")
        return 1

    try:
        # Ultralytics descarga el .pt al cwd si no existe.
        model = YOLO(YOLO_NAME)
        # El path real del archivo descargado vive en model.ckpt_path o
        # se busca en el cwd con el nombre estandar.
        src_candidate = Path.cwd() / YOLO_NAME
        if not src_candidate.exists():
            # Fallback: ultralytics guarda en ~/.cache si cambio la api.
            for p in (Path.cwd(), Path.home() / ".cache" / "ultralytics"):
                cand = p / YOLO_NAME
                if cand.exists():
                    src_candidate = cand
                    break
        if not src_candidate.exists():
            err(f"No se encuentra {YOLO_NAME} tras la descarga")
            return 1

        shutil.move(str(src_candidate), str(YOLO_DEST))
        size_mb = YOLO_DEST.stat().st_size / 1e6
        ok(f"Movido a {YOLO_DEST} ({size_mb:.0f}MB)")
    except Exception as e:
        err(f"Descarga fallo: {e}")
        return 1
    return 0


def export_openvino() -> int:
    """Exporta yolo11m.pt a OpenVINO FP16 junto al .pt original
    (yolo11m_openvino_model/). HardwareProfile.resolve_person_model_path()
    detecta este directorio automaticamente en CPU-only y lo prefiere
    sobre el .pt (~2-3x mas FPS en CPUs Intel)."""
    export_dir = MODELS_BASE / f"{YOLO_DEST.stem}_openvino_model"
    if (export_dir / f"{YOLO_DEST.stem}.xml").exists():
        ok(f"Export OpenVINO ya existe: {export_dir}")
        return 0

    step("Exportando a OpenVINO FP16 (acelera CPU Intel ~2-3x)")
    try:
        from ultralytics import YOLO
        model = YOLO(str(YOLO_DEST))
        model.export(format="openvino", half=True)
        # Ultralytics exporta junto al .pt de origen con el sufijo
        # estandar "_openvino_model".
        if not (export_dir / f"{YOLO_DEST.stem}.xml").exists():
            err(f"Export OpenVINO no genero {export_dir}")
            return 1
        ok(f"Export OpenVINO listo en {export_dir}")
    except Exception as e:
        err(f"Export OpenVINO fallo (no bloqueante, se usara .pt): {e}")
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--openvino", action="store_true",
        help=(
            "Tambien exportar a OpenVINO FP16 (opt-in, NO automatico -- "
            "ver advertencia de segfault en el docstring de este archivo)"
        ),
    )
    args = parser.parse_args()

    print("=" * 70)
    print(f"Setup: {YOLO_NAME} (YOLO COCO para deteccion de personas)")
    print("=" * 70)

    rc = download_yolo()
    if rc != 0:
        return rc

    if args.openvino:
        # No bloqueante: si el export falla, el pipeline sigue
        # funcionando con el .pt original via PyTorch CPU. Para
        # USARLO en inferencia hace falta ADEMAS setear
        # AMAZONAS_USE_OPENVINO=true (ver runtime_profile.py) tras
        # validar que no crashea en esta maquina especifica.
        export_openvino()
    else:
        ok(
            "Export OpenVINO omitido (usa --openvino para generarlo; "
            "requiere ademas AMAZONAS_USE_OPENVINO=true para activarlo)"
        )

    print("=" * 70)
    ok("YOLO listo en models/base/.")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
