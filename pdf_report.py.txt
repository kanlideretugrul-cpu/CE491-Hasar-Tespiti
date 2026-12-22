"""Academic & engineering Turkish-UTF8 PDF report generator for CE491 Building Damage Assessment."""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from fpdf import FPDF
from PIL import Image, ImageOps

from assessment_engine import DISCLAIMER_TEXT
from building_3d import building_dimensions, render_building_3d_png
from map_component import render_static_map_png


GRADE_RGB = {
    "Hasarsız": (8, 127, 114),
    "Az hasarlı": (38, 115, 170),
    "Orta hasarlı": (173, 107, 18),
    "Ağır hasarlı": (195, 75, 24),
    "Acil yıktırılacak": (180, 35, 54),
    "Yıkık": (118, 36, 55),
    "O": (8, 127, 114),
    "A": (38, 115, 170),
    "B": (173, 107, 18),
    "C": (195, 75, 24),
    "D": (180, 35, 54),
}


def _find_font_paths() -> tuple[Path, Path, Path]:
    """Locate bundled DejaVuSans Unicode TTF fonts (guaranteed Turkish UTF-8 support)."""
    mpl_ttf = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    candidates = [
        mpl_ttf,
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts/TTF"),
    ]
    for folder in candidates:
        reg = folder / "DejaVuSans.ttf"
        bold = folder / "DejaVuSans-Bold.ttf"
        italic = folder / "DejaVuSans-Oblique.ttf"
        if reg.is_file() and bold.is_file():
            return reg, bold, italic if italic.is_file() else reg
    raise FileNotFoundError("Türkçe karakter destekli DejaVuSans fontu bulunamadı.")


def _fmt_bool(val: Any) -> str:
    if val is True:
        return "Evet"
    if val is False:
        return "Hayır"
    return "Bilinmiyor"


def _fmt_num(val: Any, suffix: str = "", digits: int = 3) -> str:
    if val is None or val == "":
        return "Ölçülmedi"
    try:
        f = float(val)
        text = f"{f:.{digits}f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"{text}{suffix}"
    except Exception:
        return str(val)


def _clean_text(val: Any, fallback: str = "—") -> str:
    if val is None:
        return fallback
    s = str(val).strip()
    return s if s else fallback


def _prepare_jpeg_bytes(raw: bytes, max_px: int = 900) -> tuple[bytes, int, int]:
    """Convert raw image bytes to EXIF-oriented, RGB JPEG bytes with safe dimensions."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    img.thumbnail((max_px, max_px))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=86)
    return buf.getvalue(), img.width, img.height


def _render_grade_chart_png(grade_counts: dict[str, int]) -> bytes | None:
    grades = ["O", "A", "B", "C", "D"]
    vals = [int(grade_counts.get(g, 0)) for g in grades]
    if sum(vals) == 0:
        return None
    colors = ["#087f72", "#2673aa", "#ad6b12", "#c34b18", "#b42336"]
    fig, ax = plt.subplots(figsize=(6.0, 2.3), dpi=180)
    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#f9fbfe")
    bars = ax.bar(grades, vals, color=colors, width=0.52, edgecolor="#22364d", linewidth=0.5)
    for bar, v in zip(bars, vals):
        if v > 0:
            ax.text(bar.get_x() + bar.get_width() / 2, v + 0.08, str(v), ha="center", va="bottom", fontsize=9, fontweight="bold", color="#16293f")
    ax.set_ylim(0, max(vals) + 1.0)
    ax.set_ylabel("Eleman Sayısı", fontsize=8.5, color="#334a62")
    ax.set_title("Onaylanan Taşıyıcı Elemanların Hasar Sınıfı Dağılımı", fontsize=9.5, fontweight="bold", color="#16293f")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=180)
    plt.close(fig)
    return buf.getvalue()


class BuildingReportPDF(FPDF):
    """Custom FPDF document with Turkish Unicode fonts, running header, and page-numbered footer."""

    def __init__(self, header_title: str, report_date_str: str):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.header_title = header_title
        self.report_date_str = report_date_str
        reg, bold, italic = _find_font_paths()
        self.add_font("DejaVu", "", str(reg))
        self.add_font("DejaVu", "B", str(bold))
        self.add_font("DejaVu", "I", str(italic))
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(15, 18, 15)
        self.alias_nb_pages()

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("DejaVu", "B", 8)
        self.set_text_color(70, 95, 122)
        self.cell(120, 6, self.header_title, border=0, align="L")
        self.set_font("DejaVu", "", 8)
        self.cell(0, 6, f"Tarih: {self.report_date_str}", border=0, align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(205, 218, 232)
        self.line(15, self.get_y() + 1, 195, self.get_y() + 1)
        self.ln(4)

    def footer(self):
        self.set_y(-13)
        self.set_draw_color(210, 222, 235)
        self.line(15, self.get_y() - 1, 195, self.get_y() - 1)
        self.set_font("DejaVu", "I", 7.2)
        self.set_text_color(100, 118, 138)
        self.cell(145, 5, "CE491 Araştırma Prototipi · Yapay zekâ çıktıları tek başına resmî hasar tespiti veya güvenlik kararı değildir.", align="L")
        self.set_font("DejaVu", "B", 7.5)
        self.cell(0, 5, f"Sayfa {self.page_no()} / {{nb}}", align="R")

    def section_heading(self, num: str, title: str):
        if self.get_y() > 250:
            self.add_page()
        self.ln(3)
        y = self.get_y()
        self.set_fill_color(232, 240, 249)
        self.set_draw_color(36, 99, 160)
        self.rect(15, y, 180, 8.2, style="F")
        self.set_fill_color(36, 99, 160)
        self.rect(15, y, 2.2, 8.2, style="F")
        self.set_xy(19.5, y + 1.3)
        self.set_font("DejaVu", "B", 10.5)
        self.set_text_color(22, 44, 70)
        self.cell(0, 5.5, f"{num}. {title}", new_x="LMARGIN", new_y="NEXT")
        self.ln(2.8)

    def kv_table(self, rows: list[tuple[str, str]], label_w: float = 64.0):
        val_w = 180.0 - label_w
        for idx, (k, v) in enumerate(rows):
            text_val = _clean_text(v)
            self.set_font("DejaVu", "B", 8.5)
            key_lines = self.multi_cell(label_w - 4, 5.0, k, dry_run=True, output="LINES")
            self.set_font("DejaVu", "", 8.5)
            val_lines = self.multi_cell(val_w - 4, 5.0, text_val, dry_run=True, output="LINES")
            row_h = max(len(key_lines), len(val_lines), 1) * 5.0 + 2.4

            if self.get_y() + row_h > 274:
                self.add_page()

            y0 = self.get_y()
            fill = (247, 250, 253) if idx % 2 == 0 else (255, 255, 255)
            self.set_fill_color(*fill)
            self.set_draw_color(218, 228, 238)
            self.rect(15, y0, label_w, row_h, style="DF")
            self.rect(15 + label_w, y0, val_w, row_h, style="DF")

            self.set_xy(17, y0 + 1.2)
            self.set_font("DejaVu", "B", 8.5)
            self.set_text_color(32, 54, 78)
            self.multi_cell(label_w - 4, 5.0, k, align="L")

            self.set_xy(15 + label_w + 2, y0 + 1.2)
            self.set_font("DejaVu", "", 8.5)
            self.set_text_color(28, 40, 54)
            self.multi_cell(val_w - 4, 5.0, text_val, align="L")

            self.set_y(y0 + row_h)
        self.ln(2)


def _tr_upper(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


def generate_building_pdf(
    building_info: dict[str, Any],
    exterior_inputs: dict[str, Any],
    interior_inputs: dict[str, Any],
    photo_records: list[dict[str, Any]],
    assessment: dict[str, Any],
    inspector_name: str = "",
    final_notes: str = "",
    inspection_dt: datetime | None = None,
    map_png: bytes | None = None,
    model_3d_png: bytes | None = None,
) -> bytes:
    """Generate a complete, academic-grade Turkish UTF-8 PDF building damage inspection report."""
    dt = inspection_dt or datetime.now()
    date_str = dt.strftime("%d.%m.%Y %H:%M")

    b_code = _clean_text(building_info.get("code"), "Belirtilmedi")
    b_name = _clean_text(building_info.get("name"), "İsimsiz Bina")
    header_title = f"Bina Hasar İnceleme Raporu · {b_code} / {b_name}"

    pdf = BuildingReportPDF(header_title=header_title, report_date_str=date_str)
    pdf.add_page()

    # --- Cover Header Banner ---
    pdf.set_fill_color(22, 44, 70)
    pdf.rect(15, 14, 180, 35, style="F")
    pdf.set_xy(20, 17.0)
    pdf.set_font("DejaVu", "B", 8)
    pdf.set_text_color(154, 217, 218)
    pdf.cell(170, 4.5, "GEBZE TEKNİK ÜNİVERSİTESİ · İNŞAAT MÜHENDİSLİĞİ · CE491", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(20)
    pdf.set_font("DejaVu", "B", 15.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(170, 8.2, "BİNA HASAR İNCELEME RAPORU", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(20)
    pdf.set_font("DejaVu", "", 8.3)
    pdf.set_text_color(218, 232, 245)
    meta_line = f"Bina No: {b_code}  |  Bina Adı: {b_name}  |  Tarih: {date_str}"
    if inspector_name.strip():
        meta_line += f"  |  İnceleyen: {inspector_name.strip()}"
    pdf.multi_cell(170, 4.6, meta_line, align="L")
    pdf.set_y(52.5)

    # --- Academic / Legal Disclaimer Box ---
    y_disc = pdf.get_y()
    pdf.set_fill_color(255, 248, 235)
    pdf.set_draw_color(217, 155, 42)
    pdf.set_font("DejaVu", "", 8)
    disc_lines = pdf.multi_cell(172, 4.4, "ÖNEMLİ UYARI: " + DISCLAIMER_TEXT, dry_run=True, output="LINES")
    disc_h = len(disc_lines) * 4.4 + 4.5
    pdf.rect(15, y_disc, 180, disc_h, style="DF")
    pdf.set_xy(19, y_disc + 2.2)
    pdf.set_text_color(122, 74, 10)
    pdf.multi_cell(172, 4.4, "ÖNEMLİ UYARI: " + DISCLAIMER_TEXT)
    pdf.set_y(y_disc + disc_h + 2)

    # --- Section 1: Building General Info ---
    pdf.section_heading("1", "Bina Genel Bilgileri")
    dims = building_dimensions(building_info.get("floors") or 1, building_info.get("area") or 100)
    lat = float(building_info.get("lat") or 0.0)
    lon = float(building_info.get("lon") or 0.0)
    pdf.kv_table(
        [
            ("Bina Numarası / Saha Kodu", b_code),
            ("Bina Adı", b_name),
            ("İnceleme Tarihi ve Saati", date_str),
            ("İncelemeyi Yapan", _clean_text(inspector_name, "Belirtilmedi")),
            ("Adres / Konum Açıklaması", _clean_text(building_info.get("address"))),
            ("Coğrafi Koordinatlar (Enlem, Boylam)", f"{lat:.6f}°, {lon:.6f}°"),
            ("Taşıyıcı Sistem", _clean_text(building_info.get("system"), "Betonarme")),
            ("Özel Sistem / İzolatör / Endüstriyel Yapı", _fmt_bool(building_info.get("special"))),
            ("Kat Sayısı (Serbest Kat)", _fmt_num(building_info.get("floors"), " kat", digits=0)),
            ("Taban Alanı ve Temsili Boyutlar", f"{_fmt_num(building_info.get('area'), ' m²', digits=1)}  (Temsili: {dims['width_m']:.1f} × {dims['depth_m']:.1f} m, H ≈ {dims['total_height_m']:.1f} m)"),
            ("Yapım Yılı", _clean_text(building_info.get("year"))),
            ("Kullanım Amacı", _clean_text(building_info.get("usage"))),
            ("Değerlendirme Kapsamı (EK-1)", assessment.get("category_label", "—")),
        ]
    )

    # --- Section 2: Map & 3D Model ---
    pdf.section_heading("2", "Konum Haritası ve 3B Temsili Bina Modeli")
    if map_png is None:
        map_png = render_static_map_png(lat, lon, building_label=b_name)
    if model_3d_png is None:
        model_3d_png = render_building_3d_png(
            floors=int(building_info.get("floors") or 1),
            base_area=float(building_info.get("area") or 100.0),
            building_name=b_name,
            damage_grade=assessment.get("display_grade"),
        )

    if pdf.get_y() + 72 > 274:
        pdf.add_page()
    y_vis = pdf.get_y()
    box_w = 88.0
    box_h = 62.0

    # Left box: Map
    pdf.set_draw_color(205, 218, 232)
    pdf.rect(15, y_vis, box_w, box_h)
    pdf.image(io.BytesIO(map_png), x=16, y=y_vis + 1, w=box_w - 2, h=box_h - 8, keep_aspect_ratio=True)
    pdf.set_xy(15, y_vis + box_h - 6.2)
    pdf.set_font("DejaVu", "I", 7.3)
    pdf.set_text_color(72, 92, 114)
    pdf.cell(box_w, 5, f"Harita Konumu ({lat:.5f}, {lon:.5f})", align="C")

    # Right box: 3D Model
    pdf.rect(15 + box_w + 4, y_vis, box_w, box_h)
    pdf.image(io.BytesIO(model_3d_png), x=15 + box_w + 5, y=y_vis + 1, w=box_w - 2, h=box_h - 8, keep_aspect_ratio=True)
    pdf.set_xy(15 + box_w + 4, y_vis + box_h - 6.2)
    pdf.cell(box_w, 5, f"3B Temsili Model ({dims['floors']} Kat · {dims['base_area']:.0f} m²)", align="C")

    pdf.set_y(y_vis + box_h + 4)

    # --- Section 3: Exterior Inspection ---
    pdf.section_heading("3", "Dışarıdan İnceleme Sonuçları")
    ground_list = exterior_inputs.get("ground_deformations") or []
    ground_str = ", ".join(ground_list) if ground_list else "Gözlenmedi / Belirtilmedi"
    drift_val = exterior_inputs.get("drift")
    drift_str = (
        f"{_fmt_num(drift_val, '', digits=4)} (%{drift_val * 100:.2f})"
        if drift_val is not None
        else "Ölçülmedi"
    )
    pdf.kv_table(
        [
            ("Bina tamamen çökmüş mü? (Göçme durumu)", _fmt_bool(exterior_inputs.get("full"))),
            ("Bir veya daha fazla katta göçme var mı?", _fmt_bool(exterior_inputs.get("partial"))),
            ("Kalıcı göreli kat ötelemesi (d/h)", drift_str),
            ("Temel rijit dönmesi (derece)", _fmt_num(exterior_inputs.get("rotation"), "°", digits=2)),
            ("Üniform oturma / kat yüksekliği (h_u/h)", _fmt_num(exterior_inputs.get("settlement"), "", digits=3)),
            ("Üniform oturma bina kullanımını engelliyor mu?", _fmt_bool(exterior_inputs.get("blocked"))),
            ("İç inceleme tehlikeli mi?", _fmt_bool(exterior_inputs.get("unsafe"))),
            ("Eğilme / Şakülden Sapma Durumu", _clean_text(exterior_inputs.get("tilting"))),
            ("Zemin Deformasyonları", ground_str),
            ("Dış Cephe Hasarları", _clean_text(exterior_inputs.get("facade_damage"))),
            ("Dışarıdan Kat İncelemesi Gözlemleri", _clean_text(exterior_inputs.get("floor_exterior_notes"))),
            ("Dış İnceleme Genel Açıklaması", _clean_text(exterior_inputs.get("exterior_notes"))),
            ("Dış İnceleme EK-1 Değerlendirme Sonucu", _clean_text(assessment.get("exterior_result", {}).get("reason"))),
        ]
    )

    # --- Section 4: Interior Inspection ---
    pdf.section_heading("4", "İçeriden İnceleme Sonuçları")
    performed = interior_inputs.get("performed", "Tam")
    int_rows: list[tuple[str, str]] = [
        ("İçeriden İnceleme Durumu", performed),
    ]
    if performed != "Tam":
        int_rows.append(("İnceleme Kısıtı / Yapılamama Nedeni", _clean_text(interior_inputs.get("unable_reason"))))
        int_rows.append(("Kısıt Açıklaması", _clean_text(interior_inputs.get("unable_notes"))))
    if performed != "Yapılamadı":
        int_rows.extend(
            [
                ("Kolon Hasarı", _clean_text(interior_inputs.get("column_damage"))),
                ("Kiriş Hasarı", _clean_text(interior_inputs.get("beam_damage"))),
                ("Perde Duvar Hasarı", _clean_text(interior_inputs.get("shear_wall_damage"))),
                ("Döşeme Hasarı", _clean_text(interior_inputs.get("slab_damage"))),
                ("Merdiven Hasarı", _clean_text(interior_inputs.get("stair_damage"))),
                ("Dolgu Duvar Hasarı", _clean_text(interior_inputs.get("infill_damage"))),
                ("Beton Çatlakları Gözlemi", _clean_text(interior_inputs.get("crack_observation"))),
                ("Beton Ezilmesi / Kabuk Dökülmesi", _clean_text(interior_inputs.get("concrete_crushing"))),
                ("Donatı Hasarı", _clean_text(interior_inputs.get("rebar_damage"))),
                ("En Hasarlı (Kritik) Kat", _clean_text(interior_inputs.get("critical_floor"))),
                ("Tüm Taşıyıcılar ve En Hasarlı Kat Eksiksiz Onayı", _fmt_bool(interior_inputs.get("complete"))),
                ("Taşıyıcı Olmayan Elemanlarda Deprem Hasarı", _fmt_bool(interior_inputs.get("nonstructural"))),
                ("İnşaat Ruhsat Tarihi", _clean_text(interior_inputs.get("permit_date"), "Bilinmiyor")),
                ("4708 Sayılı Yapı Denetimi Kanunu Kapsamı", _fmt_bool(interior_inputs.get("law4708"))),
                ("İç İnceleme Mühendis Notları", _clean_text(interior_inputs.get("interior_notes"))),
            ]
        )
    pdf.kv_table(int_rows)

    # --- Section 5: Photo-based AI Analysis & Manual Overrides ---
    pdf.section_heading("5", f"Fotoğraf Bazlı Yapay Zekâ Hasar Analizi ({len(photo_records)} Fotoğraf)")
    if not photo_records:
        pdf.set_font("DejaVu", "I", 8.8)
        pdf.set_text_color(90, 105, 122)
        pdf.multi_cell(0, 5.5, "Bu inceleme kapsamında analiz edilmiş hasar fotoğrafı yüklenmemiştir.")
        pdf.ln(2)
    else:
        # Compact summary table header
        cols = [
            ("#", 9),
            ("Fotoğraf", 38),
            ("Kat / Eleman", 32),
            ("Model", 17),
            ("Nihai", 19),
            ("Düzeltme", 20),
            ("YOLO / Genişlik", 45),
        ]
        if pdf.get_y() + 18 > 274:
            pdf.add_page()
        y_hdr = pdf.get_y()
        pdf.set_fill_color(24, 52, 82)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("DejaVu", "B", 7.6)
        x = 15.0
        for title_c, w_c in cols:
            pdf.set_xy(x, y_hdr)
            pdf.cell(w_c, 6.5, title_c, border=1, align="C", fill=True)
            x += w_c
        pdf.set_y(y_hdr + 6.5)

        for idx, rec in enumerate(photo_records, 1):
            m_grade = _clean_text(rec.get("model_grade"), "Sıva")
            f_grade = _clean_text(rec.get("final_grade"), "Sıva")
            override_txt = "Manuel" if rec.get("manual_override") else "Model"
            elem_txt = f"Kat {rec.get('floor') or '-'} / {rec.get('element_type') or '-'} ({rec.get('element_code') or '-'})"
            extra_parts = []
            if rec.get("priority_finding"):
                extra_parts.append(str(rec["priority_finding"]))
            if rec.get("used_mm") is not None:
                extra_parts.append(f"{float(rec['used_mm']):.2f} mm")
            extra_txt = ", ".join(extra_parts) or "—"

            vals = [str(idx), _clean_text(rec.get("filename")), elem_txt, m_grade, f_grade, override_txt, extra_txt]
            pdf.set_font("DejaVu", "", 7.3)
            max_lines = 1
            for val_c, (_, w_c) in zip(vals, cols):
                lines = pdf.multi_cell(w_c - 2, 4.2, val_c, dry_run=True, output="LINES")
                max_lines = max(max_lines, len(lines))
            rh = max_lines * 4.2 + 2.0
            if pdf.get_y() + rh > 274:
                pdf.add_page()
            y_r = pdf.get_y()
            fill = (247, 250, 253) if idx % 2 == 0 else (255, 255, 255)
            pdf.set_fill_color(*fill)
            pdf.set_draw_color(215, 226, 236)
            x = 15.0
            for val_c, (_, w_c) in zip(vals, cols):
                pdf.rect(x, y_r, w_c, rh, style="DF")
                pdf.set_xy(x + 1, y_r + 1.0)
                pdf.set_text_color(28, 42, 58)
                pdf.multi_cell(w_c - 2, 4.2, val_c)
                x += w_c
            pdf.set_y(y_r + rh)
        pdf.ln(3)

        # Individual photo detail cards
        for idx, rec in enumerate(photo_records, 1):
            card_h = 60.0
            if pdf.get_y() + card_h > 274:
                pdf.add_page()
            y_c = pdf.get_y()
            pdf.set_fill_color(250, 252, 255)
            pdf.set_draw_color(202, 216, 230)
            pdf.rect(15, y_c, 180, card_h, style="DF")

            # Left thumbnail box (56 x 52 mm)
            raw_bytes = rec.get("image_bytes")
            if raw_bytes:
                try:
                    jpeg_b, iw, ih = _prepare_jpeg_bytes(raw_bytes, max_px=720)
                    max_w, max_h = 54.0, 52.0
                    scale = min(max_w / max(iw, 1), max_h / max(ih, 1))
                    dw, dh = iw * scale, ih * scale
                    px = 18.0 + (max_w - dw) / 2.0
                    py = y_c + 4.0 + (max_h - dh) / 2.0
                    pdf.image(io.BytesIO(jpeg_b), x=px, y=py, w=dw, h=dh)
                except Exception:
                    pdf.set_xy(18, y_c + 24)
                    pdf.set_font("DejaVu", "I", 7.5)
                    pdf.cell(54, 5, "Görsel yüklenemedi", align="C")

            # Right details column
            rx = 76.0
            rw = 116.0
            pdf.set_xy(rx, y_c + 3.5)
            pdf.set_font("DejaVu", "B", 9.0)
            pdf.set_text_color(22, 44, 70)
            fname = _clean_text(rec.get("filename"))
            pdf.cell(rw, 5.2, f"Fotoğraf {idx}: {fname[:48]}", new_x="LEFT", new_y="NEXT")

            m_grade = _clean_text(rec.get("model_grade"), "Sıva çatlağı olasılığı")
            f_grade = _clean_text(rec.get("final_grade"), "Sıva / Kapsam Dışı")
            rgb = GRADE_RGB.get(f_grade, (70, 92, 114))
            pdf.set_x(rx)
            pdf.set_font("DejaVu", "B", 8.2)
            pdf.set_text_color(*rgb)
            badge_txt = f"Nihai Sınıf: {f_grade}   |   Model Tahmini: {m_grade}"
            if rec.get("manual_override"):
                badge_txt += "   [MANUEL DÜZELTME]"
            pdf.cell(rw, 5.0, badge_txt, new_x="LEFT", new_y="NEXT")

            pdf.set_font("DejaVu", "", 7.6)
            pdf.set_text_color(45, 62, 80)
            details = [
                f"Konum / Eleman: Kat {_clean_text(rec.get('floor'))} · {_clean_text(rec.get('element_type'))} ({_clean_text(rec.get('element_code'))}) · Bina Hesabına Dahil: {'Evet' if rec.get('include_in_building') else 'Hayır'}",
                f"Karar Kaynağı: {_clean_text(rec.get('source'))} | Çatlak: {_clean_text(rec.get('crack_analysis'))}",
            ]
            if rec.get("priority_finding"):
                score_pct = f" (%{100 * float(rec.get('priority_score') or 0):.1f})" if rec.get("priority_score") is not None else ""
                details.append(f"Öncelikli YOLO Bulgusu: {rec['priority_finding']}{score_pct}")
            if rec.get("used_mm") is not None:
                details.append(f"Kullanılan Çatlak Genişliği: {float(rec['used_mm']):.3f} mm")
            if rec.get("reason"):
                details.append(f"Model Gerekçesi: {str(rec['reason'])[:210]}")
            if rec.get("user_note"):
                details.append(f"Mühendis Açıklaması: {str(rec['user_note'])[:210]}")

            pdf.set_x(rx)
            pdf.multi_cell(rw, 4.1, "\n".join(details))
            pdf.set_y(y_c + card_h + 3)

    # --- Section 6: Overall Building Damage Assessment & Conclusion ---
    pdf.section_heading("6", "Genel Bina Hasar Değerlendirmesi ve Sonuç")
    grade_display = assessment.get("display_grade") or "Sınıf Atanmadı"
    basis = assessment.get("grade_basis", "")
    reason = assessment.get("display_reason", "—")
    accent = GRADE_RGB.get(grade_display, (36, 99, 160))

    if pdf.get_y() + 34 > 274:
        pdf.add_page()
    y_res = pdf.get_y()
    pdf.set_font("DejaVu", "", 8.4)
    reason_lines = pdf.multi_cell(170, 4.6, reason, dry_run=True, output="LINES")
    res_h = 16.0 + len(reason_lines) * 4.6 + 4.0
    pdf.set_fill_color(248, 251, 255)
    pdf.set_draw_color(*accent)
    pdf.rect(15, y_res, 180, res_h, style="DF")
    pdf.set_fill_color(*accent)
    pdf.rect(15, y_res, 3.2, res_h, style="F")

    pdf.set_xy(21, y_res + 2.5)
    pdf.set_font("DejaVu", "B", 8.0)
    pdf.set_text_color(80, 98, 118)
    pdf.cell(0, 4.5, _tr_upper(basis), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(21)
    pdf.set_font("DejaVu", "B", 14.0)
    pdf.set_text_color(*accent)
    pdf.cell(0, 7.5, f"Genel Hasar Değerlendirmesi: {grade_display}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(21)
    pdf.set_font("DejaVu", "", 8.4)
    pdf.set_text_color(35, 50, 68)
    pdf.multi_cell(170, 4.6, reason, align="L")
    pdf.set_y(y_res + res_h + 4)

    # Optional Element Grade Distribution Chart
    chart_png = _render_grade_chart_png(assessment.get("grade_counts") or {})
    if chart_png:
        chart_w = 156.0
        chart_h = chart_w * (2.3 / 6.0)
        if pdf.get_y() + chart_h + 6 > 274:
            pdf.add_page()
        y_ch = pdf.get_y()
        pdf.image(io.BytesIO(chart_png), x=27, y=y_ch, w=chart_w, h=chart_h)
        pdf.set_y(y_ch + chart_h + 5)

    # Warnings & notes
    warnings = assessment.get("warnings") or []
    if warnings:
        if pdf.get_y() + 20 > 274:
            pdf.add_page()
        pdf.set_font("DejaVu", "B", 9.0)
        pdf.set_text_color(155, 55, 22)
        pdf.cell(0, 5.5, "Dikkat Edilmesi Gereken Bulgular ve Uyarılar:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("DejaVu", "", 8.2)
        pdf.set_text_color(45, 58, 74)
        for w in warnings:
            pdf.multi_cell(176, 4.5, f"• {w}")
        pdf.ln(2)

    if final_notes.strip():
        if pdf.get_y() + 20 > 274:
            pdf.add_page()
        pdf.set_font("DejaVu", "B", 9.0)
        pdf.set_text_color(22, 44, 70)
        pdf.cell(0, 5.5, "Mühendis Genel Sonuç ve Değerlendirme Notları:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("DejaVu", "", 8.4)
        pdf.set_text_color(30, 42, 56)
        pdf.multi_cell(178, 4.8, final_notes.strip())
        pdf.ln(3)

    # Final signature & timestamp box
    if pdf.get_y() + 22 > 274:
        pdf.add_page()
    pdf.ln(2)
    y_sig = pdf.get_y()
    pdf.set_draw_color(198, 212, 226)
    pdf.rect(15, y_sig, 180, 18)
    pdf.set_xy(19, y_sig + 3)
    pdf.set_font("DejaVu", "B", 8.2)
    pdf.set_text_color(35, 52, 72)
    pdf.cell(85, 5, f"İncelemeyi Yapan: {_clean_text(inspector_name, '____________________________')}")
    pdf.cell(0, 5, f"Rapor Tarihi: {date_str}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(19)
    pdf.set_font("DejaVu", "I", 7.4)
    pdf.set_text_color(95, 112, 130)
    pdf.cell(0, 6, "Kaynak: EK-1 (§2.2.1–2.2.2.1, Şekil 2.8) ve CE491 Model 6.2 Yapay Zekâ Çıkarım Motoru.")

    return bytes(pdf.output())
