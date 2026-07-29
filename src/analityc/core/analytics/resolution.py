"""
analytics/resolution.py - Normalizacion de umbrales de calidad segun la
resolucion real del frame de entrada.

Motivacion
----------
Los umbrales de AnalyticsConfig (DEMO_MIN_PERSON_BBOX_*, DEMO_ADAPTIVE_BRACKETS,
DEMO_FAST_COMMIT_MIN_FACE_W, DEMO_MIN_BLUR_VAR, ...) estan calibrados
asumiendo CCTV de referencia a 1080p. En una camara de 480p una persona
a media distancia deja una cara nativa de 15-25px, que en 1080p
equivaldria a una cara de 35-55px -- perfectamente clasificable. Sin
normalizar, esos umbrales rechazan SIEMPRE en baja resolucion.

Este modulo NO relaja la precision: convierte medidas nativas (pixeles
reales en el frame de entrada) a su equivalente en el frame de
referencia de 1080p, para que los mismos umbrales (calibrados una sola
vez, en 1080p) apliquen de forma consistente sin importar la resolucion
de la camara. Los umbrales de RATIO (aspect ratio, eye/face ratio,
nose offset) NO se tocan porque ya son independientes de la escala.
"""

from typing import Optional


class ResolutionProfile:
    """Helpers estaticos para razonar sobre la resolucion de un frame."""

    REFERENCE_HEIGHT: float = 1080.0

    LOW_MAX_HEIGHT: int = 480
    MEDIUM_MAX_HEIGHT: int = 720

    # Piso del factor de escala: evita que un frame extremadamente chico
    # (ej. thumbnails de 160p) "invente" demasiada resolucion al
    # normalizar -- eso seria bajar la precision disfrazado de robustez.
    MIN_SCALE: float = 0.30

    @classmethod
    def tier_for_height(cls, frame_h: Optional[int]) -> str:
        """Clasifica el frame en 'low' (<=480p) / 'medium' (<=720p) /
        'high' (>720p), o 'unknown' si no hay altura disponible."""
        if not frame_h or frame_h <= 0:
            return "unknown"
        if frame_h <= cls.LOW_MAX_HEIGHT:
            return "low"
        if frame_h <= cls.MEDIUM_MAX_HEIGHT:
            return "medium"
        return "high"

    @classmethod
    def scale_factor(cls, frame_h: Optional[int]) -> float:
        """frame_h / 1080, acotado a [MIN_SCALE, 1.0]. 1.0 = resolucion
        de referencia o mayor (no se extrapola hacia arriba)."""
        if not frame_h or frame_h <= 0:
            return 1.0
        return max(cls.MIN_SCALE, min(1.0, frame_h / cls.REFERENCE_HEIGHT))

    @classmethod
    def normalize_face_width(cls, native_w: float,
                             frame_h: Optional[int]) -> float:
        """Convierte un ancho de cara NATIVO (medido en el frame de
        entrada) a su equivalente en un frame de 1080p, para que los
        brackets/umbrales calibrados en 1080p sean comparables sin
        importar la resolucion real de la camara."""
        if native_w is None or native_w <= 0 or not frame_h:
            return native_w or 0.0
        return float(native_w) / cls.scale_factor(frame_h)

    @classmethod
    def effective_min(cls, base_value_1080p: float,
                      frame_h: Optional[int], floor: float) -> float:
        """Umbral MINIMO de tamano/nitidez calibrado en 1080p, escalado
        hacia abajo proporcionalmente para resoluciones menores, sin
        bajar nunca del piso absoluto `floor` (por debajo del cual la
        señal es puro ruido, sin importar la resolucion)."""
        if not frame_h:
            return base_value_1080p
        return max(floor, base_value_1080p * cls.scale_factor(frame_h))

    @classmethod
    def yolo_imgsz_for(cls, frame_w: Optional[int],
                       frame_h: Optional[int]) -> int:
        """imgsz recomendado para el detector YOLO segun la resolucion
        (altura, igual que tier_for_height) de entrada. SOLO el tier
        'low' (<=480p) sube el imgsz por encima del default 640: eso
        up-samplea el frame antes de la red, recuperando el tamano
        relativo que una persona lejana necesita para ser detectada.
        'medium' (481-720p) y 'high' (>720p) se quedan en 640 -- ya
        traen suficiente resolucion nativa por persona, y subir el
        imgsz ahi solo añade FLOPs sin mejora de recall medible (se
        midio una caida de FPS real al subir 'medium' a 896 sin
        beneficio de cobertura correspondiente).

        Nota: se usa la ALTURA (no el lado mas largo) para ser
        consistente con tier_for_height/scale_factor -- "480p"/"720p"
        se refieren convencionalmente a la resolucion vertical.
        """
        tier = cls.tier_for_height(frame_h)
        if tier == "low":
            return 960
        return 640
