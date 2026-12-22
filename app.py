"""CE491 · Model 6.2 — Single-Page Building Damage Assessment & Reporting Application."""
from __future__ import annotations

import io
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
from assessment_engine import CATEGORY_LABELS, DISCLAIMER_TEXT, evaluate_building_assessment
from auto_rules import assess
from building_3d import building_3d_html, building_dimensions
from building_rules import GRADES, TYPES
from crack_engine import CrackEngine
from dashboard_ui import (
    apply_theme,
    decision_path,
    disclaimer_box,
    floor_overview,
    grade_badge_html,
    grade_chart,
    hero_header,
    result_card,
    section_header,
    step_label,
)
from engine import Engine, parse_optional_width, pixel_hash
from map_component import DEFAULT_LAT, DEFAULT_LON, DEFAULT_ZOOM, build_location_map
from model5_ab import advise, estimate
from pdf_report import generate_building_pdf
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
STRUCTURAL_LEVELS = ["İncelenemedi", "Hasarsız / O", "Hafif / A", "Orta / B", "Ağır / C", "Çok Ağır / D"]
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
top_left, top_right = st.columns([5, 1.3])
with top_left:
    disclaimer_box(DISCLAIMER_TEXT)
with top_right:
    st.write("")
    if st.button("Yeni İnceleme / Temizle", use_container_width=True):
        reset_session()
        st.rerun()


# ==============================================================================
# BÖLÜM 1: BİNA BİLGİLERİ, HARİTA KONUMU VE DİNAMİK 3B BİNA MODELİ
# ==============================================================================
section_header("01", "Bina Bilgileri, Konum Haritası ve 3B Temsili Bina Modeli")

col_info, col_3d = st.columns([1.15, 1.0], gap="large")

with col_info:
    with st.container(border=True):
        st.markdown("**Genel Bina Bilgileri**")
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
            b_special = yesno_radio("Özel sistem / izolatör / endüstriyel?", key=f"b_special_{nonce}", default_index=1)

        b_address = st.text_input(
            "Adres / Konum Açıklaması",
            key=f"b_addr_{nonce}",
            placeholder="Mahalle, sokak, ilçe / il bilgisi",
        )

        dims = building_dimensions(b_floors, b_area)
        from building_rules import category as calc_category

        live_cat = calc_category(b_area, b_floors, b_system, b_special)
        st.caption(
            f"**EK-1 Kapsam:** {CATEGORY_LABELS.get(live_cat, live_cat)}  ·  "
            f"**Temsili Boyutlar:** {dims['width_m']:.1f} × {dims['depth_m']:.1f} m · H ≈ {dims['total_height_m']:.1f} m  ·  "
            "Kategori 1: taban alanı < 600 m², en fazla 10 serbest kat."
        )

with col_3d:
    with st.container(border=True):
        st.markdown("**Dinamik 3B Temsili Bina Modeli**")
        html_3d = building_3d_html(
            floors=b_floors,
            base_area=b_area,
            building_name=b_name,
            building_code=b_code,
            damage_grade=st.session_state.get("last_display_grade"),
            height_px=438,
        )
        if hasattr(st, "iframe"):
            st.iframe(html_3d, height=448)
        else:
            components.html(html_3d, height=448)

# Interactive Location Map (OpenStreetMap / Folium)
with st.container(border=True):
    st.markdown("**Bina Konumu — İnteraktif Harita (OpenStreetMap)**")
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
    "address": b_address.strip(),
    "lat": float(st.session_state["map_lat"]),
    "lon": float(st.session_state["map_lon"]),
}


# ==============================================================================
# BÖLÜM 2: HASAR ANALİZİ (DIŞARIDAN, İÇERİDEN VE FOTOĞRAF YZ ANALİZİ)
# ==============================================================================
section_header("02", "Hasar Analizi")

# --- 2.1 Dışarıdan İnceleme (Görseldeki tüm adımlar eksiksiz + ek gözlemler) ---
step_label("2.1", "Dışarıdan inceleme")

ext_left, ext_right = st.columns(2, gap="medium")
with ext_left:
    with st.container(border=True):
        st.markdown("**Göçme durumu**")
        ext_full = yesno_radio("Bina tamamen çökmüş mü?", key=f"ext_full_{nonce}")
        ext_partial = yesno_radio("Bir veya daha fazla katta göçme var mı?", key=f"ext_partial_{nonce}")

    with st.container(border=True):
        st.markdown("**Temel rijit dönmesi**")
        ext_rotation, rot_err = optional_float_input(
            "Farklı oturma kaynaklı rijit dönme (derece)",
            key=f"ext_rotation_{nonce}",
        )
        if rot_err:
            st.error(rot_err)
        st.caption("Eşikler: 1° (Ağır hasarlı) ve 3° (Acil yıktırılacak)")

with ext_right:
    with st.container(border=True):
        st.markdown("**Kalıcı göreli kat ötelemesi**")
        ext_drift, drift_err = optional_float_input(
            "En büyük kalıcı göreli kat ötelemesi d/h (oran, ör. 0,01)",
            key=f"ext_drift_{nonce}",
        )
        if drift_err:
            st.error(drift_err)
        elif ext_drift is not None:
            st.metric("Öteleme oranı", f"%{ext_drift * 100:.2f}")
        st.caption("Eşikler: 0,01 ve 0,03")

    with st.container(border=True):
        st.markdown("**Üniform oturma**")
        ext_settlement, settle_err = optional_float_input(
            "Üniform oturma / kat yüksekliği h_u/h",
            key=f"ext_settlement_{nonce}",
        )
        if settle_err:
            st.error(settle_err)
        ext_blocked = yesno_radio("Üniform oturma bina kullanımını engelliyor mu?", key=f"ext_blocked_{nonce}")

with st.container(border=True):
    st.markdown("**Ek Dış İnceleme, Eğilme, Zemin, Cephe ve Kat Gözlemleri**")
    ex1, ex2, ex3 = st.columns(3)
    with ex1:
        ext_unsafe = yesno_radio("İç inceleme tehlikeli mi?", key=f"ext_unsafe_{nonce}")
    with ex2:
        ext_tilting = st.selectbox(
            "Eğilme / Şakülden Sapma Durumu",
            ["Gözlenmedi", "Hafif", "Belirgin", "Ağır", "Bilinmiyor"],
            key=f"ext_tilting_{nonce}",
        )
    with ex3:
        ext_facade = st.selectbox(
            "Dış Cephe Hasarları",
            [
                "Hasarsız",
                "Hafif sıva / kaplama çatlağı",
                "Dış dolgu duvar hasarı / düşme riski",
                "Ağır cephe / parapet / kalkan duvar hasarı",
                "Bilinmiyor",
            ],
            key=f"ext_facade_{nonce}",
        )

    ext_ground = st.multiselect(
        "Zemin Deformasyonları",
        [
            "Gözlenmedi",
            "Zemin yarılması / çatlaması",
            "Sıvılaşma belirtisi",
            "Şev kayması / heyelan",
            "Temel çevresinde oturma / boşluk",
        ],
        default=["Gözlenmedi"],
        key=f"ext_ground_{nonce}",
    )
    eg1, eg2 = st.columns(2)
    ext_floor_notes = eg1.text_area(
        "Dışarıdan Kat İncelemesi (Yumuşak kat, giriş/ara kat dış gözlemi)",
        height=76,
        key=f"ext_floor_notes_{nonce}",
        placeholder="Örn. Giriş katında dolgu duvar açıklığı fazla, 1. kat köşe kolonunda dıştan gözlenen çatlak…",
    )
    ext_notes = eg2.text_area(
        "Dış İnceleme Genel Açıklama",
        height=76,
        key=f"ext_notes_{nonce}",
        placeholder="Dış incelemeye ait ek mühendis gözlemleri…",
    )

exterior_inputs = {
    "full": ext_full,
    "partial": ext_partial,
    "drift": ext_drift,
    "rotation": ext_rotation,
    "settlement": ext_settlement,
    "blocked": ext_blocked,
    "unsafe": ext_unsafe,
    "tilting": ext_tilting,
    "ground_deformations": ext_ground,
    "facade_damage": ext_facade,
    "floor_exterior_notes": ext_floor_notes.strip(),
    "exterior_notes": ext_notes.strip(),
}


# --- 2.2 İçeriden İnceleme ---
step_label("2.2", "İçeriden inceleme")

with st.container(border=True):
    int_status_choice = st.radio(
        "İçeriden inceleme durumu",
        [
            "Tam — İçeriden inceleme yapıldı",
            "Kısmen — Kısmi inceleme yapılabildi",
            "Yapılamadı — İçeriden inceleme gerçekleştirilemedi",
        ],
        horizontal=True,
        key=f"int_performed_{nonce}",
    )
    int_performed = int_status_choice.split(" — ")[0]

    int_unable_reason = ""
    int_unable_notes = ""
    if int_performed != "Tam":
        u1, u2 = st.columns([1, 1.6])
        int_unable_reason = u1.selectbox(
            "İncelemenin gerçekleştirilememe / kısıt nedeni",
            [
                "Güvenlik / göçme riski",
                "Bina kilitli / erişim sağlanamadı",
                "Malik / yönetici izni alınamadı",
                "Enkaz / su baskını / fiziksel engel",
                "Diğer",
            ],
            key=f"int_unable_reason_{nonce}",
        )
        int_unable_notes = u2.text_input(
            "Kısıt açıklaması",
            key=f"int_unable_notes_{nonce}",
            placeholder="Hangi katlara/bölümlere girilemediğini belirtin…",
        )

    int_col = int_beam = int_wall = int_slab = int_stair = int_infill = "İncelenemedi"
    int_crack = int_crush = int_rebar = "Gözlenmedi"
    int_notes = ""
    int_critical_floor = None
    int_complete = False
    int_nonstructural = None
    int_permit_date = None
    int_law4708 = None

    if int_performed != "Yapılamadı":
        st.markdown("**Taşıyıcı ve Yapısal Olmayan Eleman Gözlemleri**")
        ic1, ic2, ic3 = st.columns(3)
        int_col = ic1.selectbox("Kolon Hasarı", STRUCTURAL_LEVELS, index=1, key=f"int_col_{nonce}")
        int_beam = ic2.selectbox("Kiriş Hasarı", STRUCTURAL_LEVELS, index=1, key=f"int_beam_{nonce}")
        int_wall = ic3.selectbox(
            "Perde Duvar Hasarı",
            ["Mevcut Değil / İncelenemedi", "Hasarsız / O", "Hafif / A", "Orta / B", "Ağır / C", "Çok Ağır / D"],
            key=f"int_wall_{nonce}",
        )

        ic4, ic5, ic6 = st.columns(3)
        int_slab = ic4.selectbox(
            "Döşeme Hasarı",
            ["Hasarsız", "Hafif çatlak", "Orta düzey hasar", "Ağır hasar / sehim", "İncelenemedi"],
            key=f"int_slab_{nonce}",
        )
        int_stair = ic5.selectbox("Merdiven Hasarı", STRUCTURAL_LEVELS, index=1, key=f"int_stair_{nonce}")
        int_infill = ic6.selectbox(
            "Dolgu Duvar Hasarı",
            ["Hasarsız", "Sıva / kılcal çatlak", "X-şekilli kesme çatlağı", "Düzlem dışı ayrılma / devrilme", "İncelenemedi"],
            key=f"int_infill_{nonce}",
        )

        ic7, ic8, ic9 = st.columns(3)
        int_crack = ic7.selectbox(
            "Beton Çatlakları",
            ["Gözlenmedi", "Kılcal (< 0,2 mm)", "İnce (0,2–1,0 mm)", "Geniş (1,0–3,0 mm)", "Çok geniş (> 3,0 mm)"],
            key=f"int_crack_{nonce}",
        )
        int_crush = ic8.selectbox(
            "Beton Ezilmesi / Kabuk Dökülmesi",
            ["Gözlenmedi", "Yerel kabuk dökülmesi", "Yaygın kabuk dökülmesi", "Çekirdek beton ezilmesi"],
            key=f"int_crush_{nonce}",
        )
        int_rebar = ic9.selectbox(
            "Donatı Hasarı",
            ["Gözlenmedi", "Donatı açığa çıkmış", "Etriye açılması / sıyrılma", "Donatı burkulması", "Donatı kopması"],
            key=f"int_rebar_{nonce}",
        )

        st.divider()
        st.markdown("**EK-1 Kategori 1 İç İnceleme ve Ruhsat Bilgileri**")
        ek1_a, ek1_b = st.columns(2)
        fl_opts = floor_choices(b_floors)
        int_critical_floor = ek1_a.selectbox(
            "Uzman tarafından belirlenen en hasarlı (kritik) kat",
            fl_opts,
            index=1 if len(fl_opts) > 1 else 0,
            key=f"int_crit_floor_{nonce}",
        )
        with ek1_b:
            int_nonstructural = yesno_radio("Taşıyıcı olmayan elemanlarda deprem hasarı var mı?", key=f"int_nonstruct_{nonce}")

        ek2_a, ek2_b = st.columns(2)
        with ek2_a:
            permit_known = st.checkbox("Yapı ruhsat tarihi biliniyor", key=f"int_permit_known_{nonce}")
            if permit_known:
                int_permit_date = st.date_input(
                    "İnşaat ruhsat tarihi",
                    value=date(max(1950, min(b_year, date.today().year)), 1, 1),
                    min_value=date(1900, 1, 1),
                    max_value=date.today(),
                    key=f"int_permit_date_{nonce}",
                )
        with ek2_b:
            int_law4708 = yesno_radio("4708 sayılı Yapı Denetimi Kanunu kapsamında mı?", key=f"int_law4708_{nonce}")

        int_complete = st.checkbox(
            "Tüm taşıyıcı sistemler, merdivenler ve en hasarlı kat değerlendirilmiştir; kayıtlar eksiksizdir.",
            key=f"int_complete_{nonce}",
        )
        int_notes = st.text_area(
            "İç İnceleme Açıklaması / Mühendis Notları",
            height=72,
            key=f"int_notes_{nonce}",
            placeholder="İç mekan taşıyıcı ve yapısal olmayan elemanlara ilişkin ek değerlendirmeler…",
        )

interior_inputs = {
    "performed": int_performed,
    "unable_reason": int_unable_reason,
    "unable_notes": int_unable_notes.strip(),
    "column_damage": int_col,
    "beam_damage": int_beam,
    "shear_wall_damage": int_wall,
    "slab_damage": int_slab,
    "stair_damage": int_stair,
    "infill_damage": int_infill,
    "crack_observation": int_crack,
    "concrete_crushing": int_crush,
    "rebar_damage": int_rebar,
    "critical_floor": int_critical_floor,
    "complete": int_complete,
    "nonstructural": int_nonstructural,
    "permit_date": int_permit_date,
    "law4708": int_law4708,
    "interior_notes": int_notes.strip(),
}


# --- 2.3 Fotoğraf Üzerinden Yapay Zekâ Destekli Hasar Analizi ---
step_label("2.3", "Fotoğraf üzerinden yapay zekâ destekli hasar analizi")

with st.container(border=True):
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
    st.markdown(f"**Analiz Edilen Fotoğraflar ({len(st.session_state['photo_order'])})** — Her fotoğrafın altında model tahmini, manuel sınıf düzeltme ve açıklama alanları yer alır.")
    for idx, pkey in enumerate(st.session_state["photo_order"], 1):
        item = st.session_state["photo_store"].get(pkey)
        if not item:
            continue
        with st.container(border=True):
            if item.get("error"):
                st.error(f"{idx}. {item['filename']} — Analiz Hatası: {item['error']}")
                continue

            r = item["result"]
            model_grade = r.get("nihai_sinif")  # 'O'..'D' or None (plaster)
            model_display = model_grade if model_grade in GRADES else "Sıva / Kapsam Dışı"
            default_idx = GRADE_OPTIONS.index(model_display) if model_display in GRADE_OPTIONS else len(GRADE_OPTIONS) - 1

            p_left, p_right = st.columns([1.0, 1.65], gap="medium")
            with p_left:
                try:
                    preview_img = ImageOps.exif_transpose(Image.open(io.BytesIO(item["image_bytes"])))
                    st.image(preview_img, caption=f"{idx}. {item['filename']}", use_container_width=True)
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
                st.markdown(f"**{idx}. {item['filename']}**")
                c_grade, c_floor, c_type, c_code = st.columns([1.25, 0.9, 1.05, 0.85])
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
                st.write(r.get("gerekce", ""))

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
                    st.warning("Saha doğrulaması gerekli — bu fotoğraf için sınıfı sahada kontrol ederek onaylayın.")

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


# --- 2.4 Genel Bina Hasar Değerlendirmesi ---
step_label("2.4", "Genel bina hasar değerlendirmesi")

assessment = evaluate_building_assessment(
    building_info=building_info,
    exterior_inputs=exterior_inputs,
    interior_inputs=interior_inputs,
    photo_records=photo_records,
)
st.session_state["last_display_grade"] = assessment.get("display_grade")

result_card(
    assessment["grade_basis"],
    assessment.get("display_grade") or "Değerlendirme için ek veri gerekli",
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
    with st.container(border=True):
        st.markdown("**Mühendislik Karar Akışı (EK-1)**")
        decision_path(
            assessment["category"],
            assessment["exterior_result"],
            assessment["internal_used"],
            assessment["ek1_result"],
        )

with res_r:
    with st.container(border=True):
        st.markdown("**Eleman Hasar Dağılımı ve Özet**")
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
section_header("03", "Bina Hasar İnceleme Raporu")

with st.container(border=True):
    st.markdown(
        "Tüm bina bilgileri, konum koordinatları, harita görüntüsü, 3B temsili bina modeli, dış/iç inceleme bulguları, "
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
