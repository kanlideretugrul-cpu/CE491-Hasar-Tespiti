"""Presentation layer only. No model or engineering-rule changes."""
import html
import pandas as pd
import streamlit as st

PALETTE={"O":"#087f72","A":"#2673aa","B":"#ad6b12","C":"#c34b18","D":"#b42336","Hasarsız":"#087f72","Az hasarlı":"#2673aa","Orta hasarlı":"#ad6b12","Ağır hasarlı":"#c34b18","Acil yıktırılacak":"#b42336","Yıkık":"#762437"}
def esc(value): return html.escape(str(value),quote=True)

def apply_theme():
    st.markdown("""<style>
    .stApp {background:#f5f7fb;}
    [data-testid="stSidebar"] {background:#18283d;}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"], [data-testid="stSidebar"] label, [data-testid="stSidebar"] p {color:#e6edf6;}
    [data-testid="stSidebar"] hr {border-color:#405069;}
    .ce-brand {padding:1rem 0 1.3rem;border-bottom:1px solid #405069;display:flex;flex-direction:column;gap:.35rem;}
    .ce-brand span {color:#8dc8fa;font-size:.75rem;letter-spacing:.13em;font-weight:700;}
    .ce-brand strong {font-size:1.8rem;letter-spacing:-.04em;color:white;}
    .ce-brand small {font-size:.65rem;color:#b9c8d9;letter-spacing:.07em;}
    .block-container {max-width:1180px;padding-top:2.8rem;padding-bottom:3rem;}
    .ce-hero {background:#fff;border:1px solid #dce5ef;border-radius:16px;padding:1.4rem 1.65rem;margin:0 0 1.15rem;box-shadow:0 5px 20px #172a4510;}
    .ce-kicker {color:#245a8c;font-size:.73rem;letter-spacing:.12em;font-weight:750;margin-bottom:.35rem;}
    .ce-hero h1 {font-size:clamp(1.6rem,3vw,2.25rem);color:#17283f;letter-spacing:-.04em;padding:0;margin:0 0 .45rem;}
    .ce-hero p {color:#52657a;margin:0;font-size:.95rem;}
    .ce-step {display:flex;gap:.65rem;align-items:center;margin:1.1rem 0 .5rem;color:#18283d;font-size:1.08rem;font-weight:700;}
    .ce-step span {background:#e2edf9;color:#255d91;border-radius:8px;padding:.3rem .55rem;font-size:.76rem;}
    .ce-result {background:white;border:1px solid #dce5ef;border-left:6px solid var(--accent);border-radius:14px;padding:1.15rem 1.4rem;margin:.4rem 0 1rem;box-shadow:0 4px 15px #172a450c;}
    .ce-result small {color:#52657a;font-weight:650;font-size:.82rem;}
    .ce-result strong {display:block;font-size:clamp(1.45rem,3vw,2.15rem);letter-spacing:-.025em;color:var(--accent);margin:.25rem 0;}
    .ce-result p {color:#475a6e;margin:0;font-size:.9rem;overflow-wrap:anywhere;}
    .ce-path {border-left:2px solid #b5cce4;padding:.3rem 0 .3rem .85rem;margin:.25rem .25rem .25rem .5rem;}
    .ce-path b {display:block;color:#20364e;font-size:.89rem;}
    .ce-path span {color:#53677d;font-size:.83rem;overflow-wrap:anywhere;}
    [data-testid="stMetric"] {background:white;border:1px solid #dce5ef;border-radius:12px;padding:.85rem 1rem;}
    [data-testid="stExpander"] {background:white;border-radius:10px;}
    [data-testid="stFileUploaderDropzone"] {border:1px dashed #b7cbe2;border-radius:12px;}
    [data-testid="stImage"] img {object-fit:contain;max-height:400px;width:auto;max-width:100%;border-radius:9px;}
    @media(max-width:600px){.block-container{padding:1.5rem .9rem;}.ce-hero{padding:1rem;}.ce-result{padding:1rem;}}
    /* Model 6 presentation refresh — scoped styles only */
    .stApp {background:linear-gradient(145deg,#f8fafc 0%,#edf3f9 100%);}
    [data-testid="stSidebar"] {background:linear-gradient(165deg,#112238,#1c344e);}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#b9cbdc;}
    .block-container {max-width:1320px;padding-top:2.2rem;}
    .ce-brand {border-bottom:1px solid #405773;padding-bottom:1.15rem;}
    .ce-brand strong {color:#fff;}
    .ce-hero {background:linear-gradient(110deg,#132a43,#234e73);border:0;box-shadow:0 9px 26px #18354c20;position:relative;overflow:hidden;padding:1.6rem 1.8rem;}
    .ce-hero h1 {color:#fff;}
    .ce-hero p {color:#d7e5f1;}
    .ce-kicker {color:#9ad9da;}
    .ce-step {margin-top:1.35rem;border-bottom:1px solid #d7e2ed;padding-bottom:.55rem;}
    .ce-step span {border-radius:6px;background:#dceaf5;color:#225781;}
    .ce-result {border-radius:14px;border-left:6px solid var(--accent);padding:1.35rem 1.6rem;}
    .ce-result strong {font-size:clamp(1.7rem,3vw,2.5rem);}
    [data-testid="stVerticalBlockBorderWrapper"] {background:#fff;border-radius:14px;box-shadow:0 3px 12px #17354b08;}
    [data-testid="stMetric"] {border-radius:14px;box-shadow:0 3px 12px #17354b08;}
    [data-testid="stExpander"] {border:1px solid #dce5ef;border-radius:12px;}
    [data-testid="stFileUploaderDropzone"] {background:#f1f6fb;border:1.5px dashed #b1c7dc;padding:1rem;}
    [data-testid="stMain"] button[kind="primary"]:not(:disabled) {background:#2463a0;border-color:#2463a0;box-shadow:0 3px 10px #2463a026;}
    [data-testid="stMain"] button:not(:disabled) {border-radius:9px;}
    .ce-progress {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:.4rem 0 1rem;}
    .ce-progress div {border:1px solid #d5e1ec;background:#fff;border-radius:9px;padding:.65rem .8rem;color:#617488;font-size:.83rem;font-weight:600;}
    .ce-progress .active {background:#e1edf8;color:#1d527f;border-color:#a7c8e5;}
    .ce-legend {display:flex;flex-wrap:wrap;gap:7px;margin:.4rem 0 .7rem;}
    .ce-legend span {display:inline-flex;align-items:center;gap:6px;padding:.28rem .55rem;background:#fff;border:1px solid #dce5ef;border-radius:7px;font-size:.8rem;color:#30465a;}
    .ce-dot {width:9px;height:9px;border-radius:3px;display:inline-block;flex-shrink:0;}
    .ce-floor {display:grid;grid-template-columns:minmax(80px,1fr) 2fr auto;gap:.65rem;align-items:center;border:1px solid #dce5ef;border-left:5px solid var(--floor-color);background:#fff;border-radius:8px;padding:.65rem .85rem;margin:.35rem 0;}
    .ce-floor b {color:#20364e;font-size:.87rem;overflow-wrap:anywhere;}
    .ce-floorbar {display:flex;height:15px;border-radius:4px;overflow:hidden;background:#e8edf2;}
    .ce-floor small {color:#53677d;font-size:.75rem;}
    .ce-path {border:1px solid #d6e2ed;border-left:4px solid #7da5c8;border-radius:9px;padding:.65rem .85rem;background:#f8fafc;margin:0;}
    .ce-path-end {border-left-color:var(--accent);background:#fff;}
    .ce-path-arrow {color:#7da5c8;text-align:center;font-size:1rem;line-height:1.2;}
    .ce-ring {width:142px;height:142px;display:grid;place-items:center;border-radius:50%;background:conic-gradient(#087f72 var(--pct),#dce5ef 0);margin:.4rem auto;}
    .ce-ring-center {width:114px;height:114px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex-direction:column;background:#fff;}
    .ce-ring-center strong {color:#183b57;font-size:1.55rem;}
    .ce-ring-center small {color:#52657a;font-size:.72rem;}
    @media(max-width:600px){.ce-progress div{padding:.45rem;font-size:.72rem;}.ce-hero{padding:1.2rem;}.ce-floor{grid-template-columns:1fr 1.5fr auto;padding:.5rem;}}
    </style>""",unsafe_allow_html=True)

def page_intro(page):
    name,sub={"1":("Eleman hasar sınıfı","Fotoğraf analizi · mühendislik girdileri · eleman kaydı"),"2":("Doğruluk ve performans","Tekli ve toplu test · gerçek etiketlerle karşılaştırma"),"3":("Bina hasar sınıfı","Kategori 1 · dış ve iç inceleme · karar özeti")}[page]
    st.markdown(f'<div class="ce-hero"><div class="ce-kicker">MODEL 06 &nbsp; / &nbsp; {esc(page)} OF 3</div><h1>{esc(name)}</h1><p>{esc(sub)}</p></div>',unsafe_allow_html=True)
    tabs = [("1","Eleman hasarı"),("2","Doğruluk"),("3","Bina hasarı")]
    nav = "".join(f'<div class="{"active" if key == page else ""}">{esc(label)}</div>' for key,label in tabs)
    st.markdown(f'<div class="ce-progress">{nav}</div>',unsafe_allow_html=True)
    st.caption("CE491 Bitirme Projesi • Araştırma prototipi; resmî hasar veya güvenli kullanım kararı değildir.")

def step_label(number,label):
    st.markdown(f'<div class="ce-step"><span>{esc(number)}</span>{esc(label)}</div>',unsafe_allow_html=True)

def result_card(label,value,grade=None,detail=""):
    accent=PALETTE.get(grade,"#285e92")
    st.markdown(f'<div class="ce-result" style="--accent:{accent}"><small>{esc(label)}</small><strong>{esc(value)}</strong><p>{esc(detail)}</p></div>',unsafe_allow_html=True)

def grade_chart(counts):
    grades=list("OABCD")
    frame=pd.DataFrame({"Sınıf":grades,"Eleman":[int(counts.get(g,0)) for g in grades]})
    st.vega_lite_chart(frame,{"mark":{"type":"bar","cornerRadiusTopLeft":5,"cornerRadiusTopRight":5},"encoding":{"x":{"field":"Sınıf","type":"ordinal","sort":grades,"axis":{"title":None,"labelAngle":0}},"y":{"field":"Eleman","type":"quantitative","axis":{"tickMinStep":1}},"color":{"field":"Sınıf","type":"nominal","scale":{"domain":grades,"range":[PALETTE[g] for g in grades]},"legend":None},"tooltip":[{"field":"Sınıf"},{"field":"Eleman"}]},"height":185},use_container_width=True)
    st.caption("Tüm binadaki benzersiz, doğrulanmış elemanların dağılımı; kritik kat sayımı ayrı yapılır.")

def accuracy_chart(correct,total):
    if total<=0:return
    pct=100*correct/total
    st.markdown(f'<div class="ce-ring" style="--pct:{pct:.4f}%"><div class="ce-ring-center"><strong>%{pct:.2f}</strong><small>Test başarı oranı</small></div></div>',unsafe_allow_html=True)
    frame=pd.DataFrame({"Sonuç":["Doğru","Yanlış / sonuç yok"],"Adet":[correct,total-correct]})
    st.vega_lite_chart(frame,{"mark":{"type":"bar","cornerRadiusEnd":4},"encoding":{"y":{"field":"Sonuç","type":"nominal","sort":["Doğru","Yanlış / sonuç yok"],"axis":{"title":None}},"x":{"field":"Adet","type":"quantitative","scale":{"domain":[0,total]},"axis":{"tickMinStep":1}},"color":{"field":"Sonuç","type":"nominal","scale":{"domain":["Doğru","Yanlış / sonuç yok"],"range":["#087f72","#b42336"]},"legend":None},"tooltip":[{"field":"Sonuç"},{"field":"Adet"}]},"height":105},use_container_width=True)

def decision_path(cat,external_result,internal,out):
    steps=[("Bina kapsamı",{"KATEGORI_1":"Kategori 1","KATEGORI_2":"Kategori 2","EKSIK":"Bilgi eksik","SINIR_INCELEME":"Sınır incelemesi","KAPSAM_DISI":"Kapsam dışı"}.get(cat,cat)),("Dış inceleme",external_result.get("reason","—"))]
    if internal:
        steps.append(("İç inceleme",f"En hasarlı kat: {internal.get('critical_floor') or 'Belirlenmedi'}"))
        if "vertical_C" in out: steps.append(("Düşey taşıyıcılar",f"C: {out['vertical_C']} · D: {out['vertical_D']}"))
    steps.append(("Karar",out.get("grade") or "Sınıf atanmadı"))
    blocks=[]
    accent=PALETTE.get(out.get("grade"),"#285e92")
    for i,(label,value) in enumerate(steps):
        last=i==len(steps)-1
        css="ce-path ce-path-end" if last else "ce-path"
        blocks.append(f'<div class="{css}" style="--accent:{accent}"><b>{esc(label)}</b><span>{esc(value)}</span></div>')
        if not last:blocks.append('<div class="ce-path-arrow">↓</div>')
    st.markdown("".join(blocks),unsafe_allow_html=True)
    st.caption("Yalnızca mevcut karar motorunun ulaştığı aşamalar gösterilir.")


def grade_legend():
    parts=[]
    for g in "OABCD":
        parts.append(f'<span><i class="ce-dot" style="background:{PALETTE[g]}"></i>{g} sınıfı</span>')
    st.markdown('<div class="ce-legend">'+"".join(parts)+'</div>',unsafe_allow_html=True)


def floor_overview(df, key):
    """Read-only display of already aggregated, reviewed element records."""
    if df.empty:return
    grades=list("OABCD")
    floor_labels=list(sorted(df["floor"].astype(str).unique()))
    st.markdown("**Kat bazında kayıtlı hasar dağılımı**")
    grade_legend()
    blocks=[]
    for floor in reversed(floor_labels):
        subset=df[df["floor"].astype(str)==floor]
        counts=subset["confirmed_grade"].value_counts().reindex(grades,fill_value=0)
        total=int(counts.sum())
        if total<=0:continue
        highest=next(g for g in reversed(grades) if int(counts[g])>0)
        segments="".join(f'<span title="{g}: {int(counts[g])}" style="width:{100*int(counts[g])/total:.5f}%;background:{PALETTE[g]}"></span>' for g in grades if int(counts[g])>0)
        blocks.append(f'<div class="ce-floor" style="--floor-color:{PALETTE[highest]}"><b>Kat {esc(floor)}</b><div class="ce-floorbar">{segments}</div><small>{total} eleman</small></div>')
    st.markdown("".join(blocks),unsafe_allow_html=True)
    st.caption("Şematik kayıt görünümü; fiziksel kat sırası veya kat hasar sınıfı değildir. Kayıt olmayan katlar hakkında sonuç çıkarılmaz.")
    with st.expander("Seçilen katın elemanlarını görüntüle"):
        chosen=st.selectbox("Görüntülenecek kat (yalnızca görsel filtre)",floor_labels,key=key)
        filtered=df[df["floor"].astype(str)==chosen]
        st.dataframe(filtered[["element_code","element_type","confirmed_grade"]].rename(columns={"element_code":"Eleman kodu","element_type":"Eleman tipi","confirmed_grade":"Doğrulanmış sınıf"}),hide_index=True)
        st.caption("Bu filtre, hesapta kullanılan en hasarlı kat seçimini değiştirmez.")


def confusion_heatmap(matrix):
    """Render the same matrix already computed by the test report."""
    rows=[]
    for actual in matrix.index:
        for predicted in matrix.columns:
            rows.append({"Gerçek":str(actual),"Tahmin":str(predicted),"Adet":int(matrix.loc[actual,predicted])})
    frame=pd.DataFrame(rows)
    order=[str(x) for x in matrix.index]
    top=max(1,int(frame["Adet"].max()))
    axes={"x":{"field":"Tahmin","type":"ordinal","sort":order,"axis":{"labelAngle":0,"title":"Tahmin edilen sınıf"}},"y":{"field":"Gerçek","type":"ordinal","sort":order,"axis":{"title":"Gerçek sınıf"}}}
    st.vega_lite_chart(frame,{"layer":[{"mark":{"type":"rect","cornerRadius":3},"encoding":{**axes,"color":{"field":"Adet","type":"quantitative","scale":{"domain":[0,top],"range":["#e9eff6","#2463a0"]},"legend":None},"tooltip":[{"field":"Gerçek"},{"field":"Tahmin"},{"field":"Adet"}]}},{"mark":{"type":"text","fontSize":13},"encoding":{**axes,"text":{"field":"Adet","type":"quantitative"},"color":{"condition":{"test":f"datum.Adet > {top*0.55}","value":"#ffffff"},"value":"#17283f"}}}],"height":260},use_container_width=True)
    st.caption("Mevcut test matrisinin görsel karşılığı; yalnızca işlem gören örnekler.")
