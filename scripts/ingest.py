"""
scripts/ingest.py - Ingestor headless: lee un video, una webcam o una
URL RTSP y envia los frames al WebSocket de SERVER-IA, igual que lo
haria el cliente Amazonas View (windows_managers_view), sin necesitar
PyQt6 ni el SDK de Hikvision/Dahua.

Permite demostrar el pipeline end-to-end (deteccion + demografia +
persistencia + dashboard en vivo) usando el video de muestra del repo,
la webcam local, o una camara IP real.

Uso:
    python scripts/ingest.py --source "159458-818908448.mp4"
    python scripts/ingest.py --source 0                      # webcam
    python scripts/ingest.py --source rtsp://user:pass@ip/stream
    python scripts/ingest.py --source 0 --downscale 640x480   # forzar baja resolucion
    python scripts/ingest.py --source video.mp4 --camera-id 3 --loop
"""

import argparse
import asyncio
import base64
import json
import sys
import time
from pathlib import Path

import cv2

try:
    import websockets
except ImportError:
    print("[ERR] Falta 'websockets'. Instala con: pip install websockets")
    sys.exit(1)


def parse_source(raw: str):
    """Un digito -> indice de camara local (int). Cualquier otra cosa
    (ruta de archivo o URL rtsp/http) se pasa tal cual a cv2.VideoCapture."""
    if raw.isdigit():
        return int(raw)
    return raw


def parse_resolution(raw: str):
    if not raw:
        return None
    w, h = raw.lower().split("x")
    return int(w), int(h)


def encode_frame(frame, quality: int = 80) -> str:
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("No se pudo codificar el frame a JPEG")
    return base64.b64encode(buf.tobytes()).decode("ascii")


async def run(args) -> int:
    url = f"ws://{args.host}:{args.port}/ws/Personal%20de%20Amazonas"
    print(f"[*] Conectando a {url}")

    source = parse_source(args.source)
    target_size = parse_resolution(args.downscale)

    async with websockets.connect(url, max_size=20 * 1024 * 1024) as ws:
        greeting = await ws.recv()
        print(f"[*] Servidor: {greeting[:200]}")

        frame_interval = 1.0 / args.fps if args.fps > 0 else 0.0
        total_sent = 0
        total_errors = 0

        while True:
            cap = cv2.VideoCapture(source)
            if not cap.isOpened():
                print(f"[ERR] No se pudo abrir la fuente: {args.source}")
                return 1

            while True:
                t0 = time.time()
                ok, frame = cap.read()
                if not ok:
                    break

                if target_size is not None:
                    frame = cv2.resize(frame, target_size, interpolation=cv2.INTER_AREA)

                payload = {
                    "data": {
                        "image": encode_frame(frame, args.quality),
                        "roi_activate": False,
                        "camera_id": args.camera_id,
                        "cosmetics_enabled": False,
                    }
                }

                try:
                    await ws.send(json.dumps(payload))
                    response_raw = await ws.recv()
                    response = json.loads(response_raw)
                    data = response.get("data", {})
                    status = data.get("status")
                    total_sent += 1

                    if status == "success":
                        meta = data.get("metadata", {})
                        demo = meta.get("demographics", {})
                        if total_sent % args.log_every == 0:
                            print(
                                f"  frame={total_sent} "
                                f"personas_en_area={meta.get('persons_in_area')} "
                                f"clasificados={demo.get('total_classified', 0)} "
                                f"pendientes={demo.get('total_pending', 0)} "
                                f"t={data.get('processing_time', 0):.3f}s"
                            )
                    elif status == "dropped":
                        pass  # cola llena, frame descartado (normal bajo carga)
                    else:
                        total_errors += 1
                        print(f"  [WARN] status={status}: {data.get('message', '')}")
                except Exception as e:
                    total_errors += 1
                    print(f"  [ERR] {e}")

                if frame_interval > 0:
                    elapsed = time.time() - t0
                    sleep_for = frame_interval - elapsed
                    if sleep_for > 0:
                        await asyncio.sleep(sleep_for)

            cap.release()

            if not args.loop:
                break
            print("[*] Fin de video, reiniciando (--loop activo)")

    print(f"\n[*] Listo. frames enviados={total_sent} errores={total_errors}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True,
                       help="Ruta de video, indice de webcam (0,1,...) o URL rtsp/http")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--camera-id", type=int, default=1)
    parser.add_argument("--fps", type=float, default=10.0,
                       help="FPS objetivo de envio (0 = tan rapido como se pueda)")
    parser.add_argument("--quality", type=int, default=80, help="Calidad JPEG (1-100)")
    parser.add_argument("--downscale", default=None,
                       help="Forzar resolucion, ej. 640x480 (simula camara de baja resolucion)")
    parser.add_argument("--loop", action="store_true", help="Repetir el video al terminar")
    parser.add_argument("--log-every", type=int, default=10,
                       help="Imprimir progreso cada N frames")
    args = parser.parse_args()

    try:
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        print("\n[*] Interrumpido por el usuario")
        return 0


if __name__ == "__main__":
    sys.exit(main())
