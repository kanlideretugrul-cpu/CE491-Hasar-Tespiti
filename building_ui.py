import json
from datetime import date
import pandas as pd
import streamlit as st
from building_rules import category, exterior, interior, aggregate, GRADES, TYPES
import project_storage as db
from dashboard_ui import result_card, step_label, grade_chart, decision_path, floor_overview

def building_select(key):
    buildings=db.get_rows("ce491_buildings_v4")
    names={b["id"]:b["name"] for b in buildings}
    return st.selectbox("Bina seç",list(names),index=None,format_func=names.get,key=key)

def add_building():
    with st.expander("Yeni bina oluştur"):
        with st.form("new_building"):
            name=st.text_input("Bina adı / benzersiz saha kodu")
            if st.form_submit_button("Bina oluştur"):
                if not name.strip(): st.error("Bina adı gerekli.")
                else:
                    db.insert("ce491_buildings_v4",{"name":name.strip()})
                    st.success("Bina kaydedildi.")
                    st.rerun()

def yesno(label,key):
    answer=st.radio(label,["Bilinmiyor","Hayır","Evet"],horizontal=True,key=key)
    return {"Bilinmiyor":None,"Hayır":False,"Evet":True}[answer]

def numeric(label,key):
    raw=st.text_input(label,key=key,placeholder="Ölçülmediyse boş bırak")
    if not raw.strip():return None
    value=float(raw.replace(",","."))
    from math import isfinite
    if not isfinite(value) or value<0:raise ValueError("Ölçümler negatif veya sonsuz olamaz.")
    return value

def show_building():
    add_building()
    bid=building_select("assessment_building")
    if not bid:return
    rows=db.get_rows("ce491_elements_v4",bid)
    st.caption("Sadece yetkili ve güvenli incelemede doğrulanan veriler kullanılmalıdır. Bu araç resmî karar vermez.")
    step_label("01","Bina kapsamı")
    system=st.selectbox("Taşıyıcı sistem",["Betonarme","Diğer"])
    a,b=st.columns(2)
    with a: area=numeric("Taban alanı (m²)","area_"+bid)
    with b: floors_raw=numeric("Serbest kat sayısı","floors_"+bid)
    special=yesno("İzolatör, sönümleyici, özel sistem veya endüstriyel yapı var mı?","special_"+bid)
    cat=category(area,floors_raw,system,special)
    st.caption("Kategori 1: taban alanı 600 m²'den küçük, en fazla 10 serbest kat. Üst kat alanı istisnası §2.2.2.1'e göre kontrol edilmelidir.")
    st.caption("Kapsam: "+{"KATEGORI_1":"Kategori 1","KATEGORI_2":"Kategori 2","EKSIK":"Bilgi eksik","SINIR_INCELEME":"Sınır incelemesi gerekli","KAPSAM_DISI":"Kapsam dışı"}.get(cat,cat))
    step_label("02","Dışarıdan inceleme")
    a,b=st.columns(2)
    with a:
        with st.container(border=True):
            st.markdown("**Göçme durumu**")
            full=yesno("Bina tamamen çökmüş mü?","full_"+bid)
            partial=yesno("Bir veya daha fazla katta göçme var mı?","partial_"+bid)
        with st.container(border=True):
            st.markdown("**Temel rijit dönmesi**")
            rotation=numeric("Farklı oturma kaynaklı rijit dönme (derece)","rotation_"+bid)
    with b:
        with st.container(border=True):
            st.markdown("**Kalıcı göreli kat ötelemesi**")
            drift=numeric("En büyük kalıcı göreli kat ötelemesi d/h (oran, ör. 0,01)","drift_"+bid)
            if drift is not None: st.metric("Öteleme oranı",f"%{drift*100:.2f}")
            st.caption("Eşikler: 0,01 ve 0,03")
        with st.container(border=True):
            st.markdown("**Üniform oturma**")
            settlement=numeric("Üniform oturma / kat yüksekliği h_u/h","settle_"+bid)
            blocked=yesno("Üniform oturma bina kullanımını engelliyor mu?","blocked_"+bid)
    unsafe=yesno("İç inceleme tehlikeli mi?","unsafe_"+bid)
    inputs=dict(full=full,partial=partial,drift=drift,rotation=rotation,settlement=settlement,blocked=blocked,unsafe=unsafe)
    out=exterior(**inputs)
    external_result=dict(out)
    internal={}
    if cat not in ("KATEGORI_1","KATEGORI_2") and out["grade"]:
        out={"grade":None,"reason":"Kapsam doğrulanmadı; dış hasar bulgusu: "+out["reason"]}
    elif out.get("interior"):
        if cat!="KATEGORI_1":
            out={"grade":None,"reason":"Kategori 1 içeriden inceleme kapsamı sağlanmadı."}
        else:
            step_label("03","İçeriden inceleme ve eleman envanteri")
            elements=aggregate(rows)
            df=pd.DataFrame(elements)
            if len(df):
                counts=df.confirmed_grade.value_counts().reindex(GRADES,fill_value=0)
                a,b,c=st.columns(3)
                a.metric("Benzersiz eleman",len(df))
                b.metric("C sınıfı",int(counts["C"]))
                c.metric("D sınıfı",int(counts["D"]))
                grade_chart(counts)
                floor_overview(df,"view_floor_"+bid)
                st.dataframe(df[["floor","element_code","element_type","confirmed_grade"]].rename(columns={"floor":"Kat","element_code":"Eleman kodu","element_type":"Eleman tipi","confirmed_grade":"Doğrulanmış sınıf"}),hide_index=True)
                with st.expander("Kat ve eleman türüne göre ayrıntılar"):
                    st.dataframe(pd.crosstab([df.floor,df.element_type],df.confirmed_grade).reindex(columns=GRADES,fill_value=0))
                critical=st.selectbox("Uzman tarafından belirlenen en hasarlı kat",sorted(df.floor.unique()),index=None,key="critical_"+bid)
                st.download_button("Eleman listesini indir",df.to_csv(index=False).encode("utf-8-sig"),"elemanlar.csv")
            else:
                critical=None
                st.info("Bu binaya henüz eleman kaydedilmemiş.")
            complete=st.checkbox("Tüm taşıyıcı sistemler, merdivenler ve en hasarlı kat değerlendirilmiştir; kayıtlar eksiksizdir.",key="complete_"+bid)
            nonstructural=yesno("Taşıyıcı olmayan elemanlarda deprem hasarı var mı?","nonstructural_"+bid)
            permit_known=st.checkbox("Yapı ruhsat tarihi biliniyor",key="permit_known_"+bid)
            permit=st.date_input("İnşaat ruhsat tarihi",value=None,min_value=date(1900,1,1),max_value=date.today(),key="permit_"+bid) if permit_known else None
            law=yesno("4708 sayılı Yapı Denetimi Kanunu kapsamında mı?","law_"+bid)
            internal=dict(critical_floor=critical,complete=complete,nonstructural=nonstructural,permit_date=permit,law4708=law)
            out=interior(rows,**internal)
    step_label("04","Bina hasar sınıfı ve karar özeti")
    result_card("Araştırma amaçlı bina hasar tahmini",out.get("grade") or "Sınıf atanmadı",out.get("grade"),out["reason"])
    left,right=st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("**Karar akışı**")
            decision_path(cat,external_result,internal,out)
    with right:
        with st.container(border=True):
            st.markdown("**Değerlendirme özeti**")
            st.write("Taban alanı:",f"{area:g} m²" if area is not None else "—")
            st.write("Serbest kat:",f"{floors_raw:g}" if floors_raw is not None else "—")
            st.write("Fotoğraf kaydı:",len(rows))
            if out.get("critical_floor") is not None: st.write("En hasarlı kat:",out["critical_floor"])
            if "vertical_C" in out: st.write("C / D düşey eleman:",f"{out['vertical_C']} / {out['vertical_D']}")
            st.caption("CE491 · Araştırma raporu; resmî belge değildir.")
    st.caption("Kaynak: EK-1, §2.2.1–2.2.2.1, Şekil 2.8. Bina kullanım veya giriş izni değildir.")
    reviewed=st.checkbox("Girdileri ve karar gerekçesini kontrol ettim.",key="review_building_"+bid)
    if st.button("Bina değerlendirmesini kaydet",disabled=not reviewed):
        payload=json.loads(json.dumps(dict(category=cat,area=area,free_floors=floors_raw,system=system,special=special,exterior=inputs,interior=internal,result=out,element_snapshot=rows),default=str))
        db.insert("ce491_assessments_v4",{"building_id":bid,"payload":payload})
        st.success("Değerlendirme ve kullanılan kayıtların anlık kopyası kaydedildi.")
    with st.expander("Kayıtlı bina değerlendirmeleri"):
        history=db.get_rows("ce491_assessments_v4",bid)
        if history:
            st.dataframe(pd.DataFrame([{"Tarih":r["created_at"],"Sonuç":r["payload"]["result"].get("grade"),"Gerekçe":r["payload"]["result"]["reason"]} for r in history]),hide_index=True)
            st.download_button("Bina değerlendirmelerini indir",json.dumps(history,ensure_ascii=False,indent=2).encode("utf-8"),"bina_degerlendirmeleri.json")
        else:st.caption("Henüz değerlendirme yok.")
