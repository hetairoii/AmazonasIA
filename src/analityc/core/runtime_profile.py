"""
core/runtime_profile.py - Perfil de ejecucion adaptativo segun hardware.

Envuelve hardware_available.device_hardware (ya existente) sin
modificarlo, y centraliza las decisiones de "que tan pesado correr el
pipeline" segun haya o no GPU CUDA disponible. En GPU se mantiene el
ensemble completo (comportamiento original). En CPU se recortan los
componentes mas caros y menos determinantes para no caer a FPS
impracticos en equipos sin GPU (ej. laptops Intel).

Este modulo es puramente ADITIVO: si algo falla al resolver una ruta o
crear SessionOptions, cada metodo cae a un default seguro equivalente
al comportamiento previo a su existencia.
"""

import logging
import os
from pathlib import Path
from typing import Any

from .hardware_available import device_hardware

logger = logging.getLogger(__name__)


class HardwareProfile:
    """Metodos de clase: no hay estado por instancia, es un singleton
    implicito (como device_hardware)."""

    _analytics_overrides_applied = False

    # -- Deteccion basica --------------------------------------------------

    @classmethod
    def is_cpu_only(cls) -> bool:
        return not bool(getattr(device_hardware, "cuda_available", False))

    @classmethod
    def cpu_count(cls) -> int:
        return os.cpu_count() or 4

    # -- ONNX Runtime --------------------------------------------------------

    @classmethod
    def intra_op_threads(cls) -> int:
        """El servidor atiende clientes concurrentes con un
        ThreadPoolExecutor de varios workers (ver app.py
        EXECUTOR_WORKERS). Si cada sesion ONNX ademas usa threading
        interno por defecto (todos los cores logicos), varias requests
        en paralelo sobre-suscriben la CPU. Usar la MITAD de los cores
        logicos por sesion balancea esto: una sola camara activa sigue
        aprovechando varios cores (no se mide perdida de FPS medible en
        pruebas de un solo stream), y 2 camaras concurrentes no
        satura el CPU por completo. Piso de 2 para CPUs de pocos cores."""
        return max(2, cls.cpu_count() // 2)

    @classmethod
    def onnx_session_options(cls) -> Any:
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        if cls.is_cpu_only():
            so.intra_op_num_threads = cls.intra_op_threads()
            so.inter_op_num_threads = 1
        return so

    @classmethod
    def onnx_providers(cls) -> list:
        if cls.is_cpu_only():
            return ["CPUExecutionProvider"]
        return ["CUDAExecutionProvider", "CPUExecutionProvider"]

    # -- Ensemble demografico --------------------------------------------

    @classmethod
    def use_caffe_ensemble(cls) -> bool:
        """El par Caffe age/gender (88MB, ~2015-era) es el mas debil y
        mas pesado de los tres clasificadores. En CPU se descarta
        cuando InsightFace esta disponible (ahorra RAM + tiempo de
        inferencia); en GPU se mantiene para el ensemble completo."""
        return not cls.is_cpu_only()

    @classmethod
    def classify_every_n_frames(cls) -> int:
        """Frecuencia de intento de clasificacion por track (chequeada
        sobre self.frame_counter GLOBAL, no por track -- ver
        person_amazona_inference.py linea ~1765). Se probo saltar frames
        en CPU (valor 3) para subir el FPS bruto, pero eso resulto
        CONTRAPRODUCENTE para la cobertura de clasificacion: en CPU el
        servidor ya procesa muy pocos frames por segundo (~0.75 fps) --
        la mayoria de los frames de entrada se descartan en la cola del
        cliente antes de llegar aqui. Un track que solo sobrevive un
        puñado de frames PROCESADOS puede terminar sin ningun intento de
        clasificacion si el modulo nunca cae en un frame_counter valido.
        Reportado en la practica: con salto=3, de 50 personas detectadas
        en el video de muestra solo 11 se lograron clasificar (22%).
        Clasificar cada frame procesado (salto=1) aprovecha cada
        oportunidad de muestreo, que en CPU es mas escasa que el costo
        de CPU por intento."""
        return 1

    @classmethod
    def apply_analytics_overrides(cls) -> None:
        """Ajusta AnalyticsConfig UNA vez segun el hardware detectado.
        Reduce TTA (3->1 variantes) en CPU: cada variante cuesta ~30ms
        en CPU puro, y con voting multi-sample + ensemble completo el
        costo por track se vuelve impracticable para tiempo real sin
        GPU. El _TrackAccumulator compensa con mas muestras temporales,
        no con mas TTA por muestra."""
        if cls._analytics_overrides_applied:
            return
        cls._analytics_overrides_applied = True
        if cls.is_cpu_only():
            from .analytics.config import AnalyticsConfig
            if AnalyticsConfig.DEMO_TTA_VARIANTS > 1:
                logger.info(
                    "HardwareProfile: CPU-only detectado, "
                    "DEMO_TTA_VARIANTS %d -> 1",
                    AnalyticsConfig.DEMO_TTA_VARIANTS,
                )
                AnalyticsConfig.DEMO_TTA_VARIANTS = 1

    # -- Deteccion de personas (YOLO) -------------------------------------

    @classmethod
    def resolve_person_model_path(cls, base_path: str) -> str:
        """En CPU, opcionalmente usa un export OpenVINO ya generado
        junto al .pt (ver scripts/setup_models.py --openvino).

        IMPORTANTE: esto es opt-in via la env var AMAZONAS_USE_OPENVINO=true,
        NO automatico. En pruebas se observo que la combinacion
        ultralytics 8.3.228 + openvino 2025.2.0 puede producir un
        segmentation fault nativo (no una excepcion Python atrapable)
        al correr inferencia sobre el backend OpenVINO en Windows,
        incluso con la MISMA forma de entrada usada al exportar. Un
        crash del proceso es peor que un pipeline simplemente mas
        lento, asi que el .pt original (PyTorch CPU) sigue siendo el
        default hasta verificar la combinacion de versiones en la
        maquina de destino."""
        if not cls.is_cpu_only():
            return base_path
        if os.environ.get("AMAZONAS_USE_OPENVINO", "").strip().lower() not in (
            "1", "true", "yes", "on",
        ):
            return base_path
        try:
            p = Path(base_path)
            ov_dir = p.parent / f"{p.stem}_openvino_model"
            if (ov_dir / f"{p.stem}.xml").exists():
                logger.info("HardwareProfile: usando export OpenVINO en %s "
                           "(AMAZONAS_USE_OPENVINO=true)", ov_dir)
                return str(ov_dir)
        except Exception:
            logger.debug("resolve_person_model_path fallo", exc_info=True)
        return base_path
