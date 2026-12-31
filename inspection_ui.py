"""Read and present EK-1 observations without changing assessment rules."""
from collections import Counter

import streamlit as st
from dashboard_ui import PALETTE, card_title, esc, grade_legend


def show(markup):
    st.markdown(markup, unsafe_allow_html=True)


def fmt(x):
    return "Ölçülmedi" if x is None else str(x).replace(".", ",")


def choice(label, key):
    answer = st.radio(label, ["Bilinmiyor", "Hayır", "Evet"], horizontal=True, key=key)
    return {"Bilinmiyor": None, "Hayır": False, "Evet": True}[answer]


def _move(key, slider, digits):
    st.session_state[key] = f"{st.session_state[slider]:.{digits}f}".replace(".", ",")


def measurement(label, key, read_input, maximum, digits, limit, upper=None):
    # Text is authoritative. Never convert an absent measurement into a zero.
    slider = key + "_drag"
    value, error = read_input(label, key)
    step = 10.0 ** -digits
    position = min(maximum, round(value or 0.0, digits))
    if st.session_state.get(slider) != position:
        st.session_state[slider] = position
    st.slider(label + " · sürükleyin", min_value=0.0, max_value=maximum,
              step=step, format=f"%.{digits}f", key=slider,
              label_visibility="collapsed", on_change=_move, args=(key, slider, digits))
    ticks = [(0, "0"), (limit, fmt(limit) if upper else "1/3")]
    if upper:
        ticks.append((upper, fmt(upper)))
    ticks.append((maximum, fmt(maximum)))
    show('<div class="obs-ticks">' + ''.join(
        f'<span style="left:{100*x/maximum:.3f}%">{s}</span>' for x,s in ticks) + '</div>')
    if error:
        st.error(error)
    else:
        status = "Ölçülmedi"
        if value is not None:
            status = ("Acil eşik aşıldı" if upper and value > upper else
                      "Eşik aşıldı" if value > limit else "Eşik aşılmadı")
        suffix = "°" if digits == 2 else ""
        hint = f"Ağır > {ticks[1][1]}{suffix}"
        if upper:
            hint += f" · Acil > {fmt(upper)}{suffix}"
        tone = "hot" if value is not None and value > limit else ("ok" if value is not None else "")
        show(f'<div class="obs-foot"><span>{hint}</span><b class="{tone}">{status}</b></div>')
        if value is not None and value > maximum:
            st.caption("Ölçek aşıldı. Hesapta yazdığınız değer kullanılır.")
    return value


def exterior_fields(nonce, read_input):
    a,b,c = st.columns(3)
    with a.container(key="vcardCollapse"):
        card_title("Göçme durumu")
        full = choice("Bina tamamen çökmüş mü?", f"ext_full_{nonce}")
        partial = choice("Bir veya daha fazla katta göçme var mı?", f"ext_partial_{nonce}")
        unsafe = choice("İç inceleme tehlikeli mi?", f"ext_unsafe_{nonce}")
    with b.container(key="vcardRotation"):
        card_title("Temel rijit dönmesi", "derece")
        rotation = measurement("Farklı oturma kaynaklı rijit dönme (°)", f"ext_rotation_{nonce}",
                               read_input, 4.0, 2, 1, 3)
    with c.container(key="vcardDrift"):
        card_title("Kalıcı göreli kat ötelemesi", "d/h")
        drift = measurement("En büyük kalıcı göreli kat ötelemesi (oran)", f"ext_drift_{nonce}",
                            read_input, 0.04, 4, 0.01, 0.03)
        if drift is not None:
            st.caption(f"Öteleme oranı %{100*drift:.2f}".replace(".", ","))
    left,right = st.columns([2.04,1])
    with left.container(key="vcardSettlement"):
        card_title("Üniform oturma", "Kat yüksekliğine oranlanmış düşey oturma")
        x,y = st.columns(2)
        with x:
            settlement = measurement("Üniform oturma / kat yüksekliği (hᵤ/h)", f"ext_settlement_{nonce}",
                                     read_input, 0.5, 4, 1/3)
        with y:
            blocked = choice("Üniform oturma bina kullanımını engelliyor mu?", f"ext_blocked_{nonce}")
            st.caption("Ölçümü yazın veya çubuğu sürükleyin. Bilinmeyen ölçümleri boş bırakın.")
    return dict(full=full, partial=partial, drift=drift, rotation=rotation,
                settlement=settlement, blocked=blocked, unsafe=unsafe), right.empty()


def collapse(e):
    if e["full"]:
        return "Tam göçme"
    if e["partial"]:
        return "Kat göçmesi"
    return "Yok" if e["full"] is False and e["partial"] is False else "Bilinmiyor"


def exterior_summary(e, result):
    rotation = fmt(e["rotation"]) + ("°" if e["rotation"] is not None else "")
    rows = [("Göçme", collapse(e)), ("Rijit dönme", rotation),
            ("Kat ötelemesi", fmt(e["drift"])), ("Üniform oturma", fmt(e["settlement"]))]
    show('<div class="obs-result"><b>Dış inceleme sonucu</b>' +
         ''.join(f'<div><span>{label}</span><strong>{value}</strong></div>' for label,value in rows)
         + f'<footer>{esc(result["reason"])}</footer></div>')


def floor_name(f):
    f = str(f)
    return f"{f}. Kat" if f.isdigit() else f"{f} Kat"


def building_result(a, e, photos, floors, nonce):
    grade = a["display_grade"]
    label = grade.title() if grade else a["pending_label"]
    tone = PALETTE.get(grade,"#1E4976")
    items = a["aggregated_elements"]
    critical = a["ek1_result"].get("critical_floor") or (a["internal_used"] or {}).get("critical_floor")
    stats = [("Bina kapsamı", a["category_label"]), ("Analiz edilen fotoğraf", a["photo_count"]),
             ("Hesaba katılan eleman", len(items)), ("Manuel düzeltme", a["override_count"])]
    cells = ''.join(f'<div><small>{key}</small><b>{esc(value)}</b></div>' for key,value in stats)
    show(f'<div class="br"><div style="background:{tone}"><small>EK-1 · BİNA SINIFI</small>'
         f'<strong>{esc(label)}</strong></div><div><small>ÖN DEĞERLENDİRME SONUCU</small>'
         f'<h3>{esc(a["grade_basis"])}</h3><p>{esc(a["display_reason"])}</p>'
         f'<div class="br-stats">{cells}</div></div></div>')
    l,r = st.columns([2,3])
    with l.container(key="vcardPath"):
        card_title("Mühendislik Karar Akışı (EK-1)")
        steps = [("Bina kapsamı", a["category_label"]), ("Göçme kontrolü", collapse(e)),
                 ("Dış inceleme", a["exterior_result"]["reason"])]
        if a["internal_used"]:
            steps.append(("Kritik kat", floor_name(critical) if critical else "Seçilmedi"))
        steps.append(("Bina değerlendirmesi", label))
        show(''.join(f'<div class="br-step"><i>{i}</i><div><b>{title}</b><div>{esc(detail)}</div></div></div>'
                     for i,(title,detail) in enumerate(steps,1)))
    with r.container(key="vcardTypes"):
        card_title("Eleman Hasar Dağılımı ve Özet", "Hesaba katılan elemanlar")
        for typ in ("Kolon","Kiriş","Perde","Merdiven"):
            counts = Counter(row["confirmed_grade"] for row in items if row["element_type"] == typ)
            total = sum(counts.values())
            bars = ''.join(f'<span style="flex:{counts[g]};background:{PALETTE[g]}" title="{g} · {counts[g]}">{g}</span>'
                           for g in "OABCD" if counts[g])
            show(f'<div class="br-bar">{typ}<div>{bars}</div><b>{total}</b></div>')
        grade_legend()
        if "vertical_C" in a["ek1_result"]:
            ek = a["ek1_result"]
            st.caption(f"Kritik kat düşey taşıyıcıları · C = {ek['vertical_C']} · D = {ek['vertical_D']}")
        share = sum(row["confirmed_grade"] in "BCD" for row in items)
        pct = f"%{100*share/len(items):.1f}".replace(".", ",") if items else "—"
        show(f'<div class="br-data">Kritik kat <b>{esc(floor_name(critical) if critical else "—")}</b>'
             f'B ve üzeri <b>{pct}</b></div>')
    l,r = st.columns([1.4,1])
    with l.container(key="vcardFloors"):
        card_title("Kat Bazlı Hasar Özeti", "Eleman adetleri")
        grouped = {}
        for row in items:
            grouped.setdefault(row["floor"], []).append(row)
        labels = list(reversed(floors[1:])) + [f for f in grouped if f not in floors[1:]]
        rows = []
        for f in labels:
            records = grouped.get(f, [])
            values = Counter(row["confirmed_grade"] for row in records)
            cells = ''.join(f'<td><span style="background:{PALETTE[g]}">{values[g]}</span></td>'
                            if values[g] else '<td>0</td>' for g in "OABCD")
            codes = ", ".join(x["element_code"] for x in records) or "Kayıt yok"
            rows.append(f'<tr><th>{esc(floor_name(f))}</th>{cells}<td>{esc(codes)}</td></tr>')
        totals = ''.join(f'<th>{a["grade_counts"][g]}</th>' for g in "OABCD")
        show('<div class="br-table"><table><thead><tr><th>Kat</th><th>O</th><th>A</th><th>B</th><th>C</th><th>D</th>'
             '<th>Elemanlar</th></tr></thead><tbody>' + ''.join(rows)
             + f'<tr><th>Toplam</th>{totals}<th>{len(items)} eleman</th></tr></tbody></table></div>')
        if grouped:
            with st.expander("Seçilen katın elemanlarını filtrele"):
                selected = st.selectbox("Kat seçin", list(grouped), format_func=floor_name, key=f"floor_ov_{nonce}")
                st.dataframe([{"Eleman kodu":v["element_code"], "Eleman tipi":v["element_type"],
                               "Nihai sınıf":v["confirmed_grade"]} for v in grouped[selected]], hide_index=True)
    with r.container(key="vcardChecks"):
        card_title("Sınırlamalar ve Doğrulama Durumu")
        support = [(p.get("support_index") or {}).get("value") for p in photos if p.get("model_grade") in ("O","A","B","C","D")]
        support = [v for v in support if isinstance(v,(float,int)) and 0 <= v <= 1]
        mean = f"%{100*sum(support)/len(support):.2f}".replace(".", ",") if support else "—"
        checks = [(f"Ortalama model desteği ({len(support)} fotoğraf)", mean),
                  ("Manuel düzeltme", a["override_count"]),
                  ("Saha kontrolü uyarısı", sum(bool(p.get("control_required")) for p in photos)),
                  ("Resmî hasar tespiti", "Kapsam dışı")]
        show(''.join(f'<div class="br-check">{title}<b>{v}</b></div>' for title,v in checks))
        st.caption("Model desteği doğruluk oranı değildir. Saha doğrulamasının yerini tutmaz.")
