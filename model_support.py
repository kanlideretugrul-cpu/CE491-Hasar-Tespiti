"""Experimental evidence index. No decision thresholds or grade changes."""
from math import isfinite
from statistics import mean


def valid(value):
    return isinstance(value, (int, float)) and isfinite(value) and 0 <= value <= 1


def combined_support(result, members):
    grade = result.get("nihai_sinif")
    if grade not in ("O", "A", "B", "C", "D"):
        return {}
    # Feature sets can overlap. Give the visual ensemble one fixed group budget.
    parts = {}
    visual = [row.get(grade, 0.0) for row in members]
    visual = [v for v in visual if valid(v)]
    if visual:
        parts["Görsel modeller"] = (mean(visual), 60)
    label = result.get("oncelikli_etiket")
    score = result.get("oncelikli_skor")
    compatible = {
        "A": {"concrete_crack"},
        "B": {"concrete_crack", "exposed_rebar", "cover_spalling", "cover_crushing"},
        "C": {"rebar_buckling", "rebar_buckling_mild"},
        "D": {"core_crushing", "rebar_fracture", "rebar_buckling", "rebar_buckling_severe",
              "permanent_axial_shortening", "permanent_shear_deformation"},
    }
    if label in compatible.get(grade, ()) and valid(score):
        parts["YOLO"] = (score, 40 if grade in ("C", "D") else 20)
    if grade in ("A", "B") and (not label or label == "concrete_crack"):
        detail = result.get("_detail") or {}
        for name, key in (("SDNET", "sdnet_max_score"), ("DeepCrack", "segment_support")):
            value = detail.get(key)
            if valid(value):
                parts[name] = (value, 10)
    if not parts:
        return {}
    total = sum(weight for _, weight in parts.values())
    return {"value": sum(v * w for v, w in parts.values()) / total,
            "parts": {name: (v, w / total) for name, (v, w) in parts.items()}}


def percent(value):
    return f"%{100 * value:.1f}".replace(".", ",") if valid(value) else "—"


def region_support(data, result, members, detections, predict):
    """Average whole-image and ROI visual evidence for the original automatic grade."""
    import io
    import logging
    from math import floor, ceil
    from PIL import Image, ImageOps

    original = combined_support(result, members)
    if not original or original["value"] >= .60 or "Görsel modeller" not in original["parts"]:
        return original
    lead = result.get("oncelikli_etiket")
    if not lead:
        return dict(original, region_note="Öncelikli YOLO bölgesi bulunamadı.")
    try:
        box = max((d for d in detections if d["class"] == lead),
                  key=lambda d: d["confidence"], default=None)
        if box is None:
            return dict(original, region_note="Eşleşen YOLO bölgesi bulunamadı.")
        x, y, right, bottom = (box[k] for k in ("x1", "y1", "x2", "y2"))
        with Image.open(io.BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source)
            w, h = image.size
            if not (0 <= x < right <= w and 0 <= y < bottom <= h):
                return dict(original, region_note="Bölge koordinatları geçersiz.")
            # Retain some concrete around narrow detections.
            dx, dy = (right - x) * .10, (bottom - y) * .10
            bounds = (max(0, floor(x-dx)), max(0, floor(y-dy)),
                      min(w, ceil(right+dx)), min(h, ceil(bottom+dy)))
            if bounds == (0, 0, w, h):
                return dict(original, region_note="Bölge tüm görüntüyü kapsıyor.")
            with io.BytesIO() as buf:
                image.crop(bounds).convert("RGB").save(buf, format="PNG", compress_level=1)
                crop = buf.getvalue()
            image.close()
        # Do not call assess(), YOLO or crack measurement on the crop.
        shares = predict(crop, None)["member_support"]
        grade = result["nihai_sinif"]
        scores = [row.get(grade, 0.0) for row in shares]
        if not scores or len(scores) != len(members) or not all(map(valid, scores)):
            return dict(original, region_note="Bölge skorları eksik.")
        parts = original["parts"].copy()
        full, weight = parts.pop("Görsel modeller")
        parts["Görsel · tam fotoğraf"] = (full, weight / 2)
        parts["Görsel · YOLO bölgesi"] = (mean(scores), weight / 2)
        value = sum(v * w for v, w in parts.values())
        return dict(value=value, parts=parts, original_value=original["value"])
    except Exception:
        logging.getLogger(__name__).exception("Optional visual ROI check failed")
        return dict(original, region_note="Bölge analizi tamamlanamadı.")
