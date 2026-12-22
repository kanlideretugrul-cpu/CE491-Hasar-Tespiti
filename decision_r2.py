from math import isfinite

def band(w):
    if w is None or not isfinite(w) or w<=0:
        return None
    return 'A' if w<=.5 else 'B' if w<=3 else 'C'

def card_check(c):
    if not c or not c.get('olcum_adayi_uygun'):
        return None
    a,b=c.get('kart_tahmin_mm'),c.get('maske_kesit_mm')
    px=c.get('olcek_mm_px')
    if not band(a) or band(a)!=band(b) or not px or not isfinite(px) or px<=0 or abs(a-b)>px:
        return None
    return a

def conflict(grade,main,card=None,error=None):
    return grade=='O' and bool(error or any(
        d and (d.get('sdnet_catlak_adayi') or d.get('segment_catlak_adayi'))
        for d in (main,card)))
