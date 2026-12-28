"""CE491 printable report. All grades and counts come from the existing assessment."""

from __future__ import annotations
import io
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib
from PIL import Image, ImageOps
from assessment_engine import DISCLAIMER_TEXT, extract_structural_element_rows
from building_rules import GRADES
from model_support import percent
from building_3d import building_dimensions, render_building_3d_png
from map_component import render_static_map_png
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF

N = "#102A43"
G = "#506276"
L = "#D4DFE7"
P = "#F3F6FA"
W = "#FFFFFF"
T = "#08756F"
TEAM = "Tuğrul Kanlıdere   ·   Mert Akıncı   ·   Ömer Hamza Araz"
R = "#AD2038"
colors = dict(zip("OABCD", ["#137457", "#2365B2", "#FFCF53", "#CC531A", R]))

# Use the fonts shipped with matplotlib on Streamlit Cloud.
fonts = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
for key, file in [("r", "DejaVuSans.ttf"), ("b", "DejaVuSans-Bold.ttf")]:
    fm.registerFont(TTFont(key, str(fonts / file)))


def clean(value, default="—"):
    return " ".join(str(value).split()) or default if value is not None else default


def num(value, digits=2):
    return "—" if value is None else f"{value:.{digits}f}".replace(".", ",")


def support_label(record):
    grade = record.get("model_grade")
    if grade not in GRADES:
        return "Destek —"
    return f"{grade} desteği {percent((record.get('support_index') or {}).get('value'))}"


def yn(value):
    return "Bilinmiyor" if value is None else ("Evet" if value else "Hayır")


def floor_text(value):
    s = clean(value)
    if s.isdigit():
        return s + ". Kat"
    return s + " Kat" if s in ("Zemin", "Bodrum") else s


def fit(s, w, font="r", size=10):
    if fm.stringWidth(s, font, size) <= w:
        return s
    lo, hi = 0, len(s)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if fm.stringWidth(s[:mid] + "…", font, size) <= w:
            lo = mid
        else:
            hi = mid - 1
    return s[:lo] + "…"


def wrapped(s, w, font, size):
    for line in simpleSplit(s, font, size, w):
        while fm.stringWidth(line, font, size) > w:
            n = max(1, len(fit(line, w, font, size)) - 1)
            yield line[:n]
            line = line[n:]
        yield line


def width_text(r):
    if r.get("used_mm") is not None:
        return num(r["used_mm"], 3) + " mm"
    return {"Atlandı": "Atlandı", "Piksel": "Ölçek yok", "ArUco": "Doğrulanmadı"}.get(
        r.get("crack_analysis"), "Ölçülmedi"
    )


def photo_reader(data):
    with Image.open(io.BytesIO(data)) as photo:
        photo.thumbnail((850, 850))
        pic = ImageOps.exif_transpose(photo).convert("RGB")
        buf = io.BytesIO()
        pic.save(buf, "JPEG", quality=88)
        return ImageReader(buf)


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
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=(595, 842))
    b = building_info
    name = clean(b.get("name"), "İsimsiz bina")
    code = clean(b.get("code"))
    address = clean(b.get("address"), "Adres belirtilmedi")
    date_str = (inspection_dt or datetime.now()).strftime("%d.%m.%Y   %H:%M")
    c.setTitle(name + " | Bina Hasar İnceleme Raporu")
    c.setAuthor(clean(inspector_name, "GTÜ • CE491"))
    page = 0
    photos = list(enumerate(photo_records, 1))
    elements = assessment["aggregated_elements"]
    counts = assessment["grade_counts"]
    grade = assessment.get("display_grade")
    ek = assessment["ek1_result"]
    severity = {
        "Hasarsız": "O",
        "Az hasarlı": "A",
        "Orta hasarlı": "C",
        "Ağır hasarlı": "D",
        "Acil yıktırılacak": "D",
        "Yıkık": "D",
    }
    accent = colors.get(severity.get(grade), N)
    # Link photos to the actual counted elements. Repeated views never inflate totals.
    keys = {
        (e["floor"], e["element_code"].casefold(), e["element_type"]): e
        for e in elements
    }
    used = []
    excluded = []
    representatives = {}
    for i, r in photos:
        key = (
            clean(r.get("floor")),
            clean(r.get("element_code"), f"E{i:02d}").casefold(),
            r.get("element_type"),
        )
        if key in keys and extract_structural_element_rows([r]):
            used.append((i, r))
            if r["final_grade"] == keys[key]["confirmed_grade"]:
                representatives.setdefault(key, (i, r))
        else:
            excluded.append((i, r))
    highlights = sorted(
        representatives.values(),
        key=lambda pair: GRADES.index(pair[1]["final_grade"]),
        reverse=True,
    )[:2]

    def rect(x, y, w, h, col=P):
        c.setFillColor(HexColor(col))
        c.rect(x, 842 - y - h, w, h, fill=1, stroke=0)

    def frame(x, y, w, h, color=L):
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(0.7)
        c.rect(x, 842 - y - h, w, h, fill=0, stroke=1)

    def line(y, x=40, w=515):
        rect(x, y, w, 0.65, L)

    def t(x, y, s, z=10, f="r", col=N, right=False, w=None):
        s = clean(s)
        limit = w or (x - 40 if right else 555 - x)
        z = max(min(z, 8), min(z, z * limit / max(1, fm.stringWidth(s, f, z))))
        s = fit(s, limit, f, z)
        c.setFillColor(HexColor(col))
        c.setFont(f, z)
        if right:
            x -= fm.stringWidth(s, f, z)
        c.drawString(x, 842 - y, s)

    def p(x, y, s, w=515, z=10, lh=14, col=G, f="r", maxlines=3):
        lines = list(wrapped(s, w, f, z))
        if len(lines) > maxlines:
            lines = lines[:maxlines]
            lines[-1] = fit(lines[-1], w - 12, f, z) + "…"
        for l in lines:
            t(x, y, l, z, f, col, w=w)
            y += lh
        return y

    def img(data, x, y, w, h, photo=False):
        try:
            reader = photo_reader(data) if photo else ImageReader(io.BytesIO(data))
            c.drawImage(
                reader, x, 842 - y - h, w, h, preserveAspectRatio=True, anchor="c"
            )
        except (ValueError, OSError, TypeError, Image.DecompressionBombError):
            t(x + 8, y + h / 2, "Görsel yok", 9, "r", G, w=w - 16)

    def badge(x, y, g):
        rect(x, y, 27, 23, colors[g])
        t(x + 8.5, y + 16, g, 13, "b", N if g == "B" else W)

    def top(title):
        nonlocal page
        if page:
            c.showPage()
        page += 1
        rect(40, 21, 34, 31, N)
        rect(40, 21, 34, 3, T)
        t(44, 42, "GTÜ", 11, "b", W)
        t(83, 33, "GEBZE TEKNİK ÜNİVERSİTESİ", 9, "b")
        t(83, 47, "İnşaat Mühendisliği Bölümü / CE491 Bitirme Projesi", 8, "r", G)
        t(555, 33, "BİNA HASAR İNCELEME RAPORU", 9, "b", T, True)
        t(555, 47, fit(code, 100, "r", 8.5) + "    /    " + date_str, 8.5, "r", G, True)
        rect(40, 61, 515, 2, N)
        line(792)
        t(40, 813, "CE491   /   " + TEAM, 8.4, "b", N, w=300)
        t(494, 813, "Akademik ön değerlendirme", 7.7, "r", G, True, 148)
        t(526, 813, f"{page:02d}  /", 9, "b", N, True)
        c.doForm("pages")
        c.bookmarkPage(str(page))
        c.addOutlineEntry(title, str(page))
        t(40, 94, title, 22 if page == 1 else 17, "b")
        if page > 1:
            line(102)

    def h(y, s):
        t(40, y, s.replace("i", "İ").upper(), 10, "b")
        line(y + 5)

    def row(x, y, w, l, r):
        rect(x, y - 14, 109, 21, P)
        t(x + 6, y, l, 8.6, "b", G, w=98)
        t(x + 115, y, clean(r), 9, "b", N, w=w - 120)
        line(y + 7, x, w)

    def location(r):
        return (
            clean(r.get("element_code"))
            + "  /  "
            + floor_text(r.get("floor"))
            + " · "
            + clean(r.get("element_type"))
        )

    def finding(r):
        return clean(r.get("priority_finding"), "Görsel sınıf tahmini")

    top(name)
    t(40, 115, address + "    /    " + code, 10.5, "r", G)
    rect(40, 127, 515, 91)
    frame(40, 127, 515, 91)
    rect(40, 127, 4, 91, accent)
    t(54, 144, "BİNA ÖN DEĞERLENDİRMESİ", 8.5, "b", G)
    frame(405, 139, 138, 21, accent)
    t(536, 153, "EK-1 KURAL SONUCU" if ek.get("grade") else "EK-1 TAMAMLANMADI",
      8.6, "b", accent, True, 124)
    t(54, 170, grade or assessment.get("pending_label", "Değerlendirme bekleniyor"), 21, "b", accent, w=340)
    reason = clean(ek.get("reason"))
    if not ek.get("grade") and grade and assessment.get("preliminary_reasons"):
        reason += " " + assessment["preliminary_reasons"][0]
    p(54, 185, reason, 488, 9, 12, N, maxlines=3)
    rect(40, 225, 515, 40)
    rect(40, 225, 3, 40, T)
    p(50, 237, DISCLAIMER_TEXT, 495, 8.4, 11, G)
    h(284, "Yapı bilgileri")
    floors = b["floors"]
    area = b["area"]
    for x, pairs in [
        (
            40,
            [
                ("Taşıyıcı sistem", b.get("system")),
                (
                    "Kat / taban alanı",
                    f"{floors} kat / " + num(area).rstrip("0").rstrip(",") + " m²",
                ),
                ("Yapım yılı", b.get("year")),
            ],
        ),
        (
            310,
            [
                ("Kullanım amacı", b.get("usage")),
                ("Kapsam", assessment["category_label"]),
                ("İnceleyen", inspector_name),
            ],
        ),
    ]:
        for j, (a, v) in enumerate(pairs):
            row(x, 307 + j * 21, 245, a, v)
    h(378, "Hasar dağılımı")
    t(555, 378, f"{len(photos)} fotoğraf   /   {len(excluded)} hariç", 9, "r", G, True)
    rect(40, 390, 515, 76)
    frame(40, 390, 515, 76)
    t(51, 406, f"Hesaba katılan {len(elements)} taşıyıcı eleman", 9.5, "b")
    x = 51
    for j, g in enumerate(GRADES):
        bx = 65 + 99 * j
        badge(bx, 435, g)
        t(bx + 34, 452, str(counts[g]), 14, "b")
        if counts[g]:
            w = 493 * counts[g] / len(elements)
            rect(x, 414, w, 11, colors[g])
            x += w
    h(490, "Öne çıkan kritik bulgular")
    if not highlights:
        p(40, 534, "Bina hesabına dahil edilen eleman fotoğrafı bulunmuyor.")
    for x, (i, r) in zip([40, 305], highlights):
        rect(x, 505, 250, 200)
        img(r.get("image_bytes"), x, 505, 250, 200, True)
        frame(x, 505, 250, 268)
        badge(x + 215, 513, r["final_grade"])
        t(x + 8, 722, location(r), 10, "b", w=234)
        t(x + 8, 739, finding(r), 9.3, "r", G, w=141)
        t(x + 242, 739, support_label(r), 9, "b", T, True, 91)
        t(x + 8, 760, f"Fotoğraf {i:02}"
          + ("  /  Saha doğrulaması gerekli" if r.get("control_required") else ""),
          8.8, "b", R if r.get("control_required") else G, w=234)
    top("Konum ve dış inceleme")
    t(40, 119, name + "   /   " + address, 10, "r", G)
    for x, label in [(40, "BİNA KONUMU"), (305, "TEMSİLİ BİNA MODELİ")]:
        frame(x, 135, 250, 308)
        t(x + 8, 154, label, 9.5, "b")
    lat, lon = b.get("lat"), b.get("lon")
    has_coords = lat is not None and lon is not None
    if map_png is None and has_coords:
        map_png = render_static_map_png(lat, lon, building_label=name)
    if model_3d_png is None:
        model_3d_png = render_building_3d_png(
            floors, area, building_name=name, damage_grade=grade
        )
    for x, data in [(40, map_png), (305, model_3d_png)]:
        rect(x + 6, 163, 238, 190)
        if data:
            img(data, x + 6, 163, 238, 190)
        else:
            t(x + 12, 254, "Görsel yok")
    if has_coords:
        url = f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lon:.6f}"
        d = Drawing(67, 67)
        d.add(QrCodeWidget(url, barWidth=67, barHeight=67, barBorder=4))
        renderPDF.draw(d, c, 43, 412)
        c.linkURL(url, (40, 412, 289, 481))
        t(114, 382, "Haritada aç", 10, "b")
        t(114, 400, num(lat, 6) + "°  ·  " + num(lon, 6) + "°", 9.4, "r", G)
        t(114, 416, "QR kodunu tarayın veya tıklayın.", 8.5, "r", G)
    else:
        t(48, 388, "Koordinat belirtilmedi.")
    dims = building_dimensions(floors, area)
    t(
        313,
        382,
        "Yaklaşık yükseklik   /   " + num(dims["total_height_m"], 1) + " m",
        10,
        "b",
    )
    p(
        313,
        400,
        num(dims["width_m"], 1)
        + " × "
        + num(dims["depth_m"], 1)
        + " m boyutları taban alanından türetilmiştir. Görsel temsili bir modeldir.",
        234,
        9.3,
    )
    h(467, "Dış inceleme kayıtları")
    rect(40, 480, 515, 24, N)
    t(50, 496, "İNCELEME KRİTERİ", 9, "b", W)
    t(408, 496, "ÖLÇÜM / KAYIT", 9, "b", W)
    e = exterior_inputs
    drift = e.get("drift")
    for j, (a, v) in enumerate(
        [
            ("Binanın tamamında göçme", yn(e.get("full"))),
            ("Bir veya birden fazla katta göçme", yn(e.get("partial"))),
            (
                "Kalıcı göreli kat ötelemesi (d/h)",
                (
                    num(drift, 4).rstrip("0").rstrip(",")
                    + "  (%"
                    + num(drift * 100)
                    + ")"
                    if drift is not None
                    else "Ölçülmedi"
                ),
            ),
            (
                "Temel rijit dönmesi",
                (
                    num(e.get("rotation")) + "°"
                    if e.get("rotation") is not None
                    else "Ölçülmedi"
                ),
            ),
            ("Üniform oturma / kat yüksekliği", num(e.get("settlement"), 3)),
            ("Üniform oturma bina kullanımını engelliyor mu?", yn(e.get("blocked"))),
            ("İç inceleme tehlikeli mi?", yn(e.get("unsafe"))),
        ]
    ):
        y = 504 + 27 * j
        if j % 2:
            rect(40, y, 515, 27)
        t(50, y + 18, a, 9.5, w=350)
        t(408, y + 18, v, 9.5, "b", w=140)
        line(y + 27)
    rect(40, 708, 515, 66)
    frame(40, 708, 515, 66)
    rect(40, 708, 3, 66, T)
    t(54, 728, "DIŞ İNCELEME SONUCU", 9, "b", T)
    p(
        54,
        746,
        clean(assessment["exterior_result"].get("reason")),
        482,
        9.5,
        13,
        maxlines=2,
    )

    for start in range(0, len(used), 4):
        top("Taşıyıcı eleman fotoğrafları")
        t(
            40,
            118,
            f"{len(used)} fotoğraf   /   {len(elements)} ayrı eleman    •    Tekrarlanan görüntüler aynı eleman altında sayılır.",
            9.5,
            "r",
            G,
        )
        for j, (i, r) in enumerate(used[start : start + 4]):
            x = 40 + j % 2 * 265
            y = 140 + j // 2 * 320
            rect(x, y, 250, 195)
            img(r.get("image_bytes"), x, y, 250, 195, True)
            frame(x, y, 250, 310)
            rect(x + 7, y + 8, 78, 18, N)
            t(x + 13, y + 20, f"FOTOĞRAF {i:02}", 8, "b", W, w=68)
            badge(x + 216, y + 8, r["final_grade"])
            t(x + 8, y + 212, clean(r.get("element_code")) + " / "
              + clean(r.get("element_type")), 10.5, "b", w=148)
            t(x + 242, y + 212, floor_text(r.get("floor")), 9, "b", T, True, 82)
            line(y + 219, x + 8, 234)
            for k, (label, value) in enumerate([
                ("Hasar tanımı", finding(r)),
                ("Model desteği", support_label(r).replace(" desteği ", " · ")),
                ("Çatlak genişliği", width_text(r)),
            ]):
                baseline = y + 234 + k * 16
                t(x + 8, baseline, label, 9, "r", G, w=82)
                t(x + 94, baseline, value, 9, "b", w=148)
            flags = []
            if r.get("control_required"):
                flags.append("Saha doğrulaması gerekli")
            if r.get("manual_override"):
                flags.append("Manuel düzeltme")
            if flags:
                rect(x + 8, y + 279, 234, 22)
                rect(x + 8, y + 279, 3, 22, R)
                t(x + 15, y + 294, "  ·  ".join(flags), 8.7, "b", R, w=225)

    top("Teknik ek ve saha kontrolü")
    y = 121

    def reserve(height):
        nonlocal y
        if y + height > 775:
            top("Teknik ek   /   Devam")
            y = 124

    def heading(s):
        nonlocal y
        reserve(56)
        h(y, s)
        y += 23

    def paragraph(s, bold=False):
        nonlocal y
        font = "b" if bold else "r"
        for l in wrapped(clean(s), 513, font, 9.6):
            reserve(14)
            t(40, y, l, 9.6, font, N if bold else G)
            y += 14
        y += 6

    def table_header():
        nonlocal y
        rect(40, y - 12, 515, 22, N)
        for x, l, w in zip(
            xs,
            ["Kayıt", "Model", "Son sınıf", "YOLO bulgusu", "YOLO skoru", "Genişlik"],
            widths,
        ):
            t(x + 3, y + 2, l, 8.4, "b", W, w=w - 5)
        y += 26

    xs = [40, 112, 168, 238, 376, 437]
    widths = [72, 56, 70, 138, 61, 118]
    if photos:
        paragraph(
            "Destek, otomatik sınıf için görsel üyelerin sınıf paylarını veya oylarını, varsa uyumlu YOLO bulgusunu ve A ile B için çatlak sinyallerini birleştiren deneysel bir göstergedir. Manuel düzeltmelerden etkilenmez. Tablodaki skor YOLO bulgusuna aittir. Bu değerler doğruluk olasılığı göstermez."
        )
        if any("original_value" in (r.get("support_index") or {}) for _, r in photos):
            paragraph("İlk destek %60 altında kaldığında uygun YOLO bölgesi ayrıca incelenir. "
                      "Tam fotoğraf ve bölge görsel ağırlığı eşit paylaşır. Otomatik sınıf korunur.")
        y += 10
        reserve(86)
        heading("Fotoğraf bazında karar kayıtları")
        table_header()
        for i, r in photos:
            initial = (r.get("support_index") or {}).get("original_value")
            if y + 36 > 775:
                reserve(36)
                table_header()
            score = r.get("priority_score")
            fields = [
                f"{i:02}  " + clean(r.get("element_code")),
                (
                    clean(r.get("model_grade"))
                    if r.get("model_grade") in GRADES
                    else "Hariç"
                ),
                r["final_grade"] if r.get("final_grade") in GRADES else "Kapsam dışı",
                clean(r.get("priority_finding"), "—"),
                "%" + num(100 * score, 1) if score is not None else "—",
                width_text(r),
            ]
            if i % 2 == 0:
                rect(40, y - 13, 515, 32)
            if fields[2] in GRADES:
                rect(xs[2] + 3, y - 10, 16, 13, colors[fields[2]])
            for j, (x, l, w) in enumerate(zip(xs, fields, widths)):
                t(
                    x + (7 if j == 2 and l in GRADES else 3),
                    y,
                    l,
                    8.7,
                    "b" if j in (0, 2) else "r",
                    W if j == 2 and l in GRADES and l != "B" else N,
                    w=w - 5,
                )
            t(
                43,
                y + 13,
                support_label(r)
                + (f" (ilk {percent(initial)}, bölge dahil)" if initial is not None else "")
                + "   /   " + clean(r.get("source"))
                + "   /   "
                + location(r)
                + ("   /   Manuel düzeltme" if r.get("manual_override") else ""),
                8,
                "r",
                G,
            )
            line(y + 19)
            y += 34
        y += 8
    for i, r in excluded:
        reserve(131)
        rect(40, y - 8, 515, 118)
        img(r.get("image_bytes"), 49, y, 106, 102, True)
        t(169, y + 13, f"Fotoğraf {i:02}   /   " + location(r), 11, "b", w=373)
        t(169, y + 36, "Bina hesabına dahil edilmedi", 10, "b")
        t(
            169,
            y + 57,
            "Model   "
            + clean(r.get("model_grade"))
            + "     /     Son sınıf   "
            + clean(r.get("final_grade")),
            9,
            "r",
            G,
            w=368,
        )
        if r.get("manual_override"):
            t(169, y + 82, "Manuel düzeltme", 9, "b", G)
        y += 139
    heading("Doğrulama ve inceleme notları")
    paragraph(assessment.get("grade_basis"), True)
    paragraph(assessment.get("display_reason"))
    if interior_inputs.get("critical_floor"):
        paragraph(
            "Kritik kat  /  "
            + floor_text(interior_inputs["critical_floor"])
            + "    •    Eksiksiz inceleme onayı  /  "
            + yn(interior_inputs.get("complete"))
        )
        if "nonstructural" in interior_inputs:
            paragraph(
                "Taşıyıcı olmayan elemanlarda deprem hasarı  /  "
                + yn(interior_inputs["nonstructural"])
            )
    if interior_inputs.get("permit_date") is not None or interior_inputs.get("law4708") is not None:
        paragraph(
            "Ruhsat tarihi  /  "
            + clean(interior_inputs.get("permit_date"))
            + "    •    4708 kapsamı  /  "
            + yn(interior_inputs.get("law4708"))
        )
    for warning in assessment.get("warnings", []):
        paragraph("•  " + warning)
    for i, r in photos:
        if clean(r.get("user_note"), ""):
            paragraph(f"Fotoğraf {i:02}   /   " + r["user_note"])
    if final_notes.strip():
        y += 9
        heading("Mühendis değerlendirmesi")
        paragraph(final_notes)
    reserve(75)
    y = max(y + 8, 687)
    line(y)
    t(40, y + 24, clean(inspector_name, "Belirtilmedi"), 10, "b", w=315)
    t(40, y + 41, "İnceleyen    /    " + date_str, 9, "r", G)
    line(y + 31, 385, 170)
    t(385, y + 46, "İmza", 9, "r", G)
    t(
        40,
        y + 68,
        "Kaynak   /   EK-1 (22.12.2026) §2.2.1–2.2.2.1    •    CE491 Model 6.2    /    " + code,
        8.5,
        "r",
        G,
    )
    c.showPage()
    c.beginForm("pages")
    t(555, 813, f"{page:02d}", 9, "b", N, True)
    c.endForm()
    c.save()
    return buf.getvalue()
