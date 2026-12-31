"""CE491 · Model 6.2 — Single-Page Building Damage Assessment & Reporting Application."""
from __future__ import annotations

import io
from hashlib import sha256
import re
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageOps
from streamlit_folium import st_folium

from aruco_scale import analyze_card
from assessment_engine import SCOPE_MESSAGES, CATEGORY_LABELS, DISCLAIMER_TEXT, evaluate_building_assessment
from auto_rules import assess
from building_3d import building_3d_html, building_dimensions
from building_rules import GRADES, TYPES
from crack_engine import CrackEngine
from dashboard_ui import (
    apply_theme,
    decision_path,
    floor_overview,
    grade_badge_html,
    grade_chart,
    hero_header, masthead, workflow, summary, card_title, support_meter, exterior_summary,
    result_card,
    section_header,
    step_label,
)
from engine import Engine, parse_optional_width, pixel_hash
from map_component import DEFAULT_LAT, DEFAULT_LON, DEFAULT_ZOOM, build_location_map
from model5_ab import advise, estimate
from pdf_report import generate_building_pdf
from model_support import region_support, percent
from yolo_engine import NAMES as DAMAGE
from yolo_engine import detect_damage


st.set_page_config(
    page_title="CE491 · Bina Hasar Tespit ve Analiz Programı",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="collapsed",
)
apply_theme()

MAX_BYTES = 15 * 1024 * 1024
GRADE_OPTIONS = ["O", "A", "B", "C", "D", "Sıva / Kapsam Dışı"]
ELEMENT_TYPE_OPTIONS = ["Kolon", "Kiriş", "Perde", "Merdiven", "Döşeme", "Dolgu Duvar", "Dış Cephe"]
CITY_PRESETS = {
    "— Hızlı konum seç —": None,
    "Gebze / Kocaeli (GTÜ)": (40.8027, 29.4307),
    "İstanbul (Fatih)": (41.0082, 28.9784),
    "Ankara (Çankaya)": (39.9208, 32.8541),
    "İzmir (Konak)": (38.4237, 27.1428),
    "Kahramanmaraş": (37.5858, 36.9371),
    "Hatay (Antakya)": (36.2023, 36.1613),
    "Malatya": (38.3552, 38.3095),
    "Adıyaman": (37.7648, 38.2786),
    "Sakarya (Adapazarı)": (40.7569, 30.3781),
    "Bursa": (40.1885, 29.0610),
}


@st.cache_resource(show_spinner="Eğitilmiş model ve CNN ağırlıkları yükleniyor…")
def get_engine():
    return Engine()


@st.cache_resource(show_spinner="SDNET ve DeepCrack ağırlıkları yükleniyor…")
def get_cracks():
    return CrackEngine()


def percent(x):
    return "—" if x is None else f"%{100 * x:.2f}"


def csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8-sig")


def read_image(data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise ValueError("Tek fotoğraf en fazla 15 MB olabilir.")
    return pixel_hash(data)


def analyze(data: bytes, width: float | None, visuals: bool = True) -> dict:
    """Preserved CE491 Model 6.2 AI inference pipeline (YOLO + MRDenseNet + SDNET + DeepCrack + ArUco + Model 5)."""
    rows, boxes = detect_damage(data)
    only_crack = {row["class"] for row in rows} == {"concrete_crack"}
    base = get_engine().predict(data, None, include_mobile=True, compare_ab=only_crack and width is None)
    result = assess(
        base["ham_tahmin"],
        rows,
        width,
        lambda: analyze_card(get_cracks(), data, "Sağ"),
        lambda: get_cracks().analyze(data, None, visuals=visuals),
        votes=base["oylar"],
        ab_votes=base.get("ab_votes", ()),
    )
    result.update(advise(result, rows, lambda: estimate(base["_mobile"])))
    lead = result["oncelikli_etiket"]
    result["oncelikli_bulgu"] = DAMAGE.get(lead, lead) if lead else ""
    result["karar_surumu"] = "6.2-YOLO"
    if (
        lead
        and base["ham_tahmin"] in ("C", "D")
        and result["nihai_sinif"] in ("A", "B", "C")
        and "OABCD".index(base["ham_tahmin"]) > "OABCD".index(result["nihai_sinif"])
    ):
        result["kontrol"] = True
        result["gerekce"] += " Görsel model daha ağır hasar öngörüyor. Ek hasarı sahada kontrol edin."
    result.update(
        support_index=region_support(data, result, base["member_support"], rows, get_engine().predict),
        model3_tahmin=result["nihai_sinif"],
        yolo_bulgular=", ".join(f"{DAMAGE.get(d['class'], d['class'])} %{100 * d['confidence']:.1f}" for d in rows),
    )
    if visuals:
        result["_boxes"] = boxes if rows else None
    else:
        result.pop("_detail", None)
    return result


def _compress_visuals(r: dict) -> dict:
    """Compress numpy overlay arrays to PNG/JPEG bytes to keep session memory low."""
    detail = r.get("_detail") or {}
    for field in ("_preview", "_overlay", "_mask"):
        if isinstance(detail.get(field), np.ndarray):
            pic = Image.fromarray(detail[field])
            buf = io.BytesIO()
            if field == "_mask":
                pic.save(buf, format="PNG")
            else:
                pic.thumbnail((960, 960))
                pic.convert("RGB").save(buf, format="JPEG", quality=90)
            detail[field] = buf.getvalue()
    if isinstance(r.get("_boxes"), np.ndarray):
        pic = Image.fromarray(r["_boxes"])
        pic.thumbnail((960, 960))
        buf = io.BytesIO()
        pic.convert("RGB").save(buf, format="JPEG", quality=90)
        r["_boxes"] = buf.getvalue()
    return r


def show_cracks(c: dict):
    if not c:
        return
    a, b = st.columns(2)
    a.metric("SDNET çatlak aday yamaları", f"{c['sdnet_pozitif_yama']} / {c['sdnet_yama_sayisi']}")
    b.metric("Segmentasyon piksel oranı", percent(c["maske_piksel_orani"]))
    if c["sdnet_catlak_adayi"] != c["segment_catlak_adayi"]:
        st.warning("SDNET ve segmentasyon modülleri arasında uyuşmazlık var; görsel kontrol gerekli.")
    if "_overlay" in c and "_mask" in c:
        x1, x2 = st.columns(2)
        x1.image(c["_overlay"], caption="Segmentasyon maskesi (aday bölgeler)", use_container_width=True)
        x2.image(c["_mask"], caption="Tahmin edilen piksel maskesi", use_container_width=True)
    if c.get("yontem") == "subpixel":
        st.caption("Alt piksel genişlik ölçümü kullanıldı.")
        return
    table = pd.DataFrame(
        {
            "Ölçüm": ["Medyan", "P95", "Maksimum"],
            "px": [c["median_px"], c["p95_px"], c["max_px"]],
            "mm (deneysel)": [c["median_mm"], c["p95_mm"], c["max_mm"]],
        }
    )
    st.dataframe(table.round(3), hide_index=True, use_container_width=True)


def yesno_radio(label: str, key: str, default_index: int = 0) -> bool | None:
    ans = st.radio(label, ["Bilinmiyor", "Hayır", "Evet"], index=default_index, horizontal=True, key=key)
    return {"Bilinmiyor": None, "Hayır": False, "Evet": True}[ans]


def optional_float_input(label: str, key: str, placeholder: str = "Ölçülmediyse boş bırak") -> tuple[float | None, str | None]:
    raw = st.text_input(label, key=key, placeholder=placeholder)
    if not raw.strip():
        return None, None
    try:
        val = float(raw.strip().replace(",", "."))
        if not np.isfinite(val) or val < 0:
            return None, "Ölçüm değeri sıfır veya pozitif olmalıdır."
        return val, None
    except ValueError:
        return None, "Geçerli bir sayı girin (ör. 0,01)."


def floor_choices(num_floors: int) -> list[str]:
    n = max(1, int(num_floors))
    labels = ["Bodrum", "Zemin"]
    labels.extend(str(i) for i in range(1, n))
    return labels


def reset_session():
    keep = set()
    for k in list(st.session_state.keys()):
        if k not in keep:
            del st.session_state[k]
    st.session_state["session_nonce"] = st.session_state.get("session_nonce", 0) + 1


# --- Session defaults ---
nonce = st.session_state.setdefault("session_nonce", 0)
st.session_state.setdefault("map_lat", DEFAULT_LAT)
st.session_state.setdefault("map_lon", DEFAULT_LON)
st.session_state.setdefault("photo_store", {})
st.session_state.setdefault("photo_order", [])


# --- Top Hero Header + Reset Action ---
hero_header()
intro, top_right = st.columns([4, 1], vertical_alignment="center")
with intro:
    masthead()
with top_right:
    st.markdown('<a class="ce-jump" href="#asama-04" target="_self">Rapor bölümüne git ↓</a>', unsafe_allow_html=True)
    if st.button("Yeni İnceleme / Temizle", use_container_width=True):
        reset_session()
        st.rerun()


# ==============================================================================
# BÖLÜM 1: BİNA BİLGİLERİ, HARİTA KONUMU VE DİNAMİK 3B BİNA MODELİ
# ==============================================================================
metadata_slot = st.empty()
nav_slot = st.empty()
section_header("01", "Bina Bilgileri, Konum Haritası ve 3B Temsili Bina Modeli")

col_info, col_3d = st.columns([1.15, 1.0], gap="small")

with col_info:
    with st.container(key="vcard0"):
        card_title("Genel Bina Bilgileri", "Kimlik · geometri · taşıyıcı sistem")
        r1a, r1b = st.columns(2)
        b_code = r1a.text_input("Bina Numarası / Kodu", value="BNA-001", key=f"b_code_{nonce}", placeholder="Örn. BNA-001")
        b_name = r1b.text_input("Bina Adı", value="", key=f"b_name_{nonce}", placeholder="Örn. Cumhuriyet Apt.")

        r2a, r2b = st.columns(2)
        b_floors = int(
            r2a.number_input("Kat Sayısı (Serbest Kat)", min_value=1, max_value=35, value=5, step=1, key=f"b_floors_{nonce}")
        )
        b_area = float(
            r2b.number_input("Taban Alanı (m²)", min_value=15.0, max_value=20000.0, value=250.0, step=10.0, key=f"b_area_{nonce}")
        )

        r3a, r3b = st.columns(2)
        b_year = int(
            r3a.number_input("Yapım Yılı", min_value=1900, max_value=2026, value=2005, step=1, key=f"b_year_{nonce}")
        )
        b_usage = r3b.selectbox(
            "Kullanım Amacı",
            ["Konut", "Ticari", "Karma (Konut + Ticari)", "Kamu / Okul / Hastane", "Endüstriyel / Depo", "Diğer"],
            key=f"b_usage_{nonce}",
        )

        r4a, r4b = st.columns(2)
        b_system = r4a.selectbox("Taşıyıcı Sistem", ["Betonarme", "Diğer"], key=f"b_system_{nonce}")
        with r4b:
            b_special = yesno_radio(
                "İzolatör, sönümleyici, tünel kalıp, kamu veya endüstriyel bina mı?",
                key=f"b_special_ek1_{nonce}_{b_usage}",
            )
        st.caption("Kamu binasında kamu mülkiyeti ve işletmesi aranır. Endüstriyel bina tanımı "
                   "600 m² üzerindeki üretim, depolama ve lojistik binalarını kapsar.")
        b_permit = b_law = None
        if b_system == "Betonarme" and b_special is not True and b_floors <= 15:
            with st.expander("İnşaat ruhsatı ve yapı denetimi", expanded=b_area > 600 or b_floors > 10):
                st.caption("Yapım yılı ruhsat yerine geçmez. EK-1 için esas tarih 23.06.2021.")
                b_permit = st.date_input("İnşaat ruhsat tarihi", value=None,
                    min_value=date(1900, 1, 1), max_value=date.today(), key=f"permit_{nonce}")
                b_law = yesno_radio("4708 sayılı Kanun kapsamında mı?", f"law_{nonce}")

        b_address = st.text_input(
            "Adres / Konum Açıklaması",
            key=f"b_addr_{nonce}",
            placeholder="Mahalle, sokak, ilçe / il bilgisi",
        )

        dims = building_dimensions(b_floors, b_area)

        scope_slot = st.empty()
        st.caption(
            f"Temsili boyutlar {dims['width_m']:.1f} × {dims['depth_m']:.1f} m · H ≈ {dims['total_height_m']:.1f} m. "
            "En alt serbest katın alanını girin. 600 m² ve 10 serbest kat dahildir. "
            "Eşik aşılırsa ruhsat ve 4708 kapsamı da değerlendirilir."
        )

with col_3d:
    with st.container(key="vcard1"):
        card_title("Dinamik 3B Temsili Bina Modeli", "Taşıyıcı çerçeve")
        model_slot = st.container()

# Interactive Location Map (OpenStreetMap / Folium)
with st.container(key="vcard2"):
    card_title("Bina Konumu — İnteraktif Harita (OpenStreetMap)")
    st.caption("Harita üzerinde binanın bulunduğu noktaya tıklayarak enlem ve boylam koordinatlarını otomatik olarak seçebilirsiniz.")

    st.session_state.setdefault(f"lat_input_{nonce}", float(st.session_state["map_lat"]))
    st.session_state.setdefault(f"lon_input_{nonce}", float(st.session_state["map_lon"]))
    pending_coords = st.session_state.pop("pending_map_coords", None)
    if pending_coords:
        st.session_state["map_lat"] = float(pending_coords[0])
        st.session_state["map_lon"] = float(pending_coords[1])
        st.session_state[f"lat_input_{nonce}"] = float(pending_coords[0])
        st.session_state[f"lon_input_{nonce}"] = float(pending_coords[1])

    mc1, mc2, mc3 = st.columns([1.2, 1.0, 1.0])

    def _apply_city_preset():
        chosen = st.session_state.get(f"city_preset_{nonce}")
        coords = CITY_PRESETS.get(chosen)
        if coords:
            st.session_state["pending_map_coords"] = (float(coords[0]), float(coords[1]))

    mc1.selectbox("Hızlı Şehir / Bölge Seçimi", list(CITY_PRESETS.keys()), key=f"city_preset_{nonce}", on_change=_apply_city_preset)

    lat_val = mc2.number_input(
        "Enlem (Latitude)",
        min_value=-85.0,
        max_value=85.0,
        format="%.6f",
        step=0.0005,
        key=f"lat_input_{nonce}",
    )
    lon_val = mc3.number_input(
        "Boylam (Longitude)",
        min_value=-180.0,
        max_value=180.0,
        format="%.6f",
        step=0.0005,
        key=f"lon_input_{nonce}",
    )
    st.session_state["map_lat"] = float(lat_val)
    st.session_state["map_lon"] = float(lon_val)

    fmap = build_location_map(
        st.session_state["map_lat"],
        st.session_state["map_lon"],
        building_label=b_name or b_code or "Seçilen Bina",
        zoom=DEFAULT_ZOOM,
    )
    map_out = st_folium(
        fmap,
        height=330,
        width=None,
        returned_objects=["last_clicked"],
        key=f"osm_map_{nonce}",
    )
    if map_out and map_out.get("last_clicked"):
        click = map_out["last_clicked"]
        clicked_pair = (round(float(click["lat"]), 6), round(float(click["lng"]), 6))
        if clicked_pair != st.session_state.get("last_map_click"):
            st.session_state["last_map_click"] = clicked_pair
            st.session_state["pending_map_coords"] = clicked_pair
            st.rerun()

building_info = {
    "code": b_code.strip(),
    "name": b_name.strip(),
    "floors": b_floors,
    "area": b_area,
    "year": b_year,
    "usage": b_usage,
    "system": b_system,
    "special": b_special,
    "permit_date": b_permit,
    "law4708": b_law,
    "address": b_address.strip(),
    "lat": float(st.session_state["map_lat"]),
    "lon": float(st.session_state["map_lon"]),
}


# ==============================================================================
# BÖLÜM 2: HASAR ANALİZİ (DIŞARIDAN, İÇERİDEN VE FOTOĞRAF YZ ANALİZİ)
# ==============================================================================
section_header("02", "Hasar Analizi")

# --- 2.1 Dışarıdan İnceleme ---
step_label("2.1", "Dışarıdan inceleme")

ext_left, ext_right = st.columns(2, gap="medium")
with ext_left:
    with st.container(key="vcard3"):
        card_title("Göçme durumu")
        ext_full = yesno_radio("Bina tamamen çökmüş mü?", key=f"ext_full_{nonce}")
        ext_partial = yesno_radio("Bir veya daha fazla katta göçme var mı?", key=f"ext_partial_{nonce}")

    with st.container(key="vcard4"):
        card_title("Temel rijit dönmesi")
        ext_rotation, rot_err = optional_float_input(
            "Farklı oturma kaynaklı rijit dönme (derece)",
            key=f"ext_rotation_{nonce}",
        )
        if rot_err:
            st.error(rot_err)
        st.caption("Eşikler: 1° (Ağır hasarlı) ve 3° (Acil yıktırılacak)")

with ext_right:
    with st.container(key="vcard5"):
        card_title("Kalıcı göreli kat ötelemesi")
        ext_drift, drift_err = optional_float_input(
            "En büyük kalıcı göreli kat ötelemesi d/h (oran, ör. 0,01)",
            key=f"ext_drift_{nonce}",
        )
        if drift_err:
            st.error(drift_err)
        elif ext_drift is not None:
            st.metric("Öteleme oranı", f"%{ext_drift * 100:.2f}")
        st.caption("Eşikler: 0,01 ve 0,03")

    with st.container(key="vcard6"):
        card_title("Üniform oturma")
        ext_settlement, settle_err = optional_float_input(
            "Üniform oturma / kat yüksekliği h_u/h",
            key=f"ext_settlement_{nonce}",
        )
        if settle_err:
            st.error(settle_err)
        ext_blocked = yesno_radio("Üniform oturma bina kullanımını engelliyor mu?", key=f"ext_blocked_{nonce}")

with st.container(key="vcard7"):
    ext_unsafe = yesno_radio("İç inceleme tehlikeli mi?", key=f"ext_unsafe_{nonce}")

exterior_inputs = {
    "full": ext_full,
    "partial": ext_partial,
    "drift": ext_drift,
    "rotation": ext_rotation,
    "settlement": ext_settlement,
    "blocked": ext_blocked,
    "unsafe": ext_unsafe,
}


# --- 2.2 Fotoğraf Üzerinden Yapay Zekâ Destekli Hasar Analizi ---
exterior_slot = st.empty()
step_label("2.2", "Fotoğraf üzerinden yapay zekâ destekli hasar analizi")

with st.container(key="vcard8"):
    up_top_l, up_top_r = st.columns([3, 1.1])
    with up_top_l:
        photo_source = st.radio("Fotoğraf kaynağı", ["Dosya seç (Çoklu)", "Fotoğraf çek"], horizontal=True, key=f"photo_src_{nonce}")
    with up_top_r:
        aruco_pdf = Path(__file__).with_name("CE491_ArUco_50mm.pdf")
        if aruco_pdf.is_file():
            st.download_button(
                "Referans Kartı (ArUco PDF)",
                aruco_pdf.read_bytes(),
                "CE491_ArUco_50mm.pdf",
                "application/pdf",
                use_container_width=True,
            )

    if photo_source.startswith("Dosya"):
        uploaded_photos = st.file_uploader(
            "Hasar fotoğrafları yükleyin (aynı bina için birden fazla fotoğraf seçilebilir)",
            type=["jpg", "jpeg", "png", "webp", "bmp", "tiff", "tif"],
            accept_multiple_files=True,
            key=f"uploader_{nonce}",
            help="Her fotoğraf mevcut yapay zekâ modelleriyle (YOLO11s + MRDenseNet + SDNET + DeepCrack + Model 5) bağımsız analiz edilir.",
        )
    else:
        cam = st.camera_input("Kamera ile hasar fotoğrafı çek", key=f"cam_{nonce}")
        uploaded_photos = [cam] if cam else []

    manual_widths: dict[str, str] = {}
    if uploaded_photos:
        with st.expander("Fotoğraf başına ölçülmüş çatlak genişliği (mm) — opsiyonel", expanded=False):
            st.caption("Yalnızca fiziksel olarak ölçülmüş taşıyıcı beton çatlağı genişliğini mm cinsinden girin; bilinmiyorsa boş bırakın (ArUco kartı varsa otomatik ölçülür).")
            for i, p in enumerate(uploaded_photos, 1):
                pkey = f"{nonce}_{p.file_id}"
                manual_widths[pkey] = st.text_input(
                    f"{i}. {p.name} (mm)",
                    key=f"mw_{pkey}",
                    placeholder="Örn. 1,2 veya boş bırak",
                )

    act_a, act_b = st.columns([2.2, 1])
    run_ai = act_a.button(
        f"Fotoğrafları Yapay Zekâ ile Analiz Et ({len(uploaded_photos)} fotoğraf)" if uploaded_photos else "Fotoğrafları Yapay Zekâ ile Analiz Et",
        type="primary",
        disabled=not uploaded_photos,
        use_container_width=True,
    )
    if act_b.button("Analiz Edilen Fotoğrafları Temizle", disabled=not st.session_state["photo_order"], use_container_width=True):
        st.session_state["photo_store"] = {}
        st.session_state["photo_order"] = []
        st.rerun()

    if run_ai and uploaded_photos:
        prog = st.progress(0, text="Yapay zekâ analizi başlatılıyor…")
        store = st.session_state["photo_store"]
        order = st.session_state["photo_order"]
        for i, photo in enumerate(uploaded_photos, 1):
            prog.progress((i - 1) / len(uploaded_photos), text=f"Analiz ediliyor ({i}/{len(uploaded_photos)}): {photo.name}")
            pkey = f"{nonce}_{photo.file_id}"
            raw_w = manual_widths.get(pkey, "").strip()
            try:
                data = photo.getvalue()
                h = read_image(data)
                width = parse_optional_width(raw_w)
                if raw_w and (not width or not np.isfinite(width) or width <= 0):
                    raise ValueError("Pozitif bir çatlak genişliği girin veya boş bırakın.")
                res = _compress_visuals(analyze(data, width, visuals=True))
                store[pkey] = {
                    "key": pkey,
                    "filename": photo.name,
                    "hash": h,
                    "image_bytes": data,
                    "input_width_raw": raw_w,
                    "result": res,
                    "error": None,
                }
                if pkey not in order:
                    order.append(pkey)
            except Exception as exc:
                store[pkey] = {
                    "key": pkey,
                    "filename": photo.name,
                    "hash": None,
                    "image_bytes": photo.getvalue(),
                    "input_width_raw": raw_w,
                    "result": None,
                    "error": str(exc) or "Fotoğraf analiz edilemedi.",
                }
                if pkey not in order:
                    order.append(pkey)
        prog.progress(1.0, text="Analiz tamamlandı.")
        prog.empty()

# Render per-photo AI results + manual override & notes
photo_records: list[dict] = []
fl_list = floor_choices(b_floors)

if st.session_state["photo_order"]:
    analysis_slot = st.empty()
    photo_grid = st.container(key="vphotos")
    for idx, pkey in enumerate(st.session_state["photo_order"], 1):
        item = st.session_state["photo_store"].get(pkey)
        if not item:
            continue
        with photo_grid.container(key=f"vcardPhoto{idx}"):
            if item.get("error"):
                st.error(f"{idx}. {item['filename']} — Analiz Hatası: {item['error']}")
                continue

            r = item["result"]
            model_grade = r.get("nihai_sinif")  # 'O'..'D' or None (plaster)
            model_display = model_grade if model_grade in GRADES else "Sıva / Kapsam Dışı"
            default_idx = GRADE_OPTIONS.index(model_display) if model_display in GRADE_OPTIONS else len(GRADE_OPTIONS) - 1

            card_title(f"Fotoğraf {idx:02}", item["filename"])
            p_left, p_right = st.container(), st.container()
            with p_left:
                try:
                    preview_img = ImageOps.exif_transpose(Image.open(io.BytesIO(item["image_bytes"])))
                    st.image(preview_img, use_container_width=True)
                except Exception:
                    st.warning("Önizleme gösterilemedi.")

                with st.expander("YOLO, ArUco ve Çatlak Segmentasyonu", expanded=False):
                    if r.get("_boxes") is not None:
                        st.caption(f"YOLO Bulguları: {r.get('yolo_bulgular') or '—'}")
                        st.image(r["_boxes"], caption="YOLO tespit kutuları", use_container_width=True)
                    detail = r.get("_detail")
                    if detail:
                        if "_preview" in detail:
                            st.image(detail["_preview"], caption="ArUco ölçüm alanı", use_container_width=True)
                        show_cracks(detail)
                    if r.get("_boxes") is None and not detail:
                        st.caption("Bu fotoğraf için ek görsel katman üretilmedi.")

            with p_right:
                # Manual override & metadata controls
                c_grade, c_floor = st.columns([1.4, 1])
                c_type, c_code = st.columns(2)
                chosen_grade = c_grade.selectbox(
                    "Hasar Sınıfı (Model / Manuel)",
                    GRADE_OPTIONS,
                    index=default_idx,
                    key=f"final_grade_{pkey}",
                )
                chosen_floor = c_floor.selectbox(
                    "Kat",
                    fl_list,
                    index=1 if len(fl_list) > 1 else 0,
                    key=f"photo_floor_{pkey}",
                )
                chosen_type = c_type.selectbox(
                    "Eleman Tipi",
                    ELEMENT_TYPE_OPTIONS,
                    index=0,
                    key=f"photo_type_{pkey}",
                )
                chosen_code = c_code.text_input(
                    "Eleman Kodu",
                    value=f"S{idx:02d}",
                    key=f"photo_code_{pkey}",
                    placeholder="S01",
                )

                is_override = chosen_grade != model_display
                st.markdown(
                    grade_badge_html(chosen_grade, manual_override=is_override, model_grade=model_display),
                    unsafe_allow_html=True,
                )

                st.caption(
                    f"**Model Tahmini:** {model_display}  |  **Karar Kaynağı:** {r.get('kaynak', '—')}  |  "
                    f"**Çatlak Analizi:** {r.get('catlak_analizi', '—')}"
                )
                reason, support = st.container(), st.container()
                reason.write(r.get("gerekce", ""))
                index = r.get("support_index") or {}
                if model_grade in GRADES:
                    with support:
                        support_meter(model_grade, index.get("value"), percent(index.get("value")))
                    if "original_value" in index:
                        support.caption(f"İlk destek {percent(index['original_value'])} · Bölge analizi uygulandı.")
                    elif index.get("region_note"):
                        support.caption(index["region_note"] + " İlk destek korundu.")
                    if index:
                        with support.expander("Skor ayrıntıları"):
                            if "original_value" in index:
                                st.caption("İlk destek %60 altında kaldığı için görsel ağırlık tam fotoğraf ve "
                                           "öncelikli YOLO bölgesi arasında eşit paylaşıldı. Hasar sınıfı değişmedi.")
                            for name, (value, weight) in index["parts"].items():
                                st.caption(f"{name} · {percent(value)} (ağırlık {percent(weight)})")
                            st.caption("Görsel üyelerin sınıf payları veya oyları kullanılır. "
                                       "YOLO bulguyu, SDNET ve DeepCrack çatlak varlığını destekler. "
                                       "Eksik bileşenlerin ağırlığı diğerlerine orantılı dağıtılır.")

                info_bits = []
                if r.get("oncelikli_bulgu"):
                    info_bits.append(f"Öncelikli YOLO: **{r['oncelikli_bulgu']}** (%{100 * float(r.get('oncelikli_skor') or 0):.1f})")
                if r.get("kullanilan_mm") is not None:
                    info_bits.append(f"Kullanılan Genişlik: **{float(r['kullanilan_mm']):.3f} mm**")
                m5_status = r.get("model5_durum")
                if m5_status in ("uyumlu", "uyuşmazlık"):
                    info_bits.append(f"Model 5 (A–B): **{r.get('model5_ab')}** ({m5_status})")
                if info_bits:
                    st.markdown(" · ".join(info_bits))

                if r.get("kontrol"):
                    st.caption("**Saha doğrulaması gerekli.**")

                default_include = chosen_grade in GRADES and chosen_type in TYPES
                include_in_bldg = st.checkbox(
                    "Bu eleman kaydını genel bina değerlendirmesine dahil et",
                    value=default_include,
                    key=f"photo_inc_{pkey}",
                )
                user_note = st.text_input(
                    "Fotoğraf Açıklaması / Mühendis Notu",
                    key=f"photo_note_{pkey}",
                    placeholder="Örn. Kolon üst uç bölgesinde kesme çatlağı gözlendi, sınıf manuel doğrulandı…",
                )

                photo_records.append(
                    {
                        "filename": item["filename"],
                        "image_bytes": item["image_bytes"],
                        "model_grade": model_display,
                        "support_index": index,
                        "final_grade": chosen_grade,
                        "manual_override": is_override,
                        "floor": chosen_floor,
                        "element_type": chosen_type,
                        "element_code": chosen_code.strip() or f"E{idx:02d}",
                        "include_in_building": bool(include_in_bldg),
                        "user_note": user_note.strip(),
                        "reason": r.get("gerekce", ""),
                        "source": r.get("kaynak", ""),
                        "crack_analysis": r.get("catlak_analizi", ""),
                        "used_mm": r.get("kullanilan_mm"),
                        "priority_finding": r.get("oncelikli_bulgu", ""),
                        "priority_score": r.get("oncelikli_skor"),
                        "control_required": bool(r.get("kontrol", False)),
                        "yolo_findings": r.get("yolo_bulgular", ""),
                        "model5_status": r.get("model5_durum", ""),
                        "model5_ab": r.get("model5_ab", ""),
                    }
                )
else:
    st.info("Henüz analiz edilmiş fotoğraf yok. Yukarıdan bir veya birden fazla hasar fotoğrafı yükleyip analiz edebilirsiniz.")


# --- 2.3 Genel Bina Hasar Değerlendirmesi ---
section_header("03", "Genel Bina Hasar Değerlendirmesi")

# Never infer an inspection or a complete inventory from uploaded photos.
interior_inputs = {"performed": "Belirtilmedi", "complete": False,
                   "permit_date": b_permit, "law4708": b_law}
assessment = evaluate_building_assessment(building_info, exterior_inputs, interior_inputs, photo_records)
elements = assessment["aggregated_elements"]
if assessment["internal_used"] and elements:
    # Ask only for evidence required by the existing EK-1 branch.
    with st.popover("EK-1 hesabını tamamla"):
        floors = [f for f in fl_list if any(e["floor"] == f and e["element_type"] in ("Kolon", "Perde") for e in elements)]
        if not floors:
            st.info("Kritik kat için kolon veya perde kaydı gerekli.")
        else:
            floor = st.selectbox("Kritik kat", floors, index=None, placeholder="Kat seçin", key=f"critical_{nonce}")
            interior_inputs["critical_floor"] = floor
            if floor:
                vertical = [e["confirmed_grade"] for e in elements
                            if e["floor"] == floor and e["element_type"] in ("Kolon", "Perde")]
                if all(e["confirmed_grade"] == "O" for e in elements):
                    interior_inputs["nonstructural"] = yesno_radio("Taşıyıcı olmayan elemanlarda deprem hasarı var mı?", f"nonstruct_{nonce}")
                if "D" in vertical or vertical.count("C") >= 2:
                    from building_rules import permit_route
                    if permit_route(b_permit, b_law) is None:
                        st.warning("Bina bilgileri bölümünden ruhsat tarihi ve 4708 kapsamını tamamlayın.")
                scope = (nonce, building_info, exterior_inputs, interior_inputs, elements)
                interior_inputs["complete"] = st.checkbox(
                    "Kritik kat dahil tüm taşıyıcıları ve merdivenleri inceledim. Kayıtlar eksiksiz.",
                    key="verified_" + sha256(repr(scope).encode()).hexdigest())
                if interior_inputs["complete"]:
                    interior_inputs["performed"] = "Tam"
                assessment = evaluate_building_assessment(building_info, exterior_inputs, interior_inputs, photo_records)

with metadata_slot.container():
    summary([("Bina kodu", b_code or "—"), ("Bina adı", b_name or "—"),
             ("Taşıyıcı sistem", b_system), ("Yönetmelik", "EK-1 §2.2.1–2.2.2.1")])
with nav_slot.container():
    workflow(assessment)
with exterior_slot.container():
    exterior_summary(assessment["exterior_result"])
if photo_records:
    with analysis_slot.container():
        summary([("Fotoğraf", assessment["photo_count"]), ("Hesaba katılan eleman", len(elements)),
                 ("Manuel düzeltme", assessment["override_count"]),
                 ("Saha kontrolü gereken", sum(bool(r["control_required"]) for r in photo_records))])
cat = assessment["category"]
notice = f"**EK-1 · {assessment['category_label']}** — {SCOPE_MESSAGES[cat]}"
if cat == "KATEGORI_1":
    scope_slot.success(notice)
else:
    if assessment["ek1_result"].get("redirect"):
        notice += " Kritik kat bulguları ve ruhsat bilgileri nedeniyle yöntem değişti."
    scope_slot.warning(notice + " Fotoğraflar eleman bazında analiz edilebilir.")
with model_slot:
    html_3d = building_3d_html(
        floors=b_floors,
        base_area=b_area,
        building_name=b_name,
        building_code=b_code,
        damage_grade=assessment.get("display_grade"),
        height_px=475,
    )
    if hasattr(st, "iframe"):
        st.iframe(html_3d, height=485)
    else:
        components.html(html_3d, height=485)
    summary([("Kat", b_floors), ("Kat yüksekliği", f"{dims['story_height_m']:.2f} m"),
             ("Taban", f"{b_area:g} m²"), ("Yükseklik", f"≈ {dims['total_height_m']:.1f} m")])
    st.caption("Temsili çerçeve · Akslar ve eleman konumları şematiktir.")
result_card(
    assessment["grade_basis"],
    assessment.get("display_grade") or assessment["pending_label"],
    assessment.get("display_grade"),
    assessment.get("display_reason", ""),
)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Bina Kapsamı", assessment["category_label"])
m2.metric("Analiz Edilen Fotoğraf", assessment["photo_count"])
m3.metric("Hesaba Katılan Eleman", len(assessment["aggregated_elements"]))
m4.metric("Manuel Sınıf Düzeltmesi", assessment["override_count"])

res_l, res_r = st.columns([1.0, 1.15], gap="medium")
with res_l:
    with st.container(key="vcard9"):
        card_title("Mühendislik Karar Akışı (EK-1)")
        decision_path(
            assessment["category"],
            assessment["exterior_result"],
            assessment["internal_used"],
            assessment["ek1_result"],
        )

with res_r:
    with st.container(key="vcard10"):
        card_title("Eleman Hasar Dağılımı ve Özet")
        if assessment["aggregated_elements"]:
            agg_df = pd.DataFrame(assessment["aggregated_elements"])
            grade_chart(assessment["grade_counts"])
            floor_overview(agg_df, key=f"floor_ov_{nonce}")
        else:
            st.caption("Bina hesabına dahil edilmiş taşıyıcı eleman (Kolon, Kiriş, Perde, Merdiven) fotoğrafı eklendiğinde sınıf ve kat dağılımı burada otomatik görüntülenir.")
        ek_out = assessment["ek1_result"]
        if "vertical_C" in ek_out:
            st.write(f"**Kritik Kat ({ek_out.get('critical_floor')}) Düşey Taşıyıcılar:** C = {ek_out['vertical_C']} · D = {ek_out['vertical_D']}")

for warn in assessment["warnings"]:
    st.warning(warn)

st.caption("Kaynak: EK-1 (§2.2.1–2.2.2.1, Şekil 2.8) ve CE491 Model 6.2 Yapay Zekâ Motoru. " + DISCLAIMER_TEXT)


# ==============================================================================
# BÖLÜM 3: BİNA HASAR İNCELEME RAPORU (PDF RAPORU OLUŞTUR VE İNDİR)
# ==============================================================================
section_header("04", "Bina Hasar İnceleme Raporu")

with st.container(key="vcardReport"):
    card_title("İnceleme Bilgileri ve Mühendis Notları", "PDF · A4")
    st.markdown(
        "Tüm bina bilgileri, konum koordinatları, harita görüntüsü, 3B temsili bina modeli, dış inceleme bulguları, "
        "fotoğraf bazlı yapay zekâ sınıflandırmaları, manuel düzeltmeler ve genel değerlendirme tek bir akademik PDF raporunda birleştirilir."
    )
    rep_c1, rep_c2 = st.columns([1, 1.8])
    inspector_name = rep_c1.text_input(
        "İncelemeyi Yapan (Ad Soyad / Unvan)",
        key=f"inspector_{nonce}",
        placeholder="Örn. İnş. Müh. Ad Soyad",
    )
    final_notes = rep_c2.text_area(
        "Genel Sonuç ve Mühendis Değerlendirme Notları",
        height=76,
        key=f"final_notes_{nonce}",
        placeholder="Rapora eklenecek genel değerlendirme, öneri veya saha notları…",
    )

    btn_col1, btn_col2 = st.columns([1.6, 1.0])
    build_pdf_clicked = btn_col1.button(
        "PDF Raporu Oluştur ve İndir",
        type="primary",
        use_container_width=True,
    )

    if photo_records:
        export_df = pd.DataFrame(
            [
                {
                    "Fotoğraf": r["filename"],
                    "Kat": r["floor"],
                    "Eleman Tipi": r["element_type"],
                    "Eleman Kodu": r["element_code"],
                    "Model Tahmini": r["model_grade"],
                    "Nihai Sınıf": r["final_grade"],
                    "Manuel Düzeltme": "Evet" if r["manual_override"] else "Hayır",
                    "Kullanılan mm": r["used_mm"],
                    "Öncelikli YOLO": r["priority_finding"],
                    "Açıklama": r["user_note"] or r["reason"],
                }
                for r in photo_records
            ]
        )
        btn_col2.download_button(
            "Fotoğraf Tablosunu İndir (CSV)",
            csv_bytes(export_df),
            f"CE491_{re.sub(r'[^A-Za-z0-9_-]+', '_', b_code or 'Bina')}_fotograflar.csv",
            "text/csv",
            use_container_width=True,
        )

    # Hide stale downloads after any change to the report inputs.
    fingerprint = sha256(repr((building_info, exterior_inputs, interior_inputs, assessment,
                               inspector_name, final_notes)).encode())
    for record in photo_records:
        fingerprint.update(record["image_bytes"])
        fingerprint.update(repr({k: v for k, v in record.items() if k != "image_bytes"}).encode())
    if st.session_state.get("pdf_inputs") != fingerprint.digest():
        st.session_state.pop("generated_pdf", None)
        st.session_state["pdf_inputs"] = fingerprint.digest()

    if build_pdf_clicked:
        with st.spinner("PDF raporu oluşturuluyor (harita, 3B bina modeli ve fotoğraflar işleniyor)…"):
            try:
                now_dt = datetime.now()
                pdf_bytes = generate_building_pdf(
                    building_info=building_info,
                    exterior_inputs=exterior_inputs,
                    interior_inputs=interior_inputs,
                    photo_records=photo_records,
                    assessment=assessment,
                    inspector_name=inspector_name,
                    final_notes=final_notes,
                    inspection_dt=now_dt,
                )
                safe_code = re.sub(r"[^A-Za-z0-9_-]+", "_", b_code.strip() or "Bina")
                pdf_filename = f"Bina_Hasar_Inceleme_Raporu_{safe_code}_{now_dt.strftime('%Y%m%d_%H%M')}.pdf"
                st.session_state["generated_pdf"] = (pdf_bytes, pdf_filename, now_dt.strftime("%d.%m.%Y %H:%M:%S"))
            except Exception as exc:
                st.error(f"PDF raporu oluşturulamadı: {exc}")

    if st.session_state.get("generated_pdf"):
        pdf_bytes, pdf_filename, gen_time = st.session_state["generated_pdf"]
        st.success(f"PDF raporu hazırlandı ({gen_time} · {len(pdf_bytes) / 1024:.1f} KB). İndirmek için aşağıdaki düğmeye tıklayın.")
        st.download_button(
            "Hazır PDF Raporunu İndir (.pdf)",
            data=pdf_bytes,
            file_name=pdf_filename,
            mime="application/pdf",
            type="primary",
            use_container_width=True,
            key=f"download_pdf_btn_{nonce}",
        )
