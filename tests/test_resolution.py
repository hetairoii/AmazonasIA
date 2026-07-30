from src.analityc.core.analytics.resolution import ResolutionProfile as RP


def test_tier_boundaries():
    assert RP.tier_for_height(480) == "low"
    assert RP.tier_for_height(481) == "medium"
    assert RP.tier_for_height(720) == "medium"
    assert RP.tier_for_height(721) == "high"
    assert RP.tier_for_height(1080) == "high"
    assert RP.tier_for_height(None) == "unknown"
    assert RP.tier_for_height(0) == "unknown"


def test_scale_factor_reference_is_identity():
    assert RP.scale_factor(1080) == 1.0
    # Por encima de la referencia no se extrapola hacia arriba
    assert RP.scale_factor(1440) == 1.0


def test_scale_factor_clamped_to_floor():
    # 100px de altura seria 100/1080=0.09, pero el piso es 0.30
    assert RP.scale_factor(100) == RP.MIN_SCALE


def test_scale_factor_proportional_in_range():
    assert RP.scale_factor(720) == 720 / 1080
    assert RP.scale_factor(540) == 0.5


def test_normalize_face_width_scales_up_for_low_res():
    # Cara nativa de 20px en un frame de 360p equivale a ~60px en 1080p
    normalized = RP.normalize_face_width(20, 360)
    assert normalized == 20 / RP.scale_factor(360)
    assert round(normalized) == 60


def test_normalize_face_width_identity_at_reference():
    assert RP.normalize_face_width(80, 1080) == 80.0


def test_normalize_face_width_handles_missing_data():
    assert RP.normalize_face_width(0, 360) == 0.0
    assert RP.normalize_face_width(50, None) == 50


def test_effective_min_scales_down_for_low_res():
    # Umbral de 60px calibrado en 1080p, en una camara de 480p debe
    # relajarse proporcionalmente pero nunca bajar del piso absoluto.
    eff = RP.effective_min(60, 480, floor=26)
    assert eff == max(26, 60 * RP.scale_factor(480))
    assert eff < 60


def test_effective_min_respects_floor():
    # Con una resolucion absurdamente baja, el piso absoluto gana
    eff = RP.effective_min(60, 50, floor=26)
    assert eff == 26


def test_effective_min_identity_without_frame_height():
    assert RP.effective_min(60, None, floor=26) == 60


def test_yolo_imgsz_only_boosts_low_tier():
    assert RP.yolo_imgsz_for(640, 480) == 960
    assert RP.yolo_imgsz_for(1280, 720) == 640
    assert RP.yolo_imgsz_for(1920, 1080) == 640
