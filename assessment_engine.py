"""Unified building damage assessment combining EK-1 rules, exterior/interior inspection, and AI photo records."""
from __future__ import annotations

from collections import Counter
from typing import Any

from building_rules import GRADES, TYPES, VERTICAL, aggregate, category, exterior, interior


CATEGORY_LABELS = {
    "KATEGORI_1": "Kategori 1",
    "KATEGORI_2": "Kategori 2",
    "EKSIK": "Bilgi eksik",
    "SINIR_INCELEME": "Sınır incelemesi gerekli",
    "KAPSAM_DISI": "Kapsam dışı",
}

SEVERITY_ORDER = [
    "Hasarsız",
    "Az hasarlı",
    "Orta hasarlı",
    "Ağır hasarlı",
    "Acil yıktırılacak",
    "Yıkık",
]

DISCLAIMER_TEXT = (
    "Yapay zekâ sonuçları ve bu yazılımın çıktıları yalnızca akademik araştırma ve ön değerlendirme "
    "amaçlıdır; tek başına resmî hasar tespiti, binaya giriş izni veya yapı güvenliği kararı olarak kullanılamaz."
)


def _max_severity(current: str | None, candidate: str | None) -> str | None:
    if not candidate:
        return current
    if not current:
        return candidate
    if candidate not in SEVERITY_ORDER:
        return current
    if current not in SEVERITY_ORDER:
        return candidate
    return candidate if SEVERITY_ORDER.index(candidate) > SEVERITY_ORDER.index(current) else current


def extract_structural_element_rows(photo_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build EK-1 compatible element rows from analyzed & reviewed photo records."""
    rows: list[dict[str, Any]] = []
    for idx, rec in enumerate(photo_records, 1):
        if not rec.get("include_in_building", False):
            continue
        grade = rec.get("final_grade")
        etype = rec.get("element_type")
        floor = str(rec.get("floor") or "").strip()
        code = str(rec.get("element_code") or "").strip() or f"E{idx:02d}"
        if grade in GRADES and etype in TYPES and floor:
            rows.append(
                {
                    "floor": floor,
                    "element_code": code,
                    "element_type": etype,
                    "confirmed_grade": grade,
                    "filename": rec.get("filename", ""),
                    "manual_override": bool(rec.get("manual_override", False)),
                }
            )
    return rows


def _preliminary_from_observations(
    exterior_inputs: dict[str, Any],
    interior_inputs: dict[str, Any],
    aggregated_elements: list[dict[str, Any]],
    photo_records: list[dict[str, Any]],
) -> tuple[str | None, list[str]]:
    """Derive a transparent preliminary engineering grade when formal EK-1 data is incomplete."""
    grade: str | None = None
    reasons: list[str] = []

    # 1. Exterior extended observations
    tilt = exterior_inputs.get("tilting") or ""
    if tilt == "Ağır":
        grade = _max_severity(grade, "Ağır hasarlı")
        reasons.append("Dış incelemede ağır eğilme / şakülden sapma gözlendi.")
    elif tilt == "Belirgin":
        grade = _max_severity(grade, "Orta hasarlı")
        reasons.append("Dış incelemede belirgin eğilme gözlendi.")
    elif tilt == "Hafif":
        grade = _max_severity(grade, "Az hasarlı")

    ground_defs = [g for g in (exterior_inputs.get("ground_deformations") or []) if g != "Gözlenmedi"]
    if ground_defs:
        grade = _max_severity(grade, "Orta hasarlı")
        reasons.append("Zemin deformasyonu gözlendi: " + ", ".join(ground_defs) + ".")

    facade = exterior_inputs.get("facade_damage") or ""
    if "Ağır" in facade:
        grade = _max_severity(grade, "Orta hasarlı")
        reasons.append(f"Dış cephe bulgusu: {facade}.")
    elif "dolgu duvar" in facade.lower():
        grade = _max_severity(grade, "Az hasarlı")
        reasons.append(f"Dış cephe bulgusu: {facade}.")
    elif "Hafif" in facade:
        grade = _max_severity(grade, "Az hasarlı")

    # 2. Interior qualitative observations (only if performed or partially performed)
    if interior_inputs.get("performed") != "Yapılamadı":
        rebar = interior_inputs.get("rebar_damage") or ""
        crushing = interior_inputs.get("concrete_crushing") or ""
        if rebar in ("Donatı burkulması", "Donatı kopması") or crushing == "Çekirdek beton ezilmesi":
            grade = _max_severity(grade, "Ağır hasarlı")
            reasons.append(f"İç incelemede ağır taşıyıcı hasarı ({crushing} / {rebar}).")
        elif rebar in ("Donatı açığa çıkmış", "Etriye açılması / sıyrılma") or crushing == "Yaygın kabuk dökülmesi":
            grade = _max_severity(grade, "Orta hasarlı")
            reasons.append(f"İç incelemede orta-ağır beton/donatı bulgusu ({crushing} / {rebar}).")

        for label, key in (
            ("Kolon", "column_damage"),
            ("Perde duvar", "shear_wall_damage"),
            ("Kiriş", "beam_damage"),
            ("Merdiven", "stair_damage"),
        ):
            val = interior_inputs.get(key) or ""
            if "/ D" in val:
                target = "Ağır hasarlı" if label in ("Kolon", "Perde duvar") else "Orta hasarlı"
                grade = _max_severity(grade, target)
                reasons.append(f"İç inceleme {label.lower()} değerlendirmesi: {val}.")
            elif "/ C" in val:
                grade = _max_severity(grade, "Orta hasarlı")
                reasons.append(f"İç inceleme {label.lower()} değerlendirmesi: {val}.")
            elif "/ B" in val or "/ A" in val:
                grade = _max_severity(grade, "Az hasarlı")

        slab = interior_inputs.get("slab_damage") or ""
        if "Ağır" in slab:
            grade = _max_severity(grade, "Orta hasarlı")
            reasons.append(f"Döşeme bulgusu: {slab}.")
        elif "Orta" in slab or "Hafif" in slab:
            grade = _max_severity(grade, "Az hasarlı")

        infill = interior_inputs.get("infill_damage") or ""
        if "devrilme" in infill.lower() or "X-şekilli" in infill:
            grade = _max_severity(grade, "Az hasarlı")

    # 3. Photo-based confirmed structural elements
    if aggregated_elements:
        vert_d = sum(1 for r in aggregated_elements if r["element_type"] in VERTICAL and r["confirmed_grade"] == "D")
        vert_c = sum(1 for r in aggregated_elements if r["element_type"] in VERTICAL and r["confirmed_grade"] == "C")
        any_cd = any(r["confirmed_grade"] in ("C", "D") for r in aggregated_elements)
        any_ab = any(r["confirmed_grade"] in ("A", "B") for r in aggregated_elements)
        if vert_d >= 1 or vert_c >= 2:
            grade = _max_severity(grade, "Ağır hasarlı")
            reasons.append(f"Fotoğraf analizinde düşey taşıyıcılarda {vert_d} adet D, {vert_c} adet C sınıfı hasar bulundu.")
        elif any_cd:
            grade = _max_severity(grade, "Orta hasarlı")
            reasons.append("Fotoğraf analizinde C veya D sınıfı taşıyıcı eleman hasarı bulundu.")
        elif any_ab:
            grade = _max_severity(grade, "Az hasarlı")
            reasons.append("Fotoğraf analizinde A veya B sınıfı eleman hasarı bulundu.")
        else:
            grade = _max_severity(grade, "Hasarsız")
    elif photo_records:
        grades = [r.get("final_grade") for r in photo_records if r.get("final_grade") in GRADES]
        if "D" in grades:
            grade = _max_severity(grade, "Ağır hasarlı")
            reasons.append("Fotoğraflarda D sınıfı hasar tespit edildi.")
        elif "C" in grades:
            grade = _max_severity(grade, "Orta hasarlı")
            reasons.append("Fotoğraflarda C sınıfı hasar tespit edildi.")
        elif "B" in grades or "A" in grades:
            grade = _max_severity(grade, "Az hasarlı")
            reasons.append("Fotoğraflarda A/B sınıfı hasar tespit edildi.")
        elif grades and all(g == "O" for g in grades):
            grade = _max_severity(grade, "Hasarsız")

    if grade is None and exterior_inputs.get("full") is False and exterior_inputs.get("partial") is False:
        if interior_inputs.get("performed") == "Tam":
            grade = "Hasarsız"
            reasons.append("Dış ve iç incelemede belirgin yapısal hasar bildirilmedi.")

    return grade, reasons


def evaluate_building_assessment(
    building_info: dict[str, Any],
    exterior_inputs: dict[str, Any],
    interior_inputs: dict[str, Any],
    photo_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run EK-1 rule evaluation and produce unified engineering assessment summary."""
    area = building_info.get("area")
    floors = building_info.get("floors")
    system = building_info.get("system", "Betonarme")
    special = building_info.get("special", False)

    cat = category(area, floors, system, special)
    cat_label = CATEGORY_LABELS.get(cat, cat)

    ext_error = None
    try:
        ext_res = exterior(
            full=exterior_inputs.get("full"),
            partial=exterior_inputs.get("partial"),
            drift=exterior_inputs.get("drift"),
            rotation=exterior_inputs.get("rotation"),
            settlement=exterior_inputs.get("settlement"),
            blocked=exterior_inputs.get("blocked"),
            unsafe=exterior_inputs.get("unsafe"),
        )
    except ValueError as exc:
        ext_error = str(exc)
        ext_res = {"grade": None, "reason": f"Dış inceleme ölçüm hatası: {ext_error}", "rule_version": "error"}

    raw_element_rows = extract_structural_element_rows(photo_records)
    agg_error = None
    aggregated_elements: list[dict[str, Any]] = []
    if raw_element_rows:
        try:
            aggregated_elements = aggregate(raw_element_rows)
        except ValueError as exc:
            agg_error = str(exc)

    interior_performed = interior_inputs.get("performed", "Tam")
    internal_used: dict[str, Any] = {}

    if ext_error:
        ek1_result = dict(ext_res)
    elif cat not in ("KATEGORI_1", "KATEGORI_2") and ext_res.get("grade"):
        ek1_result = {
            "grade": None,
            "reason": "Kapsam doğrulanmadı; dış hasar bulgusu: " + ext_res["reason"],
            "rule_version": ext_res.get("rule_version", ""),
        }
    elif ext_res.get("grade"):
        ek1_result = dict(ext_res)
    elif interior_performed == "Yapılamadı":
        reason_detail = interior_inputs.get("unable_reason") or "neden belirtilmedi"
        ek1_result = {
            "grade": None,
            "reason": f"İçeriden inceleme gerçekleştirilemedi ({reason_detail}); dış eşikler aşılmadığı için nihai EK-1 sınıfı atanmadı.",
            "rule_version": ext_res.get("rule_version", ""),
        }
    elif ext_res.get("interior"):
        if cat != "KATEGORI_1":
            ek1_result = {
                "grade": None,
                "reason": "Kategori 1 içeriden inceleme kapsamı sağlanmadı.",
                "rule_version": ext_res.get("rule_version", ""),
            }
        elif agg_error:
            ek1_result = {
                "grade": None,
                "reason": f"Eleman kayıt hatası: {agg_error}",
                "rule_version": ext_res.get("rule_version", ""),
            }
        else:
            internal_used = {
                "critical_floor": interior_inputs.get("critical_floor"),
                "complete": bool(interior_inputs.get("complete", False)),
                "nonstructural": interior_inputs.get("nonstructural"),
                "permit_date": interior_inputs.get("permit_date"),
                "law4708": interior_inputs.get("law4708"),
            }
            ek1_result = interior(raw_element_rows, **internal_used)
    else:
        ek1_result = dict(ext_res)

    prelim_grade, prelim_reasons = _preliminary_from_observations(
        exterior_inputs, interior_inputs, aggregated_elements, photo_records
    )

    if ek1_result.get("grade"):
        display_grade = ek1_result["grade"]
        grade_basis = "EK-1 (§2.2.1–2.2.2.1) Kurallı Bina Değerlendirmesi"
        display_reason = ek1_result["reason"]
    elif prelim_grade:
        display_grade = prelim_grade
        grade_basis = "Birleşik Ön Değerlendirme (EK-1 Tamamlanmadı)"
        extra = " ".join(prelim_reasons[:3])
        display_reason = f"{ek1_result['reason']} Mevcut gözlem ve fotoğraf bulgularına göre ön eğilim: {prelim_grade}. {extra}".strip()
    else:
        display_grade = None
        grade_basis = "Değerlendirme Bekleniyor"
        display_reason = ek1_result["reason"]

    # Collect warnings
    warnings: list[str] = []
    if ext_error:
        warnings.append(ext_error)
    if agg_error:
        warnings.append(agg_error)
    if exterior_inputs.get("unsafe") is True:
        warnings.append("İç inceleme tehlikeli olarak işaretlendi; binaya girilmemeli, yetkili ekip çağrılmalıdır.")
    if interior_performed == "Yapılamadı":
        warnings.append(f"İçeriden inceleme yapılamadı ({interior_inputs.get('unable_reason') or 'Neden belirtilmedi'}).")
    elif interior_performed == "Kısmen":
        warnings.append("İçeriden inceleme yalnızca kısmen gerçekleştirilebildi; incelenemeyen bölümler için saha tekrarı önerilir.")
    control_count = sum(1 for r in photo_records if r.get("control_required"))
    if control_count:
        warnings.append(f"{control_count} fotoğrafta model saha doğrulaması uyarısı üretti.")
    override_count = sum(1 for r in photo_records if r.get("manual_override"))
    if override_count:
        warnings.append(f"{override_count} fotoğrafta yapay zekâ tahmini mühendis tarafından manuel olarak güncellendi.")
    ground_defs = [g for g in (exterior_inputs.get("ground_deformations") or []) if g != "Gözlenmedi"]
    if ground_defs:
        warnings.append("Zemin deformasyonu bildirildi: " + ", ".join(ground_defs) + ".")
    if ek1_result.get("redirect") == "KATEGORI_2":
        warnings.append("01.01.2011 sonrası 4708 kapsamındaki yapı için Kategori 2 detaylı değerlendirmesi gereklidir.")

    # Photo grade distribution
    grade_counts = Counter({g: 0 for g in GRADES})
    for r in aggregated_elements:
        grade_counts[r["confirmed_grade"]] += 1

    all_photo_grades = Counter()
    for r in photo_records:
        g = r.get("final_grade") or "Sıva / Kapsam Dışı"
        all_photo_grades[g] += 1

    return {
        "category": cat,
        "category_label": cat_label,
        "exterior_result": ext_res,
        "internal_used": internal_used,
        "ek1_result": ek1_result,
        "preliminary_grade": prelim_grade,
        "preliminary_reasons": prelim_reasons,
        "display_grade": display_grade,
        "grade_basis": grade_basis,
        "display_reason": display_reason,
        "aggregated_elements": aggregated_elements,
        "grade_counts": dict(grade_counts),
        "all_photo_grades": dict(all_photo_grades),
        "photo_count": len(photo_records),
        "override_count": override_count,
        "warnings": warnings,
        "disclaimer": DISCLAIMER_TEXT,
    }
