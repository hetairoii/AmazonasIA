# ============================================================================
# SERVER-IA Amazonas - imagen CPU (sin GPU/CUDA)
# ============================================================================
# Para GPU, usa requirements.txt (con --extra-index-url de pytorch cu118)
# y una imagen base con CUDA en vez de esta.
#
# IMPORTANTE: los pesos de models/classifiers/ (*.onnx, *.caffemodel) son
# Git LFS. Corre `git lfs pull` ANTES de `docker build`, si no la imagen
# construye pero el pipeline de demografia falla al arrancar.
# ============================================================================

# -- Etapa 1: build del dashboard (Vite + React) -----------------------------
FROM node:20-slim AS dashboard-build
WORKDIR /dashboard
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci
COPY dashboard/ ./
RUN npm run build

# -- Etapa 2: servidor Python -------------------------------------------------
FROM python:3.12-slim AS server

RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# requirements-cpu.txt fija torch==2.7.1 SIN sufijo, que en Windows
# resuelve al build CPU-only por default de PyPI -- pero en Linux el
# default de PyPI para esa misma linea es el build CUDA (arrastra
# ~2GB de wheels nvidia_*). El extra-index-url de pytorch.org fuerza
# el build CPU tambien en Linux.
COPY requirements-cpu.txt .
RUN pip install --no-cache-dir -r requirements-cpu.txt \
        --extra-index-url https://download.pytorch.org/whl/cpu

COPY . .
COPY --from=dashboard-build /dashboard/dist ./dashboard/dist

# Descarga yolo11m.pt (person detector). Los clasificadores demograficos
# (models/classifiers/*.onnx, *.caffemodel) deben venir via `git lfs pull`
# ANTES de construir la imagen -- se copian con `COPY . .` de arriba.
RUN python scripts/setup_models.py

ENV SERVER_HOST=0.0.0.0 \
    SERVER_PORT=9000 \
    INFERENCE_DEVICE=cpu \
    PYTHONUNBUFFERED=1

EXPOSE 9000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
    CMD curl -f http://localhost:9000/health || exit 1

CMD ["python", "main.py", "--host", "0.0.0.0", "--port", "9000"]
