"""CE491 printable report. All grades and counts come from the existing assessment."""

from __future__ import annotations
import io
from datetime import datetime
from record_utils import element_code, report_time
from pathlib import Path
from typing import Any

import matplotlib
from PIL import Image, ImageOps
from assessment_engine import DISCLAIMER_TEXT, extract_structural_element_rows
from building_rules import GRADES
from model_support import percent, valid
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
colors = dict(zip("OABCD", ["#15803D", "#2563EB", "#D97706", "#EA580C", "#991B1B"]))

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
    date_str = report_time(inspection_dt).strftime("%d.%m.%Y   %H:%M")
    c.setTitle(name + " | Bina Hasar İnceleme Raporu")
    c.setAuthor(clean(inspector_name, "GTÜ • CE491"))
    page = 0
    photo_records = [dict(r, element_code=element_code(r.get("element_code")) or f"E{i:02d}")
                     for i, r in enumerate(photo_records, 1)]
    photos = list(enumerate(photo_records, 1))
    elements = assessment["aggregated_elements"]
    counts = assessment["grade_counts"]
    grade = assessment.get("display_grade")
    ek = assessment["ek1_result"]
    # Building labels and element classes have independent meanings.
    accent = {
        "Hasarsız": "#15803D", "Az hasarlı": "#2563EB",
        "Orta hasarlı": "#D97706", "Ağır hasarlı": "#EA580C",
        "Acil yıktırılacak": "#991B1B", "Yıkık": "#762437",
    }.get(grade, N)
    result_label = grade.title() if grade else clean(assessment.get("pending_label"), "Değerlendirme bekleniyor")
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
        t(x + 8.5, y + 16, g, 13, "b", W)

    def top(title):
        nonlocal page
        if page:
            c.showPage()
        page += 1
        t(40, 38, "GTÜ   /   İNŞAAT MÜHENDİSLİĞİ    ·    CE491", 8, "b", T)
        t(555, 38, fit(code, 102, "r", 8) + "    /    " + date_str, 8, "r", G, True, 244)
        rect(40, 49, 515, 1, N)
        line(792)
        t(40, 813, "CE491   /   " + TEAM, 8.4, "b", N, w=300)
        t(494, 813, "Akademik ön değerlendirme", 7.7, "r", G, True, 148)
        t(526, 813, f"{page:02d}  /", 9, "b", N, True)
        c.doForm("pages")
        c.bookmarkPage(str(page))
        c.addOutlineEntry(title, str(page))
        t(40, 91, f"{page:02}", 22, "r", T, w=38)
        t(84, 91, title, 20, "b")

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

    # Unnumbered cover. Keep the building result available without turning a page.
    c.bookmarkPage("cover")
    c.addOutlineEntry("Kapak", "cover")
    mint = "#50DED0"
    rect(0, 0, 595, 842, N)
    t(40, 49, "GTÜ   /   GEBZE TEKNİK ÜNİVERSİTESİ", 10, "b", W)
    t(555, 49, code, 10, "b", W, True, 180)
    rect(40, 67, 515, 1, T)
    t(40, 87, "İnşaat Mühendisliği Bölümü", 9, "r", L)
    t(40, 290, "CE491    /    BİTİRME PROJESİ", 10, "b", mint)
    t(38, 346, "Bina Hasar Tespit", 40, "b", W)
    t(38, 397, "ve Analiz Programı", 40, "b", W)
    rect(40, 425, 76, 5, mint)
    t(40, 469, "Bina Hasar İnceleme Raporu", 16, "r", W)
    t(40, 499, "Akademik ön değerlendirme    /    " + result_label, 11, "r", L)
    rect(40, 651, 515, 1, T)
    for x, y0, label, value, width in [
        (40, 679, "YAPI", name, 225), (280, 679, "PROJE EKİBİ", TEAM, 275),
        (40, 746, "ADRES", address, 225), (280, 746, "RAPOR TARİHİ", date_str, 275),
    ]:
        t(x, y0, label, 8, "b", mint)
        p(x, y0 + 19, value, width, 9, 13, W)
    c.showPage()

    top(name)
    t(40, 113, address + "    /    " + code, 9, "r", G)
    frame(40, 126, 515, 91)
    rect(40, 126, 190, 91, accent)
    t(51, 144, "BİNA ÖN DEĞERLENDİRMESİ", 8, "b", W)
    size = min(20, 168 / fm.stringWidth(result_label, "b", 1))
    if size >= 12:
        t(51, 178, result_label, size, "b", W, w=168)
    else:
        p(51, 163, result_label, 168, 10, 13, W, "b")
    t(51, 205, "EK-1 KURAL SONUCU" if ek.get("grade") else "EK-1 TAMAMLANMADI", 8, "b", W)
    t(241, 144, "KARAR GEREKÇESİ", 8, "b", T)
    reason = clean(assessment.get("display_reason") or ek.get("reason"))
    p(241, 162, reason, 303, 9, 12, N, maxlines=3)
    line(193, 241, 303)
    t(241, 208, assessment["category_label"], 8.5, "b", N, w=128)
    t(544, 208, f"{assessment.get('override_count', 0)} manuel düzeltme", 8.5, "r", G, True, 166)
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
    e = exterior_inputs
    frame(40, 480, 165, 99)
    t(49, 498, "Göçme durumu", 9, "b")
    for j, (label, field) in enumerate([("Tam göçme", "full"), ("Kat göçmesi", "partial")]):
        t(49, 526 + 25*j, label, 9, "r", G)
        t(196, 526 + 25*j, yn(e.get(field)), 9, "b", N, True)

    def gauge(x, y0, title, value, maximum, ticks, suffix=""):
        frame(x, y0, 165, 99)
        t(x+9, y0+18, title, 8.7, "b", w=147)
        if value is None:
            t(x+9, y0+48, "Ölçülmedi", 11, "r", G)
            return
        digits = 2 if suffix else 3
        label = (num(value, digits) if round(value, digits) == value else str(value).replace(".", ",")) + suffix
        if title.endswith("d/h"):
            label += "  (%" + num(value*100) + ")"
        t(x+9, y0+42, label, 12, "b", w=147)
        for k, (v, tick) in enumerate(ticks):
            pos = x + 13 + 139*v/maximum
            if k+1 < len(ticks):
                rect(pos, y0+56, 139*(ticks[k+1][0]-v)/maximum, 7,
                     ("#C9EEE4", "#FFE5BB", "#F5C9CE")[k])
            t(pos - fm.stringWidth(tick, "r", 8)/2, y0+83, tick, 8, "r", G, w=25)
        pos = x + 13 + 139*min(1, max(0, value/maximum))
        rect(pos-3, y0+51, 6, 17, N)
        if value > maximum:
            t(x+155, y0+63, "+", 9, "b", N, w=10)

    gauge(215, 480, "Temel rijit dönmesi", e.get("rotation"), 4,
          [(0,"0°"), (1,"1°"), (3,"3°"), (4,"4°")], "°")
    gauge(390, 480, "Göreli kat ötelemesi d/h", e.get("drift"), .04,
          [(0,"0"), (.01,"0,01"), (.03,"0,03"), (.04,"0,04")])
    gauge(40, 589, "Üniform oturma hᵤ/h", e.get("settlement"), .5,
          [(0,"0"), (1/3,"1/3"), (.5,"0,5")])
    for x, label, field in [(215, "İç inceleme tehlikeli mi?", "unsafe"),
                            (390, "Üniform oturma bina kullanımını engelliyor mu?", "blocked")]:
        frame(x, 589, 165, 99)
        p(x+9, 608, label, 147, 9, 12, N, "b")
        t(x+9, 666, yn(e.get(field)), 13, "b")
    rect(40, 704, 515, 70, N)
    t(54, 724, "DIŞ İNCELEME SONUCU", 9, "b", mint)
    p(54, 744, clean(assessment["exterior_result"].get("reason")), 485, 9, 12, W)

    if photos:
        from damage_map import build_scene, draw_view, NOTICE

        scene = build_scene(floors, area, elements, photo_records)
        top("3B yapısal hasar haritası")
        t(40, 114, f"{scene['nx']} × {scene['ny']} aks   /   {floors} serbest kat   /   "
          f"{len(scene['marks'])} eşleşen eleman   /   {len(scene['issues'])} uyarı", 9, "b", T)
        for x, title, angle in [(40, "01   /   Ön görünüş", .57), (305, "02   /   Karşı açı", .57+3.14159265)]:
            rect(x, 130, 250, 269)
            frame(x, 130, 250, 269)
            t(x+10, 149, title, 8.5, "b", G)
            draw_view(c, scene, x+3, 842-397, 244, 243, angle)
        for j, g in enumerate(GRADES):
            rect(40+67*j, 415, 10, 10, colors[g])
            t(55+67*j, 424, g+" sınıfı", 8, "b")
        rect(390, 415, 10, 10, "#B5C4D3")
        t(405, 424, "Eşleşen kayıt yok", 8, "r", G)
        p(40, 447, NOTICE + (" Yoğun akslarda gri çerçeve sadeleştirilmiştir." if scene["stride"] > 1 else ""),
          515, 9, 13, G)
        y = 500

        def map_heading(label):
            nonlocal y
            if y > 716:
                top("3B hasar haritası   /   Devam")
                y = 128
            h(y, label)
            y += 24

        if scene["issues"]:
            map_heading("Eşleşme uyarıları")
            for issue in scene["issues"]:
                for part in wrapped(issue, 510, "r", 9):
                    if y > 768:
                        map_heading("Eşleşme uyarıları / devam")
                    t(40, y, part, 9, "r", R)
                    y += 14
            y += 10
        if not scene["marks"]:
            map_heading("Harita durumu")
            p(40, y, "Haritaya yerleştirilebilen taşıyıcı eleman yok. Gri çerçeve hasarsızlık anlamına gelmez.")
        else:
            map_heading("Kat bazlı dağılım   /   Eşleşen elemanlar")
            for level, floor in enumerate(scene["levels"]):
                marks = [m for m in scene["marks"] if m["level"] == level]
                if not marks:
                    continue
                if y > 761:
                    map_heading("Kat bazlı dağılım / devam")
                t(40, y, floor_text(floor), 9, "b")
                for j, g in enumerate(GRADES):
                    x = 165 + 76*j
                    rect(x, y-8, 7, 8, colors[g])
                    t(x+12, y, f"{g}   {sum(m['grade']==g for m in marks)}", 9, "b")
                y += 20
            y += 8

            def mark_header():
                nonlocal y
                map_heading("Eleman listesi   /   D sınıfından O sınıfına")
                rect(40, y-12, 515, 20, N)
                for x, text in zip([48,145,225,320,386],["Kat","Kod","Tür","Sınıf","Fotoğraf no."]):
                    t(x, y+2, text, 8, "b", W)
                y += 24

            mark_header()
            for m in scene["marks"]:
                refs = ", ".join(f"{i:02d}" for i in m["photos"]) or "—"
                for part in wrapped(refs, 164, "r", 8):
                    if y > 765:
                        mark_header()
                    t(48, y, floor_text(scene["levels"][m["level"]]), 9)
                    t(145, y, m["code"], 9, "b")
                    t(225, y, m["kind"], 9)
                    rect(320, y-10, 19, 14, colors[m["grade"]])
                    t(326, y, m["grade"], 8, "b", W)
                    t(386, y, part, 8, "r", G)
                    line(y+7)
                    y += 21

    # Balance the last two sheets so a seventh photograph never sits alone.
    start = 0
    while start < len(used):
        remaining = len(used) - start
        take = 4 if remaining in (7, 8) else min(6, remaining)
        batch = used[start:start+take]
        start += take
        top("Taşıyıcı eleman fotoğrafları")
        t(40, 116, f"{len(used)} fotoğraf   /   {len(elements)} ayrı eleman    •    Tekrarlanan görüntüler aynı eleman altında sayılır.", 9, "r", G)
        height = 207 if take > 4 else 315
        for j, (i, r) in enumerate(batch):
            x = 40 + j % 2 * 265
            y = 131 + j // 2 * (height + 10)
            base = y + height - 91
            rect(x, y, 250, 24, N)
            t(x+8, y+16, f"{i:02}   /   " + clean(r.get("element_code")) + "   ·   " + clean(r.get("element_type")), 9, "b", W, w=136)
            t(x+216, y+16, floor_text(r.get("floor")), 8, "b", W, True, 70)
            badge(x+223, y, r["final_grade"])
            rect(x, y+24, 250, height-115, P)
            img(r.get("image_bytes"), x, y+24, 250, height-115, True)
            frame(x, y, 250, height)
            for k, (label, value) in enumerate([
                ("Hasar tanımı", finding(r)),
                ("Model desteği", support_label(r).replace(" desteği ", " · ")),
                ("Çatlak genişliği", width_text(r)),
            ]):
                baseline = base + 15 + k * 19
                t(x+8, baseline, label, 8.5, "r", G, w=82)
                t(x+92, baseline, value, 9, "b", w=150)
            support = (r.get("support_index") or {}).get("value")
            if valid(support) and r.get("model_grade") in GRADES:
                rect(x+164, base+28, 76, 5, L)
                rect(x+164, base+28, 76*support, 5, T)
            flags = []
            if r.get("control_required"):
                flags.append("Saha doğrulaması gerekli")
            if r.get("manual_override"):
                flags.append("Manuel düzeltme")
            if flags:
                rect(x+8, base+64, 234, 19, "#FFF1F1")
                rect(x+8, base+64, 3, 19, R)
                t(x+15, base+77, "  ·  ".join(flags), 8.5, "b", R, w=225)

        if take % 2:
            x = 305
            rect(x, y, 250, height, P)
            rect(x, y, 250, 3, T)
            t(x+12, y+27, "İnceleme özeti", 12, "b")
            for j, (label, value) in enumerate([
                ("Tüm fotoğraflar", len(photos)), ("Hesap dışında", len(excluded)),
                ("Farklı taşıyıcı eleman", len(elements)),
                ("Saha kontrolü uyarısı", sum(bool(r.get("control_required")) for _, r in photos)),
            ]):
                t(x+12, y+53+j*24, label, 9)
                t(x+237, y+53+j*24, str(value), 10, "b", T, True)
                line(y+60+j*24, x+12, 225)
            p(x+12, y+154, "Renkli rozetler eleman sınıfını gösterir. Model desteği otomatik tahmine aittir ve saha doğrulamasının yerini tutmaz.", 225, 9, 13)

    top("Mühendislik değerlendirmesi")
    for j, (label, value) in enumerate([
        ("Bina kapsamı", assessment["category_label"]),
        ("Hesaba katılan", f"{len(elements)} eleman"),
        ("Manuel düzeltme", str(assessment.get("override_count", 0))),
        ("Bina sonucu", result_label),
    ]):
        x = 40 + 130*j
        rect(x, 111, 125, 63, P)
        rect(x, 111, 125, 2, T if j != 3 else accent)
        t(x+7, 131, label, 8, "b", G)
        p(x+7, 149, value, 111, 8.5, 10, N, "b", 2)
    y = 198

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
    by_floor = {}
    for item in elements:
        bucket = by_floor.setdefault(item["floor"], dict.fromkeys(GRADES, 0))
        bucket[item["confirmed_grade"]] += 1
    if by_floor:
        heading("Kat bazlı hasar özeti")
        for j, (floor, bucket) in enumerate(by_floor.items()):
            if y + 25 > 775:
                reserve(25)
                heading("Kat bazlı hasar özeti / devam")
            t(40, y, floor_text(floor), 9, "b", w=121)
            for k, g in enumerate(GRADES):
                x = 170+60*k
                rect(x, y-9, 7, 9, colors[g])
                t(x+12, y, f"{g}   {bucket[g]}", 8.5, "b", w=47)
            t(555, y, f"{sum(bucket.values())} eleman", 9, "r", G, True, 83)
            line(y+6)
            y += 22
        y += 6
    if photos:
        paragraph(
            "Destek, otomatik sınıf için görsel üyelerin sınıf paylarını veya oylarını, varsa uyumlu YOLO bulgusunu ve A ile B için çatlak sinyallerini birleştiren deneysel bir göstergedir. Manuel düzeltmelerden etkilenmez. Tablodaki skor YOLO bulgusuna aittir. Bu değerler doğruluk olasılığı göstermez."
        )
        if any("original_value" in (r.get("support_index") or {}) for _, r in photos):
            paragraph("İlk destek %60 altında kaldığında uygun YOLO bölgesi ayrıca incelenir. "
                      "Tam fotoğraf ve bölge görsel ağırlığı eşit paylaşır. Otomatik sınıf korunur.")
        y += 10
        reserve(90)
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
                percent(score),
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
                    W if j == 2 and l in GRADES else N,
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
    reserve(193)
    heading("Doğrulama ve inceleme notları")
    if fm.stringWidth(address, "r", 9) > 225*2:
        paragraph("Adres   /   " + address)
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
    if y + 80 > 775:
        top("İnceleme onayı")
        y = 124
    y = 200 if y < 220 else max(y + 8, 687)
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
