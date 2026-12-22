"""Shared server-side Supabase storage. Never expose keys to clients or logs."""
import json
from urllib.parse import urlparse
from uuid import uuid4
import requests
import streamlit as st

BUCKET = "ce491-private-v4"

def gate():
    # The deployment operator must restrict access in Streamlit Cloud.
    # This flag is a configuration acknowledgement, not authentication.
    try:
        url = str(st.secrets["SUPABASE_URL"]).rstrip("/")
        key = str(st.secrets.get("SUPABASE_SECRET_KEY","") or st.secrets.get("SUPABASE_SERVICE_ROLE_KEY",""))
        parsed = urlparse(url)
        if parsed.scheme!="https" or not parsed.hostname or not parsed.hostname.endswith(".supabase.co") or not key:
            raise ValueError("Invalid configuration")
        if st.secrets.get("CE491_PRIVATE_APP_CONFIRMED",False) is not True:
            st.warning("Ortak depo kapalı. Streamlit erişimini özel yapın ve Secrets onayını ekleyin.")
            return False
    except Exception:
        st.info("Ortak depo henüz yapılandırılmadı; fotoğraf analizi ve test kullanılabilir.")
        return False
    return True

def call(method,path,**kwargs):
    url=str(st.secrets["SUPABASE_URL"]).rstrip("/")
    key=str(st.secrets.get("SUPABASE_SECRET_KEY","") or st.secrets.get("SUPABASE_SERVICE_ROLE_KEY",""))
    headers={"apikey":key,**kwargs.pop("headers",{})}
    if not key.startswith("sb_secret_"):
        headers["Authorization"]="Bearer "+key
    try:
        response=requests.request(method,url+path,headers=headers,timeout=45,**kwargs)
    except requests.RequestException as exc:
        # Never expose request URLs, headers or raw exception text to visitors.
        if isinstance(exc,requests.exceptions.SSLError):
            msg="Supabase TLS sertifikası doğrulanamadı."
        elif isinstance(exc,requests.exceptions.Timeout):
            msg="Supabase bağlantısı zaman aşımına uğradı."
        elif isinstance(exc,requests.exceptions.InvalidHeader):
            msg="Supabase anahtarının biçimini kontrol edin."
        elif any(t in str(exc).lower() for t in ("nameresolutionerror","failed to resolve","name or service not known","getaddrinfo","name resolution")):
            msg="Supabase adresi DNS üzerinden çözülemedi. Projenin aktif olduğunu ve SUPABASE_URL değerini kontrol edin."
        elif isinstance(exc,requests.exceptions.ConnectionError):
            msg="Supabase sunucusuna bağlantı kurulamadı. Proje durumunu ve adresini kontrol edin."
        else:
            msg="Supabase isteği gönderilemedi."
        raise RuntimeError(msg) from None
    if not response.ok:
        raise RuntimeError(f"Depo isteği başarısız (HTTP {response.status_code}). Şema ve yetkiyi kontrol edin.")
    return response

def get_rows(table,building_id=None):
    rows=[]
    while True:
        params={"select":"*","order":"created_at.asc,id.asc","limit":500,"offset":len(rows)}
        if building_id:
            params["building_id"]="eq."+str(building_id)
        part=call("GET","/rest/v1/"+table,params=params).json()
        rows.extend(part)
        if len(part)<500:
            return rows

def insert(table,row):
    return call("POST","/rest/v1/"+table,json=row,headers={"Prefer":"return=representation"}).json()[0]

def check_bucket():
    info=call("GET",f"/storage/v1/bucket/{BUCKET}").json()
    if info.get("id")!=BUCKET or info.get("public") is not False:
        raise RuntimeError("Özel fotoğraf deposu doğrulanamadı. Yükleme durduruldu.")


def check_connection():
    check_bucket()
    for table, fields in (
        ("ce491_buildings_v4","id,name,created_at"),
        ("ce491_elements_v4","id,building_id,floor,element_code,element_type,confirmed_grade,image_hash,photo_path,payload,created_at"),
        ("ce491_assessments_v4","id,building_id,payload,created_at"),
    ):
        response=call("GET","/rest/v1/"+table,params={"select":fields,"limit":0})
        if not isinstance(response.json(),list):
            raise RuntimeError("Tablo okuma kontrolü başarısız.")


def get_photo(path):
    return call("GET",f"/storage/v1/object/authenticated/{BUCKET}/{path}").content


def photo_key(data):
    from hashlib import sha256
    return "arsiv/"+sha256(data).hexdigest()


def archive_photo(data):
    """Store a validated original without creating a graded element."""
    from PIL import Image
    import io
    with Image.open(io.BytesIO(data)) as image:
        mime=Image.MIME.get(image.format,"application/octet-stream")
    path=photo_key(data)
    try:
        call("POST",f"/storage/v1/object/{BUCKET}/{path}",data=data,
             headers={"Content-Type":mime,"x-upsert":"false"})
    except RuntimeError as exc:
        # A duplicate or a timeout can mean the file already exists.
        try:
            stored=get_photo(path)
        except RuntimeError:
            raise exc from None
        if stored!=data:
            raise RuntimeError("Arşivdeki dosya doğrulanamadı.") from None
    return path


def save_reviewed(building_id,items):
    """Insert only explicitly reviewed photos. Report each result independently."""
    from building_rules import GRADES,TYPES,aggregate
    if not building_id:
        raise ValueError("Bina seçin.")
    existing=get_rows("ce491_elements_v4",building_id)
    outcomes={}
    for item in items:
        if not item.get("confirmed"):
            continue
        number=item["number"]
        try:
            floor,code=item["floor"].strip(),item["code"].strip()
            grade,typ=item["grade"],item["type"]
            if not floor or not code or grade not in GRADES or typ not in TYPES:
                raise ValueError("Kat, kod, tip ve doğrulanan sınıf gerekli.")
            if not item.get("hash") or not item.get("path") or item["path"]!=photo_key(item["data"]):
                raise ValueError("Önce fotoğraf arşivini doğrulayın.")
            if any(r["image_hash"]==item["hash"] for r in existing):
                raise ValueError("Bu fotoğraf binada zaten kayıtlı. Mevcut kayıt değiştirilmedi.")
            payload={k:v for k,v in item["result"].items() if not k.startswith("_")}
            payload.update(filename=item["name"],model_version="Model6_2",reviewed=True,
                           confirmed_grade=grade,corrected=grade!=payload.get("nihai_sinif"))
            row=dict(id=str(uuid4()),building_id=building_id,floor=floor,element_code=code,
                     element_type=typ,confirmed_grade=grade,image_hash=item["hash"],
                     photo_path=item["path"],payload=json.loads(json.dumps(payload,default=str)))
            aggregate(existing+[row])
            saved=insert("ce491_elements_v4",row)
            if saved.get("id")!=row["id"] or saved.get("confirmed_grade")!=grade:
                raise RuntimeError("Kayıt doğrulanamadı. Bina listesini kontrol edin.")
            existing.append(row)
            outcomes[number]=(True,f"{floor} / {code} · {typ} · {grade} kaydedildi.")
        except (RuntimeError,ValueError) as exc:
            outcomes[number]=(False,str(exc))
    return outcomes
