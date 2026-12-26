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

N = "#142D46"
G = "#506276"
L = "#D4DFE7"
P = "#F0F4F7"
W = "#FFFFFF"
R = "#A82035"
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

    def rect(x, y, w, h, col=P, rad=0):
        c.setFillColor(HexColor(col))
        c.roundRect(x, 842 - y - h, w, h, rad, fill=1, stroke=0)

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
        rect(x, y, 27, 23, colors[g], 5)
        t(x + 8.5, y + 16, g, 13, "b", N if g == "B" else W)

    def top(title):
        nonlocal page
        if page:
            c.showPage()
        page += 1
        rect(0, 0, 595, 5, N)
        t(40, 36, "GTÜ", 16, "b")
        rect(85, 21, 1, 19, L)
        t(94, 28, "GEBZE TEKNİK ÜNİVERSİTESİ", 8, "b")
        t(94, 40, "İnşaat Mühendisliği Bölümü   /   CE491", 8, "r", G)
        t(555, 29, "BİNA HASAR İNCELEME RAPORU", 9, "b", N, True)
        t(555, 41, fit(code, 100, "r", 8.5) + "    /    " + date_str, 8.5, "r", G, True)
        line(54)
        line(792)
        t(40, 813, "CE491    /    MODEL 6.2", 8, "b")
        t(164, 813, "Akademik ön değerlendirme", 8.5, "r", G)
        t(526, 813, f"{page:02d}  /", 9, "b", N, True)
        c.doForm("pages")
        c.bookmarkPage(str(page))
        c.addOutlineEntry(title, str(page))
        t(40, 94, title, 24, "b")

    def h(y, s):
        t(40, y, s, 14, "b")

    def row(x, y, w, l, r):
        lw = min(w * 0.58, fm.stringWidth(l, "r", 9.2) + 2)
        t(x, y, l, 9.2, "r", G, w=lw)
        t(x + w, y, clean(r), 9.5, "b", N, True, w=w - lw - 7)
        line(y + 8, x, w)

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
    rect(40, 133, 515, 101, "#FBF1F2" if accent == R else P, 8)
    rect(40, 141, 4, 85, accent)
    t(56, 155, "BİNA ÖN DEĞERLENDİRMESİ", 9, "b", accent)
    t(
        538,
        155,
        "EK-1 KURAL SONUCU" if ek.get("grade") else "EK-1 TAMAMLANMADI",
        9,
        "b",
        accent,
        True,
    )
    t(55, 187, grade or "Değerlendirme bekleniyor", 24, "b", accent)
    reason = clean(ek.get("reason"))
    if not ek.get("grade") and grade and assessment.get("preliminary_reasons"):
        reason += " " + assessment["preliminary_reasons"][0]
    p(56, 207, reason, 482, 9.1, 13, N, maxlines=2)
    p(40, 252, DISCLAIMER_TEXT, 515, 8.9, 12, G, "b")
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
            row(x, 302 + j * 25, 245, a, v)
    h(397, f"Hesaba katılan {len(elements)} taşıyıcı eleman")
    t(555, 397, f"{len(photos)} fotoğraf   /   {len(excluded)} hariç", 9, "r", G, True)
    x = 40
    for j, g in enumerate(GRADES):
        badge(40 + 105 * j, 417, g)
        t(76 + 105 * j, 435, str(counts[g]), 16, "b")
        if counts[g]:
            w = 515 * counts[g] / len(elements)
            rect(x, 454, max(0.2, w - 1), 8, colors[g])
            x += w
    h(501, "Öne çıkan bulgular")
    if not highlights:
        p(40, 534, "Bina hesabına dahil edilen eleman fotoğrafı bulunmuyor.")
    for x, (i, r) in zip([40, 305], highlights):
        rect(x, 517, 250, 186, P, 6)
        img(r.get("image_bytes"), x, 517, 250, 186, True)
        badge(x + 212, 528, r["final_grade"])
        t(x, 723, location(r), 10.5, "b", w=250)
        t(x, 740, finding(r), 9.6, "r", G, w=142)
        t(x + 250, 740, support_label(r), 9, "b", N, True, 104)
        t(
            x,
            763,
            f"Fotoğraf {i}"
            + ("  /  Saha doğrulaması gerekli" if r.get("control_required") else ""),
            9,
            "b",
            R if r.get("control_required") else G,
            w=250,
        )
    top("Konum ve dış inceleme")
    t(40, 119, name + "   /   " + address, 10, "r", G)
    h(159, "Bina konumu")
    t(305, 159, "Temsili bina modeli", 14, "b")
    lat, lon = b.get("lat"), b.get("lon")
    has_coords = lat is not None and lon is not None
    if map_png is None and has_coords:
        map_png = render_static_map_png(lat, lon, building_label=name)
    if model_3d_png is None:
        model_3d_png = render_building_3d_png(
            floors, area, building_name=name, damage_grade=grade
        )
    for x, data in [(40, map_png), (305, model_3d_png)]:
        rect(x, 175, 250, 180, P, 5)
        if data:
            img(data, x, 175, 250, 180)
        else:
            t(x + 12, 254, "Görsel yok")
    if has_coords:
        url = f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lon:.6f}"
        d = Drawing(67, 67)
        d.add(QrCodeWidget(url, barWidth=67, barHeight=67, barBorder=4))
        renderPDF.draw(d, c, 35, 412)
        c.linkURL(url, (40, 412, 289, 481))
        t(108, 382, "Haritada aç", 10, "b")
        t(108, 400, num(lat, 6) + "°  ·  " + num(lon, 6) + "°", 9.4, "r", G)
        t(108, 416, "QR kodunu tarayın veya tıklayın.", 8.5, "r", G)
    else:
        t(40, 388, "Koordinat belirtilmedi.")
    dims = building_dimensions(floors, area)
    t(
        305,
        382,
        "Yaklaşık yükseklik   /   " + num(dims["total_height_m"], 1) + " m",
        10,
        "b",
    )
    p(
        305,
        400,
        num(dims["width_m"], 1)
        + " × "
        + num(dims["depth_m"], 1)
        + " m boyutları taban alanından türetilmiştir. Görsel temsili bir modeldir.",
        250,
        9.3,
    )
    line(446)
    h(480, "Dış inceleme kayıtları")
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
        row(40, 511 + 28 * j, 515, a, v)
    rect(40, 708, 515, 66, P, 6)
    t(54, 728, "Dış inceleme sonucu", 10, "b")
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
            rect(x, y, 250, 191, P, 5)
            img(r.get("image_bytes"), x, y, 250, 191, True)
            badge(x + 213, y + 10, r["final_grade"])
            t(
                x,
                y + 212,
                clean(r.get("element_code")) + "   /   " + clean(r.get("element_type")),
                11,
                "b",
                w=168,
            )
            t(x + 250, y + 212, f"Fotoğraf {i:02}", 9, "r", G, True)
            t(
                x,
                y + 229,
                floor_text(r.get("floor"))
                + ("   •   Manuel düzeltme" if r.get("manual_override") else ""),
                9,
                "r",
                G,
                w=245,
            )
            t(x, y + 251, finding(r), 10, "b", w=245)
            t(x, y + 268, "Çatlak genişliği   /   " + width_text(r), 9.5, "r", G, w=245)
            if r.get("control_required"):
                t(x, y + 284, "Saha doğrulaması gerekli", 9, "b", R)
            t(x + 250, y + 284, support_label(r), 9.5, "b", N, True, 120)
            line(y + 298, x, 250)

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
        rect(40, y - 12, 515, 22, P)
        for x, l, w in zip(
            xs,
            ["Kayıt", "Model", "Son sınıf", "YOLO bulgusu", "Skor", "Genişlik"],
            widths,
        ):
            t(x + 3, y + 2, l, 8.4, "b", w=w - 5)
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
            for j, (x, l, w) in enumerate(zip(xs, fields, widths)):
                t(
                    x + 3,
                    y,
                    l,
                    8.7,
                    "b" if j in (0, 2) else "r",
                    colors.get(l, N) if l != "B" else N,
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
        rect(40, y - 8, 515, 118, P, 7)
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
        if "permit_date" in interior_inputs:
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
        "Kaynak   /   EK-1 §2.2.1–2.2.2.1    •    CE491 Model 6.2    /    " + code,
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
