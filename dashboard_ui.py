"""Presentation layer for the unified single-page CE491 Building Damage Assessment UI."""
import html
from pathlib import Path
import pandas as pd
import streamlit as st

PALETTE = {
    "O": "#15803D",
    "A": "#2563EB",
    "B": "#D97706",
    "C": "#EA580C",
    "D": "#991B1B",
    "Hasarsız": "#15803D",
    "Az hasarlı": "#2563EB",
    "Orta hasarlı": "#D97706",
    "Ağır hasarlı": "#EA580C",
    "Acil yıktırılacak": "#991B1B",
    "Yıkık": "#762437",
}


def esc(value):
    return html.escape(str(value), quote=True)


def apply_theme():
    st.markdown(
        """<style>
    .ce-result {
        background:#fff;border:1px solid #d7e3ef;border-left:6px solid var(--accent);
        border-radius:14px;padding:1.25rem 1.5rem;margin:.45rem 0 1rem;
        box-shadow:0 5px 18px rgba(23,42,69,0.07);
    }
    .ce-result small {color:#52657a;font-weight:700;font-size:.78rem;letter-spacing:.04em;text-transform:uppercase;}
    .ce-result strong {display:block;font-size:clamp(1.45rem,2.6vw,2.1rem);letter-spacing:-.025em;color:var(--accent);margin:.25rem 0;}
    .ce-result p {color:#3d5166;margin:0;font-size:.91rem;line-height:1.48;overflow-wrap:anywhere;}

    .ce-badge {
        display:inline-flex;align-items:center;gap:6px;padding:.24rem .62rem;
        border-radius:999px;font-size:.78rem;font-weight:700;color:#fff;
        background:var(--accent,#2463a0);
    }
    .ce-override-tag {
        display:inline-flex;align-items:center;gap:5px;padding:.22rem .58rem;
        border-radius:999px;font-size:.75rem;font-weight:700;
        background:#fff3dd;color:#8f5200;border:1px solid #e7c079;margin-left:6px;
    }
    .ce-disclaimer {
        background:#fff9ec;border:1px solid #e7ca88;border-left:4px solid #c78312;
        border-radius:10px;padding:.72rem 1rem;color:#6e4507;font-size:.84rem;
        line-height:1.45;margin:.6rem 0 1rem;
    }

    .ce-path {border:1px solid #d6e2ed;border-left:4px solid #7da5c8;border-radius:9px;padding:.6rem .85rem;background:#f8fafc;margin:0;}
    .ce-path b {display:block;color:#20364e;font-size:.87rem;}
    .ce-path span {color:#53677d;font-size:.82rem;overflow-wrap:anywhere;}
    .ce-path-end {border-left-color:var(--accent);background:#fff;}
    .ce-path-arrow {color:#7da5c8;text-align:center;font-size:.95rem;line-height:1.15;}

    .ce-legend {display:flex;flex-wrap:wrap;gap:7px;margin:.4rem 0 .7rem;}
    .ce-legend span {display:inline-flex;align-items:center;gap:6px;padding:.28rem .55rem;background:#fff;border:1px solid #dce5ef;border-radius:7px;font-size:.8rem;color:#30465a;}
    .ce-dot {width:9px;height:9px;border-radius:3px;display:inline-block;flex-shrink:0;}

    .ce-floor {display:grid;grid-template-columns:minmax(80px,1fr) 2fr auto;gap:.65rem;align-items:center;border:1px solid #dce5ef;border-left:5px solid var(--floor-color);background:#fff;border-radius:8px;padding:.6rem .85rem;margin:.32rem 0;}
    .ce-floor b {color:#20364e;font-size:.86rem;overflow-wrap:anywhere;}
    .ce-floorbar {display:flex;height:14px;border-radius:4px;overflow:hidden;background:#e8edf2;}
    .ce-floor small {color:#53677d;font-size:.75rem;}

    </style>""" + "<style>" + Path(__file__).with_name("v0.css").read_text(encoding="utf-8") + "</style>",
        unsafe_allow_html=True,
    )


def hero_header():
    st.markdown(
        '<div class="ce-inst"><div><b>Gebze Teknik Üniversitesi</b>　/　İnşaat Mühendisliği Bölümü　/　CE491 Bitirme Projesi</div>'
        '<div class="ce-authors"><span>Tuğrul Kanlıdere</span><span>Mert Akıncı</span><span>Ömer Hamza Araz</span></div></div>',
        unsafe_allow_html=True,
    )


def masthead():
    st.markdown(
        '<div class="ce-mast"><div class="ce-eyebrow">IMAGE PROCESSING ALGORITHM FOR POST-EARTHQUAKE BUILDING DAMAGE GRADING</div>'
        '<strong>Bina Hasar Tespit ve Analiz Programı</strong>'
        '<div class="ce-lede">Betonarme yapılarda deprem sonrası dış inceleme, yapay zekâ destekli fotoğraf analizi ve EK-1 esaslı bina değerlendirmesi.</div></div>',
        unsafe_allow_html=True,
    )


def summary(items):
    cells = ''.join(f'<div><small>{esc(label)}</small><span>{esc(value)}</span></div>' for label, value in items)
    st.markdown(f'<div class="ce-summary">{cells}</div>', unsafe_allow_html=True)


def workflow(assessment):
    steps = [
        ("Bina Bilgileri", assessment["category_label"]),
        ("Hasar Analizi", f'{assessment["photo_count"]} fotoğraf'),
        ("Bina Değerlendirmesi", assessment["display_grade"] or assessment["pending_label"]),
        ("Raporlama", "PDF ve CSV"),
    ]
    links = ''.join(
        f'<a href="#asama-{i:02d}" target="_self"><i>{i:02d}</i><span><b>{label}</b><small>{esc(status)}</small></span></a>'
        for i, (label, status) in enumerate(steps, 1))
    st.markdown(f'<nav class="ce-nav" aria-label="İnceleme aşamaları">{links}</nav>', unsafe_allow_html=True)


def section_header(number, title):
    st.markdown(
        f'<div class="ce-heading" id="asama-{number}"><span>{number}</span><div>'
        f'<div class="ce-eyebrow">AŞAMA {number}</div><b role="heading" aria-level="2">{esc(title)}</b></div></div>',
        unsafe_allow_html=True)


def step_label(number, label):
    st.markdown(f'<div class="ce-sub"><i>{esc(number)}</i>{esc(label)}</div>', unsafe_allow_html=True)


def card_title(title, hint=""):
    st.markdown(f'<div class="ce-title"><span>{esc(title)}</span><small>{esc(hint)}</small></div>',
                unsafe_allow_html=True)


def support_meter(grade, value, formatted):
    width = 0 if value is None else max(0, min(100, float(value) * 100))
    st.markdown(
        f'<div class="ce-meter" style="--accent:{PALETTE[grade]}"><div>Model desteği · {esc(grade)}'
        f'<strong>{esc(formatted.replace(".", ","))}</strong></div>'
        f'<div class="track"><i style="width:{width:.2f}%"></i></div>'
        '<small>Otomatik sınıfa ait deneysel destek. Doğruluk veya güvenli kullanım olasılığı göstermez.</small></div>',
        unsafe_allow_html=True)


def exterior_summary(result):
    st.markdown(f'<div class="ce-exterior"><b>DIŞ İNCELEME · EK-1</b>{esc(result["reason"])}</div>',
                unsafe_allow_html=True)


def disclaimer_box(text):
    st.markdown(f'<div class="ce-disclaimer"><strong>Uyarı:</strong> {esc(text)}</div>', unsafe_allow_html=True)


def result_card(label, value, grade=None, detail=""):
    accent = PALETTE.get(grade, "#2463a0")
    st.markdown(
        f'<div class="ce-result" style="--accent:{accent}"><small>{esc(label)}</small><strong>{esc(value)}</strong><p>{esc(detail)}</p></div>',
        unsafe_allow_html=True,
    )


def grade_badge_html(grade, manual_override=False, model_grade=None):
    accent = PALETTE.get(grade, "#52657a")
    label = f"Hasar Sınıfı: {grade}" if grade in ("O", "A", "B", "C", "D") else (grade or "Sıva / Kapsam Dışı")
    out = f'<span class="ce-badge" style="--accent:{accent}">{esc(label)}</span>'
    if manual_override:
        m_lbl = model_grade or "Sıva"
        out += f'<span class="ce-override-tag">Manuel Düzeltme (Model: {esc(m_lbl)} → {esc(grade)})</span>'
    return out


def grade_chart(counts):
    grades = list("OABCD")
    frame = pd.DataFrame({"Sınıf": grades, "Eleman": [int(counts.get(g, 0)) for g in grades]})
    st.vega_lite_chart(
        frame,
        {
            "mark": {"type": "bar", "cornerRadiusTopLeft": 5, "cornerRadiusTopRight": 5},
            "encoding": {
                "x": {"field": "Sınıf", "type": "ordinal", "sort": grades, "axis": {"title": None, "labelAngle": 0}},
                "y": {"field": "Eleman", "type": "quantitative", "axis": {"tickMinStep": 1}},
                "color": {
                    "field": "Sınıf",
                    "type": "nominal",
                    "scale": {"domain": grades, "range": [PALETTE[g] for g in grades]},
                    "legend": None,
                },
                "tooltip": [{"field": "Sınıf"}, {"field": "Eleman"}],
            },
            "height": 185,
        },
        use_container_width=True,
    )
    st.caption("Bina hesabına dahil edilen benzersiz taşıyıcı elemanların hasar sınıfı dağılımı.")


def decision_path(cat, external_result, internal, out):
    steps = [
        (
            "Bina kapsamı",
            {
                "KATEGORI_1": "Kategori 1",
                "KATEGORI_2": "Kategori 2",
                "EKSIK": "Bilgi eksik",
                "KATEGORI_3": "Kategori 3",
                "KAPSAM_DISI": "Kapsam dışı",
            }.get(cat, cat),
        ),
        ("Dış inceleme", external_result.get("reason", "—")),
    ]
    if internal:
        steps.append(("İç inceleme", f"En hasarlı kat: {internal.get('critical_floor') or 'Belirlenmedi'}"))
        if "vertical_C" in out:
            steps.append(("Düşey taşıyıcılar", f"C: {out['vertical_C']} · D: {out['vertical_D']}"))
    steps.append(("Değerlendirme", out.get("grade") or "EK-1 sınıfı atanmadı"))
    blocks = []
    accent = PALETTE.get(out.get("grade"), "#2463a0")
    for i, (label, value) in enumerate(steps):
        last = i == len(steps) - 1
        css = "ce-path ce-path-end" if last else "ce-path"
        blocks.append(f'<div class="{css}" style="--accent:{accent}"><b>{esc(label)}</b><span>{esc(value)}</span></div>')
        if not last:
            blocks.append('<div class="ce-path-arrow">↓</div>')
    st.markdown("".join(blocks), unsafe_allow_html=True)
    st.caption("EK-1 (§2.2.1–2.2.2.1) karar motorunun değerlendirme adımları.")


def grade_legend():
    parts = [f'<span><i class="ce-dot" style="background:{PALETTE[g]}"></i>{g} sınıfı</span>' for g in "OABCD"]
    st.markdown('<div class="ce-legend">' + "".join(parts) + "</div>", unsafe_allow_html=True)


def floor_overview(df, key):
    """Read-only display of aggregated element records by floor."""
    if df.empty:
        return
    grades = list("OABCD")
    floor_labels = list(sorted(df["floor"].astype(str).unique()))
    st.markdown("**Kat bazında eleman hasar dağılımı**")
    grade_legend()
    blocks = []
    for floor in reversed(floor_labels):
        subset = df[df["floor"].astype(str) == floor]
        counts = subset["confirmed_grade"].value_counts().reindex(grades, fill_value=0)
        total = int(counts.sum())
        if total <= 0:
            continue
        highest = next(g for g in reversed(grades) if int(counts[g]) > 0)
        segments = "".join(
            f'<span title="{g}: {int(counts[g])}" style="width:{100 * int(counts[g]) / total:.5f}%;background:{PALETTE[g]}"></span>'
            for g in grades
            if int(counts[g]) > 0
        )
        blocks.append(
            f'<div class="ce-floor" style="--floor-color:{PALETTE[highest]}"><b>Kat {esc(floor)}</b><div class="ce-floorbar">{segments}</div><small>{total} eleman</small></div>'
        )
    st.markdown("".join(blocks), unsafe_allow_html=True)
    with st.expander("Seçilen katın elemanlarını filtrele"):
        chosen = st.selectbox("Kat seçin", floor_labels, key=key)
        filtered = df[df["floor"].astype(str) == chosen]
        st.dataframe(
            filtered[["element_code", "element_type", "confirmed_grade"]].rename(
                columns={"element_code": "Eleman kodu", "element_type": "Eleman tipi", "confirmed_grade": "Nihai sınıf"}
            ),
            hide_index=True,
            use_container_width=True,
        )


# Backwards-compatible aliases if legacy modules import them
def page_intro(page):
    hero_header()


def accuracy_chart(correct, total):
    return None


def confusion_heatmap(matrix):
    return None
