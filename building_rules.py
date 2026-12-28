"""Research decision support based on EK-1, Fig. 2.8, effective 22 December 2026."""
from datetime import date
from math import isfinite
GRADES = ("O","A","B","C","D")
VERTICAL = {"Kolon","Perde"}
TYPES = ("Kolon","Kiriş","Perde","Merdiven")
VERSION = "EK1-2026-12-22-kat1-v2"

def result(grade, reason, **extra):
    return {"grade":grade,"reason":reason,"rule_version":VERSION,**extra}

CUTOFF = date(2021, 6, 23)


def permit_route(permit_date, law4708):
    """True when both EK-1 conditions apply, None when evidence is missing."""
    if law4708 is False:
        return False
    if isinstance(permit_date, str):
        try:
            permit_date = date.fromisoformat(permit_date)
        except ValueError:
            return None
    if type(permit_date) is not date or permit_date > date.today():
        return None
    if permit_date <= CUTOFF:
        return False
    return law4708


def category(area, floors, system, special, permit_date=None, law4708=None):
    """EK-1 Table 1.1. This application only evaluates RC interiors."""
    if system != "Betonarme":
        return "KAPSAM_DISI"
    if special is True or (floors is not None and floors > 15):
        return "KATEGORI_3"
    if special is None or area is None or floors is None:
        return "EKSIK"
    if not isfinite(area) or area <= 0 or floors < 1 or int(floors) != floors:
        return "EKSIK"
    if area <= 600 and floors <= 10:
        return "KATEGORI_1"
    route = permit_route(permit_date, law4708)
    if route is None:
        return "EKSIK"
    return "KATEGORI_2" if route else "KATEGORI_1"


def exterior(full, partial, drift, rotation, settlement, blocked, unsafe):
    # Input measurements are maximum confirmed absolute values.
    if full is True:
        return result("Yıkık","Binada toptan göçme.")
    if partial is True:
        return result("Acil yıktırılacak","Bir veya birden fazla katta göçme.")
    for value in (drift,rotation,settlement):
        if value is not None and (not isfinite(value) or value < 0):
            raise ValueError("Ölçümler negatif veya sonsuz olamaz.")
    # If several exterior criteria are already known, do not mask a more severe one.
    if drift is not None and drift > .03:
        return result("Acil yıktırılacak","Kalıcı göreli kat ötelemesi d/h > 0,03.")
    if rotation is not None and rotation > 3:
        return result("Acil yıktırılacak","Farklı oturma kaynaklı rijit dönme > 3°.")
    if drift is not None and drift > .01:
        return result("Ağır hasarlı","Kalıcı göreli kat ötelemesi d/h > 0,01.")
    if rotation is not None and rotation > 1:
        return result("Ağır hasarlı","Farklı oturma kaynaklı rijit dönme > 1°.")
    if (settlement is not None and settlement > 1/3) or blocked is True:
        return result("Ağır hasarlı","Üniform oturma h_u/h > 1/3 veya kullanım engeli.")
    if any(x is None for x in (full,partial,drift,rotation,settlement,blocked,unsafe)):
        return result(None,"Dış inceleme bilgileri eksik.")
    if unsafe:
        return result(None,"İç inceleme tehlikeli; içeri girilmemeli. Yetkili ekip incelemesi gerekli.")
    return result(None,"Dış inceleme eşikleri aşılmadı.",interior=True)

def aggregate(rows):
    """Only reviewed element grades; count one physical element per floor and code."""
    elements = {}
    for row in rows:
        floor = str(row["floor"]).strip()
        code = str(row["element_code"]).strip().casefold()
        typ = row["element_type"]
        grade = row.get("confirmed_grade")
        if not floor or not code or typ not in TYPES or grade not in GRADES:
            raise ValueError("Onaysız/eksik eleman kaydı var.")
        key = (floor,code)
        if key in elements and elements[key]["element_type"] != typ:
            raise ValueError(f"Aynı eleman kodu farklı türlerle kayıtlı: {floor}/{code}")
        if key not in elements or GRADES.index(grade)>GRADES.index(elements[key]["confirmed_grade"]):
            elements[key] = dict(row)
    return list(elements.values())

def interior(rows, critical_floor, complete, nonstructural, permit_date, law4708):
    elements = aggregate(rows)
    if not complete or not elements or not critical_floor:
        return result(None,"Tüm taşıyıcıların ve en hasarlı katın incelemesi doğrulanmalı.")
    critical = [r for r in elements if str(r["floor"]).strip()==str(critical_floor).strip()]
    if not critical:
        return result(None,"Seçilen katta onaylı eleman kaydı yok.")
    vertical = [r for r in critical if r["element_type"] in VERTICAL]
    if not vertical:
        return result(None,"Seçilen katta düşey taşıyıcı kaydı yok.")
    c = sum(r["confirmed_grade"]=="C" for r in vertical)
    d = sum(r["confirmed_grade"]=="D" for r in vertical)
    info = {"vertical_C":c,"vertical_D":d,"critical_floor":critical_floor,
            "element_count":len(elements)}
    if all(r["confirmed_grade"]=="O" for r in elements):
        if nonstructural is None:
            return result(None,"Taşıyıcı olmayan deprem hasarı bilgisi gerekli.",**info)
        return result("Az hasarlı" if nonstructural else "Hasarsız",
                      "Tüm taşıyıcılar O; taşıyıcı olmayan hasar durumuna göre.",**info)
    # Compare floors individually. Never pool columns from different storeys.
    def tier(items):
        grades = [r["confirmed_grade"] for r in items if r["element_type"] in VERTICAL]
        if "D" in grades or grades.count("C") >= 2:
            return 3
        if any(r["confirmed_grade"] in ("C", "D") for r in items):
            return 2
        return int(any(r["confirmed_grade"] != "O" for r in items))

    by_floor = {}
    for item in elements:
        by_floor.setdefault(str(item["floor"]).strip(), []).append(item)
    if any(tier(items) > tier(critical) for items in by_floor.values()):
        return result(None, "Başka katta daha ağır bulgu var. Kritik katı kontrol edin.", **info)
    if d >= 1 or c >= 2:
        route = permit_route(permit_date, law4708)
        if route is None:
            return result(None, "Ruhsat tarihi ve 4708 kapsamını doğrulayın.", **info)
        if route:
            return result(None, "Kategori 2 yöntemi gerekli.", redirect="KATEGORI_2", **info)
        return result("Ağır hasarlı", "Kritik katta en az 1 D veya 2 C düşey taşıyıcı.", **info)
    if any(r["element_type"] in ("Kiriş", "Merdiven") and
           r["confirmed_grade"] in ("C", "D") for r in critical):
        return result("Orta hasarlı", "Kritik katta kiriş veya merdivende C/D hasarı var.", **info)
    if c == 1:
        return result(None, "Tek C düşey taşıyıcı ve kiriş/merdivende C/D yok. "
                      "EK-1 metni ve Şekil 2.8 için uzman değerlendirmesi gerekli.", **info)
    return result("Az hasarlı", "İncelenen katta C/D taşıyıcı veya merdiven hasarı yok.", **info)
