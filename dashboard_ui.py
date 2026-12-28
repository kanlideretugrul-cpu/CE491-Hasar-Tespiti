"""Presentation layer for the unified single-page CE491 Building Damage Assessment UI."""
import html
import pandas as pd
import streamlit as st

PALETTE = {
    "O": "#087f72",
    "A": "#2673aa",
    "B": "#ad6b12",
    "C": "#c34b18",
    "D": "#b42336",
    "Hasarsız": "#087f72",
    "Az hasarlı": "#2673aa",
    "Orta hasarlı": "#ad6b12",
    "Ağır hasarlı": "#c34b18",
    "Acil yıktırılacak": "#b42336",
    "Yıkık": "#762437",
}


def esc(value):
    return html.escape(str(value), quote=True)


def apply_theme():
    st.markdown(
        """<style>
    .stApp {background:linear-gradient(155deg,#fafcfc 0%,#edf3f4 100%);}
    [data-testid="stSidebar"] {background:linear-gradient(165deg,#112238,#1c344e);}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] p {color:#e6edf6;}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#b9cbdc;}
    .block-container {max-width:1360px;padding-top:1.6rem;padding-bottom:3.5rem;}

    .ce-hero {
        background:linear-gradient(115deg,#0e223a 0%,#143752 65%,#12535c 100%);
        border-radius:16px;padding:1.45rem 1.85rem;margin:0 0 1.05rem;
        box-shadow:0 10px 28px rgba(18,40,65,0.16);color:#fff;
    }
    .ce-kicker {color:#8de9df;font-size:.73rem;letter-spacing:.13em;font-weight:750;margin-bottom:.32rem;text-transform:uppercase;}
    .ce-kicker .ce-team {text-transform:none;letter-spacing:.025em;color:#fff;font-weight:600;font-size:.84rem;}
    .ce-hero h1 {font-size:clamp(1.45rem,2.6vw,2.05rem);color:#fff;letter-spacing:-.03em;padding:0;margin:0 0 .35rem;line-height:1.2;}
    .ce-hero p {color:#d8e6f3;margin:0;font-size:.93rem;line-height:1.45;}

    .ce-flow {
        display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0 0 1.2rem;
    }
    .ce-flow-item {
        background:#fff;border:1px solid #d5e2ee;border-left:4px solid #0c928b;
        border-radius:10px;padding:.65rem .9rem;box-shadow:0 2px 8px rgba(20,45,70,0.04);
    }
    .ce-flow-item small {display:block;color:#076e69;font-size:.71rem;font-weight:750;letter-spacing:.08em;text-transform:uppercase;}
    .ce-flow-item b {color:#27343e;font-size:.89rem;}

    .ce-section {
        display:flex;gap:.75rem;align-items:center;margin:1.75rem 0 .85rem;
        padding-bottom:.55rem;border-bottom:2px solid #d4e1ee;
    }
    .ce-section-num {
        background:#12334c;color:#fff;border-radius:8px;padding:.32rem .68rem;
        font-size:.78rem;font-weight:750;letter-spacing:.06em;
    }
    .ce-section h2 {margin:0;padding:0;font-size:1.22rem;color:#14273d;letter-spacing:-.02em;font-weight:750;}

    .ce-step {
        display:flex;gap:.65rem;align-items:center;margin:1.15rem 0 .55rem;
        color:#18283d;font-size:1.04rem;font-weight:700;
        border-bottom:1px solid #dbe5f0;padding-bottom:.42rem;
    }
    .ce-step span {
        background:#d9f4f0;color:#075c5a;border-radius:7px;padding:.24rem .52rem;
        font-size:.74rem;font-weight:750;
    }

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

    [data-testid="stVerticalBlockBorderWrapper"] {background:#fff;border-radius:13px;box-shadow:0 3px 12px rgba(23,53,75,0.04);}
    [data-testid="stMetric"] {background:#fff;border:1px solid #dce5ef;border-radius:12px;padding:.8rem .95rem;box-shadow:0 2px 10px rgba(23,53,75,0.04);}
    [data-testid="stExpander"] {background:#fff;border:1px solid #dce5ef;border-radius:11px;}
    [data-testid="stFileUploaderDropzone"] {background:#f3faf9;border:1.5px dashed #91bcb9;border-radius:12px;padding:1rem;}
    [data-testid="stImage"] img {object-fit:contain;max-height:380px;width:auto;max-width:100%;border-radius:9px;}
    [data-testid="stMain"] button[kind="primary"]:not(:disabled) {background:#08736f;border-color:#08736f;box-shadow:0 3px 10px rgba(8,115,111,0.22);border-radius:9px;}
    [data-testid="stMain"] button:not(:disabled) {border-radius:9px;}

    @media(max-width:768px){
        .block-container{padding:1rem .8rem 2.5rem;}
        .ce-flow{grid-template-columns:1fr;}
        .ce-hero{padding:1.1rem 1.2rem;}
    }
    </style>""",
        unsafe_allow_html=True,
    )


def hero_header():
    st.markdown(
        """<div class="ce-hero">
            <div class="ce-kicker">Gebze Teknik Üniversitesi · İnşaat Mühendisliği · CE491 · <span class="ce-team">Tuğrul Kanlıdere, Mert Akıncı, Ömer Hamza Araz</span></div>
            <h1>Bina Hasar Tespit ve Analiz Programı</h1>
            <p>Deprem sonrası betonarme yapılar için bina bilgileri, etkileşimli konum haritası, dinamik 3B bina modeli, dış inceleme, yapay zekâ destekli fotoğraf analizi ve otomatik PDF raporlama tek sayfada.</p>
        </div>
        <div class="ce-flow">
            <div class="ce-flow-item"><small>Aşama 01</small><b>Bina Bilgileri, Harita ve 3B Model</b></div>
            <div class="ce-flow-item"><small>Aşama 02</small><b>Dış İnceleme ve YZ Fotoğraf Analizi</b></div>
            <div class="ce-flow-item"><small>Aşama 03</small><b>Genel Değerlendirme ve PDF Raporu</b></div>
        </div>""",
        unsafe_allow_html=True,
    )


def section_header(number, title):
    st.markdown(
        f'<div class="ce-section"><span class="ce-section-num">{esc(number)}</span><h2>{esc(title)}</h2></div>',
        unsafe_allow_html=True,
    )


def step_label(number, label):
    st.markdown(f'<div class="ce-step"><span>{esc(number)}</span>{esc(label)}</div>', unsafe_allow_html=True)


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
                "SINIR_INCELEME": "Sınır incelemesi",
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
