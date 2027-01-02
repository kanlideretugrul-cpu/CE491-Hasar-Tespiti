"""Unified building damage assessment combining EK-1 rules, exterior/interior inspection, and AI photo records."""
from __future__ import annotations

from collections import Counter
from record_utils import element_code
from typing import Any

from building_rules import GRADES, TYPES, aggregate, category, exterior, interior


CATEGORY_LABELS = {
    "KATEGORI_1": "Kategori 1",
    "KATEGORI_2": "Kategori 2",
    "EKSIK": "Bilgi eksik",
    "KATEGORI_3": "Kategori 3",
    "KAPSAM_DISI": "Kapsam dışı",
}

SCOPE_MESSAGES = {
    "KATEGORI_1": "Kategori 1 iç incelemesi uygulanabilir. Kritik kat bulguları yöntemi değiştirebilir.",
    "KATEGORI_2": "Kategori 2 için ayrıntılı değerlendirme gerekli. Kategori 1 iç hesabı uygulanmaz.",
    "KATEGORI_3": "Kategori 3 için özel mühendislik incelemesi gerekli. Kategori 1 iç hesabı uygulanmaz.",
    "EKSIK": "Kapsam doğrulanmadı. Özel yapı durumunu ve gerekiyorsa ruhsat tarihini ve 4708 kapsamını belirtin.",
    "KAPSAM_DISI": "Uygulama yalnızca betonarme binaların iç incelemesini destekler.",
}

DISCLAIMER_TEXT = (
    "Yapay zekâ sonuçları ve bu yazılımın çıktıları yalnızca akademik araştırma ve ön değerlendirme "
    "amaçlıdır; tek başına resmî hasar tespiti, binaya giriş izni veya yapı güvenliği kararı olarak kullanılamaz."
)


def extract_structural_element_rows(photo_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build EK-1 compatible element rows from analyzed & reviewed photo records."""
    rows: list[dict[str, Any]] = []
    for idx, rec in enumerate(photo_records, 1):
        if not rec.get("include_in_building", False):
            continue
        grade = rec.get("final_grade")
        etype = rec.get("element_type")
        floor = str(rec.get("floor") or "").strip()
        code = element_code(rec.get("element_code")) or f"E{idx:02d}"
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

    permit = building_info.get("permit_date", interior_inputs.get("permit_date"))
    law = building_info.get("law4708", interior_inputs.get("law4708"))
    cat = category(area, floors, system, special, permit, law)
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
    elif cat == "KAPSAM_DISI" and ext_res.get("grade"):
        ek1_result = {
            "grade": None,
            "reason": "Kapsam doğrulanmadı; dış hasar bulgusu: " + ext_res["reason"],
            "rule_version": ext_res.get("rule_version", ""),
        }
    elif ext_res.get("grade"):
        ek1_result = dict(ext_res)
    elif cat != "KATEGORI_1":
        ek1_result = dict(ext_res, reason=SCOPE_MESSAGES[cat])
    elif interior_performed == "Yapılamadı":
        reason_detail = interior_inputs.get("unable_reason") or "neden belirtilmedi"
        ek1_result = {
            "grade": None,
            "reason": f"İçeriden inceleme gerçekleştirilemedi ({reason_detail}); dış eşikler aşılmadığı için nihai EK-1 sınıfı atanmadı.",
            "rule_version": ext_res.get("rule_version", ""),
        }
    elif interior_performed == "Kısmen":
        ek1_result = dict(ext_res, reason="Kısmi inceleme ile bina sınıfı atanamaz.")
    elif ext_res.get("interior"):
        if agg_error:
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
                "permit_date": permit,
                "law4708": law,
            }
            ek1_result = interior(raw_element_rows, **internal_used)
    else:
        ek1_result = dict(ext_res)

    # No photo-only fallback: incomplete inspections cannot assign a building grade.
    display_grade = ek1_result.get("grade")
    display_reason = ek1_result["reason"]
    if ek1_result.get("redirect"):
        cat = ek1_result["redirect"]
        cat_label = CATEGORY_LABELS[cat]
    if display_grade:
        grade_basis = "EK-1 dış inceleme" if ext_res.get("grade") else "EK-1 Kategori 1 iç incelemesi"
    else:
        grade_basis = "EK-1 bina sınıfı atanmadı"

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
        warnings.append("23.06.2021 sonrası 4708 kapsamındaki yapı için Kategori 2 detaylı değerlendirmesi gereklidir.")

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
        "preliminary_grade": None,
        "preliminary_reasons": [],
        "display_grade": display_grade,
        "pending_label": {
            "KATEGORI_2": "Kategori 2 yöntemi gerekli",
            "KATEGORI_3": "Özel inceleme gerekli",
            "EKSIK": "Kapsam doğrulanmadı",
            "KAPSAM_DISI": "Uygulama kapsamı dışında",
        }.get(cat, "İnceleme tamamlanmadı"),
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
