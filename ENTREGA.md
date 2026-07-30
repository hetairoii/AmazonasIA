# Entrega — Amazonas 365

Resumen de lo implementado en `feature/demografia-dashboard`, sobre el repo
`Amazonas-IA` ("SERVER-IA"), para cumplir los dos requisitos de la prueba:

1. Detectar personas con precision **independiente de la resolucion de camara**,
   clasificandolas por edad y sexo.
2. **Almacenar** lo detectado y mostrarlo en un **dashboard** con reporte diario,
   filtrable por fecha/rango de fechas y por clasificaciones.

## Punto de partida

El repo ya traia un pipeline maduro (YOLO11m + BoTSORT + YuNet + InsightFace +
ArcFace Re-ID) para el requisito 1, pero calibrado con umbrales de calidad en
**pixeles absolutos** asumiendo CCTV de referencia a 1080p — en una camara de
480p el pipeline rechazaba a las personas *siempre* ("Persona muy lejana").
Y no existia ninguna persistencia consultable por fecha para el requisito 2:
solo un CSV sin timestamp que ademas **descartaba** las filas sin clasificar.

## Arquitectura

```mermaid
flowchart LR
    subgraph Ingesta
        CAM["Camara / video / webcam"] -->|WebSocket JSON/msgpack| WS["/ws/Personal de Amazonas"]
    end

    subgraph "SERVER-IA (FastAPI)"
        WS --> PA["PersonAmazonas\nYOLO11m + BoTSORT + YuNet\n+ InsightFace/ArcFace + ResolutionProfile"]
        PA -->|visita completa| VW["VisitWriter\n(cola + hilo escritor)"]
        VW --> DB[("SQLite WAL\noutput/amazonas.db")]
        PA --> LS["live_state\n(SSE)"]
        API["/api/v1/reports/*\n/api/v1/visits\n/api/v1/live/*"] --> DB
        API --> LS
    end

    subgraph Dashboard
        SPA["React + Vite\n(dashboard/dist, servido en /)"] -->|fetch/SSE| API
    end
```

## Lo que se construyo, por fase

| Fase | Que hace | Archivos clave |
|---|---|---|
| 1. Persistencia | SQLite WAL con `local_date`/`local_hour` precalculados; persiste **tambien** las visitas `Desconocido` (a diferencia del CSV legado) | `src/analityc/storage/` |
| 2. API de reportes | `/api/v1/reports/*`, `/visits`, `/cameras`, export CSV, `/live/stats` + SSE | `src/app/api/reports.py`, `src/app/live_state.py` |
| 3. Robustez baja resolucion | `ResolutionProfile` normaliza umbrales de tamano/blur segun resolucion real del frame; imgsz de YOLO adaptativo; CLAHE+denoise en tier bajo | `src/analityc/core/analytics/resolution.py`, `enhance.py` |
| 4. Rendimiento CPU | `HardwareProfile`: descarta Caffe, tuning de threads ONNX, TTA/clasificacion menos frecuente en CPU | `src/analityc/core/runtime_profile.py` |
| 5. Dashboard | SPA React con KPIs, graficos, tabla, filtros, panel en vivo | `dashboard/` |
| 6. Scripts/tests | Seed de datos demo, backfill, ingestor headless, benchmark, 29 tests | `scripts/`, `tests/` |

## Requisito 1: precision en baja resolucion

### El cambio central

Los umbrales de calidad (`analytics/config.py`) estaban calibrados en pixeles
absolutos para CCTV 1080p. `ResolutionProfile` (nuevo) convierte medidas
nativas del frame a su equivalente en 1080p antes de compararlas contra esos
umbrales, y relaja el piso de tamano de persona proporcionalmente (con un piso
absoluto propio para no aceptar ruido puro). El detector YOLO ademas sube su
`imgsz` a 960 en camaras de baja resolucion (<=480p) para recuperar tamano
relativo de personas lejanas.

### Evidencia controlada

- **Antes de la normalizacion**, un bbox de persona de 57×164 px en un frame
  de **720p** ya se rechazaba (`min=60x140`) — ni siquiera hacia falta bajar la
  resolucion para ver el problema.
- **Despues**, ese mismo tamaño de bbox pasa el gate (el piso efectivo en 720p
  es ~40×93 px, escalado por `ResolutionProfile.effective_min`).
- Prueba dirigida a **240p** (426×240, la resolucion mas baja probada): el
  pipeline clasifico una persona (genero+edad) en apenas **20 frames**, un
  tamaño de camara que antes de este cambio rechazaba sistematicamente por el
  gate de tamaño de persona.

### Benchmark de resolucion (`scripts/benchmark_resolution.py`)

Corrido sobre el video de muestra del repo (`159458-818908448.mp4`,
1280×720, **14.6 segundos**, 350 frames) remuestreado a 480p/360p/240p:

| Resolucion | FPS (CPU) | Tracks vistos | Clasificados | Cobertura |
|---|---|---|---|---|
| 1280×720 (nativa) | 0.61 | 54 | 6 | 11.1% |
| 854×480 | 0.44 | 51 | 2 | 3.9% |
| 640×360 | 0.59 | 50 | 3 | 6.0% |
| 426×240 | 0.71 | 44 | 0 | 0.0% |

**Lectura honesta de esta tabla:** no muestra una curva limpia de "mejor
resolucion = mejor cobertura", y es importante decir por que en vez de
esconderlo:

1. **14.6 segundos es muy poco tiempo.** El voting temporal por track exige
   varias muestras de calidad acumuladas (3 a 16 segun el bracket de tamaño)
   antes de comprometer una clasificacion. En un clip tan corto la mayoria de
   los tracks quedan "pendientes" (ver `pendientes=44-49` en el log completo),
   no "rechazados" — simplemente no les dio tiempo a converger. Los conteos de
   clasificados (0 a 6) son demasiado chicos para ser estadisticamente
   confiables.
2. **Downscale sintetico de un video ya comprimido en 720p no es lo mismo que
   una camara real de esa resolucion.** Reescalar hacia abajo un frame que ya
   paso por compresion H.264 a 720p acumula desenfoque de interpolacion
   ENCIMA de la compresion original — una camara real de 360p no tiene ese
   doble deterioro, porque nunca tuvo mas detalle que perder. Este benchmark
   es, por diseño, una prueba de estres bajo degradacion compuesta, no una
   comparacion limpia "misma escena, mejor sensor".

La evidencia mas representativa del fix es la prueba dirigida (240p, 20
frames, clasificacion exitosa) y la comparacion directa del gate de bbox
(57×164 rechazado en 720p antes → aceptado despues), no el benchmark de
14 segundos. Con una grabacion mas larga (varios minutos, tracks completos)
el benchmark deberia mostrar una curva mas clara; se deja el script listo
para volver a correrlo con material mas largo.

## Requisito 2: almacenamiento + dashboard

- SQLite persiste **toda** visita (clasificada o no) con fecha/hora en
  `REPORT_TIMEZONE`, permitiendo filtrar por dia o rango de dias con un
  `BETWEEN` sobre un indice.
- El dashboard (verificado en el navegador contra el servidor real, con 2941
  visitas sinteticas de 30 dias vía `seed_demo_data.py`):
  - Presets de fecha (Hoy/Ayer/7d/30d/personalizado) cambian correctamente
    los KPIs, graficos y tabla.
  - Filtros de genero/edad/incluir-sin-clasificar/permanencia minima
    verificados contra las requests reales a la API (`gender=Mujer` aparece
    en la URL al activar el chip, y el conteo cambia en consecuencia).
  - Granularidad automatica: rango de 1 dia usa buckets por hora, rango
    multi-dia cambia solo a buckets por dia.
  - Export CSV, paginacion de la tabla, tema claro/oscuro: verificados.
  - Panel en vivo (SSE) probado con `scripts/ingest.py` enviando el video de
    muestra al servidor real: `/api/v1/live/stats` reflejo correctamente los
    tracks activos y el registro de camara mientras el video se procesaba.

## Limitaciones conocidas / decisiones explicitas

- **OpenVINO deshabilitado por defecto.** `ultralytics 8.3.228` +
  `openvino 2025.2.0` produjo un segmentation fault nativo en Windows al
  correr inferencia (incluso con la misma forma de entrada usada al
  exportar). Queda como opt-in (`AMAZONAS_USE_OPENVINO=true`) tras validar
  en la maquina de destino — un crash es peor que un pipeline mas lento.
- **Docker: verificado end-to-end** (`docker compose up --build`). Se
  encontraron y corrigieron dos problemas reales durante la verificacion,
  no cosmeticos:
  1. `requirements-cpu.txt` fija `torch==2.7.1` sin sufijo. En Windows eso
     resuelve al build CPU-only por default de PyPI, pero en **Linux**
     (el contenedor) el default de PyPI para esa misma linea es el build
     CUDA — arrastraba ~2GB de wheels `nvidia_*` sin usarlos nunca. Fix:
     `--extra-index-url https://download.pytorch.org/whl/cpu` en el
     `Dockerfile`.
  2. El contenedor entraba en **crash-loop intermitente**
     (`sqlite3.OperationalError: disk I/O error`, 4 reinicios antes de
     estabilizar) al inicializar la base SQLite en modo WAL sobre el bind
     mount `./output:/app/output` de Docker Desktop en Windows. Es un
     problema conocido: WAL necesita mmap de memoria compartida entre el
     `.db` y sus archivos `-wal`/`-shm`, que no es confiable sobre ese tipo
     de bind mount cruzado Windows-Linux. Fix: la base SQLite ahora vive en
     un **volumen nombrado** (`db-data:/app/data`, ver `docker-compose.yml`)
     que usa el filesystem nativo de la VM Linux de Docker Desktop; el
     bind mount de `./output` se mantiene solo para fotos/logs, que no usan
     WAL y no tienen ese problema. Con el fix: `RestartCount=0`, arranca
     limpio, dashboard y API responden correctamente con datos reales.
- **Rendimiento en CPU**: ~0.6-0.8 FPS en un i7-1195G7 sin GPU con el
  ensemble completo. Suficiente para una demo/validacion, no para
  produccion con multiples camaras simultaneas sin GPU. `HardwareProfile`
  documenta las palancas ya aplicadas (Caffe descartado, TTA reducido,
  clasificacion cada 3 frames) y dejadas explicitas para ajustar mas si
  hace falta.
- **Backfill del CSV legado** (`scripts/backfill_from_csv.py`): el CSV no
  tiene timestamp real, asi que todas sus filas se importan con la fecha de
  modificacion del archivo (aproximacion documentada, no un dato real).

## Como probarlo

```bash
# 1. Instalar (CPU)
pip install -r requirements-cpu.txt
python scripts/setup_models.py
cd dashboard && npm install && npm run build && cd ..

# 2. Poblar datos de demo y arrancar
python scripts/seed_demo_data.py --days 30
python main.py

# 3. Abrir http://localhost:9000/ -- dashboard con 30 dias de datos

# 4. Probar deteccion real (video de muestra, en otra terminal)
python scripts/ingest.py --source "159458-818908448.mp4" --fps 5

# 5. Probar baja resolucion explicitamente
python scripts/ingest.py --source "159458-818908448.mp4" --downscale 426x240 --fps 5

# 6. Tests
pip install -r requirements-dev.txt
pytest tests/ -v

# 7. Benchmark de resolucion (opcional, ~10-15 min en CPU)
python scripts/benchmark_resolution.py
```

**O con Docker (verificado, un solo comando):**
```bash
git lfs pull
docker compose up --build
docker exec <nombre-del-contenedor> python scripts/seed_demo_data.py --days 30
# abrir http://localhost:9000/
```
