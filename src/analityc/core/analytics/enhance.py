"""
analytics/enhance.py - Realce de imagen para camaras de baja resolucion.

Dos piezas independientes:

1. preprocess_frame(): CLAHE (contraste local adaptativo) sobre el canal
   L de LAB + denoise suave. Sin dependencias nuevas (solo cv2, ya
   requerido). Se aplica SOLO al tier 'low' antes de la deteccion de
   cara: CCTV de baja resolucion suele venir con poco contraste/ruido
   de compresion, y esto ayuda a YuNet y al clasificador sin alterar el
   contenido geometrico de la imagen (a diferencia de un modelo de
   super-resolucion, no "inventa" detalle).

2. FaceSuperResolver: wrapper opcional de un modelo ONNX ligero
   (ESPCN/FSRCNN, decenas de KB) para upscaling de crops de cara chicos,
   corrido con onnxruntime (ya es dependencia del proyecto). El repo NO
   incluye pesos de super-resolucion por defecto -- si no se encuentra
   el archivo, is_available() es False y el pipeline sigue usando el
   INTER_CUBIC existente (fallback transparente, cero riesgo). Para
   activarlo: colocar un modelo ESPCN/FSRCNN x2 exportado a ONNX en
   MODELS_DIR/sr_espcn_x2.onnx (ver README).
"""

import logging
import os
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


def preprocess_frame(frame: np.ndarray, tier: str) -> np.ndarray:
    """Aplica CLAHE + denoise suave a frames de baja resolucion.

    No-op para tier 'medium'/'high'/'unknown': en esas resoluciones el
    contraste/ruido tipico de CCTV ya es manejable por los filtros de
    calidad existentes, y aplicar CLAHE sin necesidad solo añade costo
    de CPU.
    """
    if tier != "low" or frame is None or frame.size == 0:
        return frame
    try:
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_eq = clahe.apply(l_ch)
        lab_eq = cv2.merge((l_eq, a_ch, b_ch))
        enhanced = cv2.cvtColor(lab_eq, cv2.COLOR_LAB2BGR)
        # Denoise suave: preserva bordes (bilateral) sin destruir el
        # poco detalle real disponible en una fuente de baja resolucion.
        enhanced = cv2.bilateralFilter(enhanced, d=5, sigmaColor=40,
                                       sigmaSpace=40)
        return enhanced
    except Exception:
        logger.debug("preprocess_frame fallo, usando frame original",
                    exc_info=True)
        return frame


class FaceSuperResolver:
    """Super-resolucion opcional de crops de cara via ONNX (ESPCN/FSRCNN).

    Inerte por defecto: si no se encuentra un modelo en disco,
    is_available() es False y upscale() simplemente hace
    cv2.resize(INTER_CUBIC) -- el mismo comportamiento que ya existia
    antes de este modulo, asi que activar/desactivar este modulo nunca
    puede empeorar el pipeline.
    """

    _DEFAULT_FILENAME = "sr_espcn_x2.onnx"

    def __init__(self, model_path: Optional[str] = None):
        self._session = None
        self._input_name = None
        self._scale = 2
        path = model_path or self._default_path()
        if path and os.path.exists(path):
            try:
                import onnxruntime as ort
                so = ort.SessionOptions()
                so.graph_optimization_level = (
                    ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                )
                self._session = ort.InferenceSession(
                    path, sess_options=so,
                    providers=["CPUExecutionProvider"],
                )
                self._input_name = self._session.get_inputs()[0].name
                logger.info("FaceSuperResolver: modelo cargado de %s", path)
            except Exception:
                logger.warning(
                    "FaceSuperResolver: no se pudo cargar %s, "
                    "usando fallback INTER_CUBIC", path, exc_info=True
                )
                self._session = None

    @staticmethod
    def _default_path() -> str:
        models_dir = Path(__file__).resolve().parents[3] / "models" / "classifiers"
        return str(models_dir / FaceSuperResolver._DEFAULT_FILENAME)

    def is_available(self) -> bool:
        return self._session is not None

    def upscale(self, face_bgr: np.ndarray, target_size: int) -> np.ndarray:
        """Sube la resolucion de un crop de cara a `target_size` x
        `target_size`. Usa el modelo ONNX si esta disponible, si no
        cae a INTER_CUBIC (comportamiento previo sin este modulo)."""
        if face_bgr is None or face_bgr.size == 0:
            return face_bgr

        if not self.is_available():
            return cv2.resize(
                face_bgr, (target_size, target_size),
                interpolation=cv2.INTER_CUBIC,
            )

        try:
            h, w = face_bgr.shape[:2]
            rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            inp = np.transpose(rgb, (2, 0, 1))[None, ...]
            out = self._session.run(None, {self._input_name: inp})[0]
            out = np.clip(out[0], 0.0, 1.0)
            out = (np.transpose(out, (1, 2, 0)) * 255.0).astype(np.uint8)
            sr = cv2.cvtColor(out, cv2.COLOR_RGB2BGR)
            if sr.shape[0] != target_size or sr.shape[1] != target_size:
                sr = cv2.resize(sr, (target_size, target_size),
                                interpolation=cv2.INTER_CUBIC)
            return sr
        except Exception:
            logger.debug("FaceSuperResolver.upscale fallo, usando "
                        "INTER_CUBIC", exc_info=True)
            return cv2.resize(
                face_bgr, (target_size, target_size),
                interpolation=cv2.INTER_CUBIC,
            )
