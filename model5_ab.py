"""Model 5 provides an advisory A/B comparison only. Never assign a grade."""
from pathlib import Path
from functools import lru_cache
import io, hashlib
import numpy as np

@lru_cache(maxsize=1)
def weights():
    path=Path(__file__).with_name("model5_width.npz")
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!="257308da61a3a304d6802a9db49ad39d3db29464b764dc7da3f3b3cebe2b8ed2":
        raise ValueError("Model 5 sürüm uyumsuzluğu")
    with np.load(io.BytesIO(data),allow_pickle=False) as f:
        return dict(f)

def estimate(vector):
    m=weights()
    x=np.asarray(vector,dtype=float).reshape(1280)
    length=np.linalg.norm(x)
    if not np.isfinite(length) or length<=0:raise ValueError("Geçersiz özellikler")
    y=(x/length)@m["coef"]+m["bias"]
    if m["log"]:y=np.exp(y)
    return float(np.clip(y,m["low"],m["high"]))

def advise(r,rows,run):
    def status(value,grade=None):
        return dict(model5_durum=value,model5_ab=grade)
    raw=r["ham_tahmin"]
    if (raw not in ("A","B") or r["nihai_sinif"]!=raw or r["girilen_mm"] is not None
        or r["catlak_analizi"]!="Piksel" or r["kullanilan_mm"] is not None
        or any(d["class"]!="concrete_crack" for d in rows)):
        return status("devre dışı")
    detail=r.get("_detail") or {}
    if not (detail.get("segment_catlak_adayi") or detail.get("sdnet_catlak_adayi") or rows):
        return status("çatlak adayı yok")
    try:
        value=run()
        if not np.isfinite(value) or value<=0:raise ValueError
    except (OSError,ValueError,KeyError,TypeError):
        return status("kullanılamadı")
    if value>3:return status("kapsam dışı")
    ab="A" if value<=.5 else "B"
    return status("uyumlu" if raw==ab else "uyuşmazlık",ab)
