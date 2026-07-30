# SERVER-IA Amazonas

Servidor FastAPI + WebSocket de inferencia de visión por computadora para
**detección de personas con analítica retail** (demografía género/edad,
face re-identification, conteo único, atención vendedor-cliente,
monitoreo de stock). 

Es el backend de inferencia del cliente
[Amazonas View / windows_managers_view](../windows_managers_view) — el cliente
envía frames por WebSocket y recibe la imagen anotada + metadata en JSON.

## Arquitectura

```
Cliente (Amazonas View / windows_managers_view)
      │
      │  WebSocket  ws://<host>:9000/ws/Personal%20de%20Amazonas
      │  (msgpack o JSON; frames base64/bytes)
      ▼
SERVER-IA  (este repo)
      │
      ├─ FastAPI + uvicorn         (src/app/app.py)
      ├─ ClientWorker por cliente  (cola asyncio, drop-head)
      └─ PersonAmazonas            (src/analityc/core/person_amazona_inference.py)
            │
            ├─ YOLO11m  → detección de personas (COCO clase 0)
            ├─ BoTSORT  → tracking estable con Kalman + IoU
            ├─ YuNet    → detector facial + 5 keypoints
            ├─ InsightFace genderage.onnx  → género/edad ensemble
            ├─ ArcFace  w600k_r50.onnx     → embeddings 512-d para Re-ID
            └─ Caffe age/gender_net        → fallback ensemble
```

## Requisitos

- Python **3.10+** (probado en 3.11 y 3.12)
- Windows / Linux. Las rutas del código son agnósticas al SO.
- (Opcional pero recomendado) GPU NVIDIA con CUDA 11.8 y drivers actualizados.
- **Git LFS** instalado para descargar los pesos del repo.

## Instalación

### 1. Clonar con LFS

```bash
git lfs install              # solo la primera vez
git clone <url-del-repo> SERVER-IA
cd SERVER-IA
git lfs pull                 # baja los .onnx, .caffemodel, .pb
```

### 2. Crear entorno virtual + instalar dependencias

**Con GPU NVIDIA (CUDA 11.8):**
```bash
python -m venv venv
source venv/bin/activate   # Windows: .\venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu118
```

**Sin GPU (CPU-only, ej. laptops Intel):**
```bash
python -m venv venv
source venv/bin/activate   # Windows: .\venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements-cpu.txt
```

`requirements-cpu.txt` instala torch/onnxruntime en su variante CPU y
OpenVINO. El pipeline detecta automaticamente la ausencia de GPU
(`hardware_available.py`) y activa el `HardwareProfile` de
`runtime_profile.py`: descarta el ensemble Caffe (mas debil y pesado)
cuando InsightFace esta disponible, reduce el TTA y clasifica cada 3
frames en vez de cada frame. Ver [Rendimiento en CPU](#rendimiento-en-cpu).

### 3. Descargar pesos restantes

El repo incluye (vía Git LFS):
- `models/classifiers/genderage.onnx`         (InsightFace, 1.3 MB)
- `models/classifiers/w600k_r50.onnx`         (ArcFace,    ~167 MB)
- `models/classifiers/face_detection_yunet_2023mar.onnx` (YuNet, 230 KB)
- `models/classifiers/age_net.caffemodel`     (Caffe edad, 44 MB)
- `models/classifiers/gender_net.caffemodel`  (Caffe género, 44 MB)
- `models/classifiers/opencv_face_detector_uint8.pb` (Res10 SSD, 2.6 MB)
- `models/classifiers/age_deploy.prototxt`, `gender_deploy.prototxt`,
  `opencv_face_detector.pbtxt`

Falta descargar el detector de personas YOLO11m:

```bash
python scripts/setup_models.py
```

Este script usa la API de `ultralytics` para bajar `yolo11m.pt` (~40 MB)
desde el release oficial de GitHub y lo mueve a `models/base/yolo11m.pt`.

Si quieres re-descargar/verificar también el ArcFace puedes correr:

```bash
python scripts/setup_face_embedding.py
```

## Ejecución

```bash
python main.py                       # 0.0.0.0:9000
python main.py --port 9001           # cambiar puerto
python main.py --host 127.0.0.1      # solo local
python main.py --reload              # auto-reload en dev
```

Verifica que está vivo:
```bash
curl http://localhost:9000/
curl http://localhost:9000/health
```

## Endpoint WebSocket

**URL:** `ws://<host>:9000/ws/Personal%20de%20Amazonas`

**Mensaje del cliente → servidor** (JSON o msgpack):
```jsonc
{
  "data": {
    "image": "<base64 jpeg>",          // o bytes msgpack
    "roi_coordinates": [[500,250],[900,250],[1040,560],[600,560]],
    "roi_activate": true,
    "entrega_roi_coordinates": [],     // verde (estante), opcional
    "entrega_roi_activate": false,
    "prueba1_roi_coordinates": [],     // violeta 1, opcional
    "prueba1_roi_activate": false,
    "prueba2_roi_coordinates": [],     // violeta 2, opcional
    "prueba2_roi_activate": false,
    "cosmetics_enabled": false,        // default: OFF (solo personas)
    "camera_id": 1
  }
}
```

**Respuesta del servidor → cliente:**
```jsonc
{
  "data": {
    "camera_id": 1,
    "status": "success",
    "processing_time": 0.123,
    "processed_image": "data:image/jpeg;base64,...",
    "metadata": {
      "frame_number": 42,
      "persons_inside": 3,
      "persons_in_area": 7,
      "active_tracks": 5,
      "entry_counts": {"Hombres": 4, "Mujeres": 2, "Niños": 1, "Personas": 0},
      "people_counter": { "total_unique": 7, ... },
      "demographics":   { "Hombres": 4, "Mujeres": 2, "Niños": 1, ... },
      "attendance":     { "attended_count": 0, ... },
      "seller_efficiency": { ... },
      "stock":          { ... }
    }
  }
}
```

## Estructura del repo

```
SERVER-IA/
├── main.py                                    Entry point (uvicorn)
├── requirements.txt                           GPU (CUDA 11.8)
├── requirements-cpu.txt                       CPU-only (OpenVINO opcional)
├── requirements-dev.txt                       pytest
├── Dockerfile, docker-compose.yml             Build multi-stage (dashboard + servidor)
├── .gitignore / .gitattributes / .dockerignore
├── README.md
├── dashboard/                                 SPA React (Vite+TS+Tailwind+Recharts)
│   └── dist/                                  Build servido por FastAPI en "/"
├── tests/                                     pytest (repositorio, resolution, API)
├── scripts/
│   ├── setup_models.py                        Descarga yolo11m.pt (+ export OpenVINO opcional)
│   ├── setup_face_embedding.py                Descarga ArcFace
│   ├── seed_demo_data.py                      Visitas sinteticas para demo
│   ├── backfill_from_csv.py                   Importa CSV/JSONL legado a SQLite
│   ├── ingest.py                              Ingestor headless (video/webcam/RTSP)
│   └── benchmark_resolution.py                Cobertura/FPS por resolucion
├── models/
│   ├── base/                                  YOLO (descarga con setup_models.py)
│   └── classifiers/                           ONNX + Caffe (LFS)
├── output/                                    DB SQLite, logs, screenshots (gitignored)
└── src/
    ├── __init__.py
    ├── analityc/
    │   ├── config/
    │   │   ├── __init__.py
    │   │   └── config.py                      Rutas + thresholds + ENV vars
    │   ├── storage/                           Persistencia SQLite del historico
    │   │   ├── schema.sql / db.py / models.py
    │   │   ├── repository.py                  VisitRepository (consultas de reportes)
    │   │   └── writer.py                      Cola + hilo escritor (no bloqueante)
    │   └── core/
    │       ├── __init__.py
    │       ├── person_amazona_inference.py    PersonAmazonas (clase ppal)
    │       ├── hardware_available.py          Deteccion CPU/GPU
    │       ├── runtime_profile.py             HardwareProfile (ajustes CPU vs GPU)
    │       ├── analytics/
    │       │   ├── config.py                  AnalyticsConfig (thresholds demografia)
    │       │   ├── resolution.py               ResolutionProfile (umbrales por resolucion)
    │       │   ├── enhance.py                  CLAHE/denoise + super-resolucion opcional
    │       │   ├── demographics.py            Genero/edad ensemble (YuNet+InsightFace+Caffe)
    │       │   ├── face_reidentifier.py       Embeddings ArcFace + DB persistente
    │       │   ├── people_counter.py          Conteo unico
    │       │   ├── attendance_tracker.py      Proximidad vendedor-cliente
    │       │   ├── seller_efficiency.py       Metricas + premio horario
    │       │   └── stock_monitor.py           Monitoreo de productos por ROI
    │       └── utils/
    │           ├── overlay.py                 Paneles UI sobre el frame
    │           └── logger.py                  Logs CSV + JSONL (legado)
    └── app/
        ├── __init__.py
        ├── app.py                             FastAPI + WebSocket + static dashboard
        ├── server.py                          Wrapper uvicorn en hilo
        ├── live_state.py                      Estado en vivo por camara (SSE)
        └── api/
            └── reports.py                     Router /api/v1 (reportes)
```

## Variables de entorno

Todas las rutas/thresholds clave se pueden sobreescribir sin tocar código:

| Variable | Default | Descripción |
|---|---|---|
| `MODELS_DIR` | `<repo>/models/base` | Dónde buscar los `.pt` |
| `OUTPUT_DIR` | `<repo>/output` | Dónde guardar logs/screenshots |
| `MODEL_PATH_AMAZONAS` | `models/cosmeticos/weights/best.pt` | Modelo de productos (opcional) |
| `CONFIDENCE_THRESHOLD` | `0.12` | Confianza mínima |
| `IOU_THRESHOLD` | `0.30` | IoU para NMS |
| `INFERENCE_DEVICE` | `auto` | `cpu`, `cuda:0`, etc. |
| `SERVER_HOST` | `0.0.0.0` | Bind host |
| `SERVER_PORT` | `9000` | Puerto WebSocket |
| `CONFIG_RELOAD` | `false` | Releer ENV en cada `get_config()` |
| `REPORTS_DB_PATH` | `<repo>/output/amazonas.db` | Ruta de la base SQLite del historico de visitas |
| `REPORT_TIMEZONE` | `America/Caracas` | Zona horaria para `local_date`/`local_hour` (filtros "por dia" del dashboard) |
| `AMAZONAS_USE_OPENVINO` | `false` | Activa el export OpenVINO en inferencia (ver advertencia de segfault en [Rendimiento en CPU](#rendimiento-en-cpu)) |

## Modelo de cosméticos (opcional)

El procesador soporta opcionalmente detección de 16 SKUs cosméticos. Por
defecto `cosmetics_enabled=False` y NO se carga ese modelo (solo
detección de personas + demografía). El cliente puede activarlo enviando
`cosmetics_enabled: true` en el payload del WebSocket.

Si quieres usarlo, coloca tu modelo entrenado en:
```
models/cosmeticos/weights/best.pt
```
o exporta `MODEL_PATH_AMAZONAS=/ruta/a/tu/best.pt`.

## Historico de visitas y dashboard

Cada visita completa (persona que entra y sale del area, o cuyo track
expira) se persiste en SQLite (`output/amazonas.db`, WAL) desde
`src/analityc/storage/`. A diferencia del CSV legado
(`output/visitas.csv`), aqui **si se guardan las visitas sin
clasificar** (`classified=0`) -- necesario para medir cobertura de
clasificacion, sobre todo en camaras de baja resolucion.

Un dashboard SPA (React + Vite, en `dashboard/`) consume la API de
reportes y se sirve automaticamente en `http://localhost:9000/` si
esta compilado:

```bash
cd dashboard
npm install
npm run build      # genera dashboard/dist/, que FastAPI sirve en "/"
cd ..
python main.py
```

En desarrollo del dashboard (hot-reload): `npm run dev` en `dashboard/`
(proxea `/api` a `http://localhost:9000` automaticamente, ver
`dashboard/vite.config.ts`).

### API de reportes (`/api/v1`)

| Endpoint | Descripcion |
|---|---|
| `GET /api/v1/reports/summary` | Totales, unicos, % clasificadas, permanencia media, hora pico |
| `GET /api/v1/reports/timeseries?granularity=hour\|day` | Serie temporal |
| `GET /api/v1/reports/breakdown?by=gender\|age_range\|camera` | Distribucion por dimension |
| `GET /api/v1/reports/gender-age-matrix` | Conteos genero x edad |
| `GET /api/v1/visits` | Visitas paginadas/ordenables |
| `GET /api/v1/cameras` | Camaras vistas |
| `GET /api/v1/export/visits.csv` | Export CSV de las visitas filtradas |
| `GET /api/v1/live/stats` / `GET /api/v1/live/stream` (SSE) | Estado en vivo por camara |

Todos los endpoints de reportes aceptan `date_from`, `date_to` (default:
hoy, en `REPORT_TIMEZONE`), `camera_id`, `gender` (repetible), `age_range`
(repetible), `include_unknown`, `min_dwell`.

## Scripts

| Script | Uso |
|---|---|
| `scripts/setup_models.py` | Descarga `yolo11m.pt`; `--openvino` exporta ademas a OpenVINO (ver advertencia abajo) |
| `scripts/seed_demo_data.py --days 30` | Genera visitas sinteticas realistas para demostrar el dashboard sin esperar dias reales |
| `scripts/backfill_from_csv.py` | Importa `output/visitas.csv` + `output/analytics_log_*.jsonl` legados a SQLite |
| `scripts/ingest.py --source video.mp4` | Ingestor headless: video/webcam/RTSP -> WebSocket, sin necesitar el cliente PyQt6 |
| `scripts/benchmark_resolution.py` | Mide cobertura de clasificacion y FPS por resolucion (nativa/480p/360p/240p) |

## Rendimiento en CPU

En un equipo sin GPU (probado en i7-1195G7, 4c/8t) el pipeline con el
ensemble completo corre a menos de 1 FPS. `HardwareProfile`
(`src/analityc/core/runtime_profile.py`) activa automaticamente en CPU:

- Descarta el par Caffe age/gender (88MB, el mas debil) si InsightFace
  esta disponible.
- `SessionOptions` de onnxruntime con threads acotados a la mitad de
  los cores logicos (evita sobre-suscripcion con el `ThreadPoolExecutor`
  de la API bajo carga concurrente).
- Clasifica cada 3 frames en vez de cada frame (el track vive varios
  segundos, sigue acumulando suficientes muestras).

**OpenVINO (`scripts/setup_models.py --openvino`): NO se activa por
defecto.** En pruebas, la combinacion `ultralytics 8.3.228` +
`openvino 2025.2.0` produjo un **segmentation fault nativo** al correr
inferencia en Windows, incluso con la misma forma de entrada usada al
exportar. Un crash del proceso es peor que un pipeline mas lento, asi
que usarlo requiere ademas `AMAZONAS_USE_OPENVINO=true` explicito, tras
validar que no crashea en tu maquina especifica.

## Docker

```bash
git lfs pull                 # los pesos ONNX/Caffe deben estar presentes ANTES del build
docker compose up --build
```

Sirve el dashboard + API en `http://localhost:9000/`. Multi-stage:
compila el dashboard (Node) y corre el servidor en Python 3.12-slim con
`requirements-cpu.txt`. **Verificado end-to-end**: build limpio, arranque
estable (`RestartCount=0`), dashboard y API responden con datos reales
sembrados dentro del contenedor (`docker exec <container> python
scripts/seed_demo_data.py --days 30`).

Dos problemas reales se encontraron y corrigieron durante la
verificacion: (1) `requirements-cpu.txt` fija `torch==2.7.1` sin sufijo,
que en Linux resuelve al build CUDA de PyPI por default (arrastra ~2GB de
wheels `nvidia_*` sin usarlos) -- se fuerza el build CPU con
`--extra-index-url https://download.pytorch.org/whl/cpu` en el
`Dockerfile`; (2) el contenedor entraba en crash-loop intermitente por
SQLite en modo WAL sobre el bind mount de Docker Desktop en Windows -- la
base ahora vive en un volumen nombrado (`db-data:/app/data`, ver
`docker-compose.yml`).

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

29 tests: consultas de `VisitRepository` (rango de fechas, timezone,
filtros, agregaciones), aritmetica de `ResolutionProfile`, y contrato
HTTP de la API (`TestClient`), todos contra una base SQLite aislada de
la real (`tests/conftest.py`).

## Integración con windows_managers_view

El cliente
[windows_managers_view](../windows_managers_view) se conecta automáticamente
seleccionando el layout **"Personal de Amazonas"** desde el combo de la
barra de estado. La URL del servidor se configura en el cliente; este repo
solo escucha en el puerto 9000 por defecto.

## Licencia

Uso interno ELDE — definir antes de publicar como público.
