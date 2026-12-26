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
