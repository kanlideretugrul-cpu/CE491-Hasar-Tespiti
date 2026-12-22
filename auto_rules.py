"""One shared decision path for the interactive page and accuracy tests."""
from decision_r2 import band,card_check

PRIORITY = (
    'core_crushing', 'rebar_fracture', 'rebar_buckling', 'cover_crushing',
    'exposed_rebar', 'cover_spalling', 'concrete_crack',
)
# Additional explicit findings are supported by the rules, not emitted by the 7-class weights.
EXTRA_D = ('permanent_axial_shortening','permanent_shear_deformation','rebar_buckling_severe')
DAMAGE_B = {'cover_crushing','exposed_rebar','cover_spalling'}

def primary_label(labels):
    for label in PRIORITY:
        if label in labels:
            return label
        if label == 'rebar_fracture':
            for extra in EXTRA_D:
                if extra in labels:
                    return extra
        if label == 'rebar_buckling' and 'rebar_buckling_mild' in labels:
            return 'rebar_buckling_mild'
    return None

def assess(raw,rows,width,card,pixel,*,votes=(),ab_votes=()):
    def pick(allowed,default):
        # Same validation order as majority() for tied votes.
        valid=[v for v in votes if v in allowed]
        return max(valid,key=valid.count) if valid else default
    original=raw
    labels={d['class'] for d in rows}
    out=dict(ham_tahmin=raw,girilen_mm=width,catlak_analizi='Atlandı',kullanilan_mm=None)
    def done(g,reason,source,review=False):
        out.update(nihai_sinif=g,gerekce=reason,kaynak=source,kontrol=review or g is None or original!=raw)
        return out
    lead=primary_label(labels)
    out['oncelikli_etiket']=lead
    crack=lead=='concrete_crack'
    score=max((d['confidence'] for d in rows if d['class']==lead),default=0)
    out['oncelikli_skor']=score if lead else None
    if lead in ('core_crushing','rebar_fracture',*EXTRA_D):
        return done('D','Ağır hasar adayı. Çatlak ölçümü atlandı. Sahada doğrulayın.','YOLO',True)
    if lead in ('rebar_buckling','rebar_buckling_mild'):
        if lead=='rebar_buckling_mild' or 'rebar_buckling_mild' in labels:
            return done('C','Çok hafif burkulma bildirildi. Çatlak ölçümü atlandı.','YOLO',True)
        g='D' if raw=='D' else 'C'
        return done(g,'Burkulma şiddeti ölçülmedi. Görsel destekle ön sınıf verildi. Burkulma ve etriye aralığını sahada kontrol edin.','YOLO ve MRDenseNet',True)
    if lead in DAMAGE_B:
        if width is not None:
            if not band(width):
                raise ValueError('Genişliği pozitif girin veya boş bırakın.')
            out['kullanilan_mm']=width
            if band(width)=='C':
                return done('C','Kabuk veya donatı bulgusuna ek olarak girilen genişlik 3 mm üzerinde. Otomatik ölçüm atlandı.','YOLO ve manuel ölçüm',True)
        return done('B','Kabuk veya açık donatı bulgusu öncelikli. Otomatik çatlak ölçümü atlandı. Sahada doğrulayın.','YOLO',True)
    if not crack and raw=='D':
        return done('D','Görsel model ağır hasar öngörüyor. Çatlak analizi atlandı.','MRDenseNet',True)
    if not crack and raw not in ('O','A','B','C','D'):
        if width is None:
            return done(None,'Görsel çoğunluk yapısal sınıf önermedi. Sıva olasılığını kontrol edin.','MRDenseNet')
        raw=pick('OABCD','A')
    if width is not None:
        g=band(width)
        if not g:raise ValueError('Genişliği pozitif girin veya boş bırakın.')
        out['kullanilan_mm']=width
        conflict=raw not in list('OABCD') or 'OABCD'.index(raw)>'OABCD'.index(g)
        return done(g,'Girilen çatlak genişliği esas alındı.'+(' Ek hasarı yerinde kontrol edin.' if conflict else ''),'Manuel ölçüm',conflict or (crack and score<.50))

    def crack_estimate(reason):
        # Pixel counts have no physical unit. Never manufacture a millimetre measurement.
        g=raw if raw in ('A','B') else pick('AB',None)
        if g:
            return done(g,reason+' A ve B arasındaki görsel oylar kullanıldı. Genişliği yerinde ölçün.','YOLO ve görsel oylar',True)
        if ab_votes.count('A')!=ab_votes.count('B'):
            g='A' if ab_votes.count('A')>ab_votes.count('B') else 'B'
            return done(g,reason+' Görsel modellerin A ve B skorları karşılaştırıldı. Genişliği sahada doğrulayın.','YOLO ve A–B karşılaştırması',True)
        g='B' if raw in ('C','D') else 'A'
        return done(g,reason+' A veya B yönünde oy yok. Geçici varsayım kullanıldı. Genişliği ve ek hasarı yerinde doğrulayın.','YOLO · ölçümsüz varsayım',True)
    def check_o(detail,reason):
        # A pixel, patch or weak box alone is not sufficient evidence.
        sd=bool(detail.get('sdnet_catlak_adayi'))
        seg=bool(detail.get('segment_catlak_adayi'))
        grade=pick('AB',None)
        corroborated=sd and seg and (grade is not None)
        if corroborated:
            return done(grade or 'A', reason+' İki çatlak modülü ve ek görsel bulgu çatlak yönünde. Genişliği yerinde ölçün.',
                        'SDNET, DeepCrack ve görsel destek',True)
        return done('O',reason+' Çatlak adayı görsel O tahminiyle çelişiyor. O tahmini hasarsızlığı kanıtlamaz. Yerinde kontrol edin.',
                    'MRDenseNet ve çatlak kontrolü',True)
    def fallback(reason):
        if crack:return crack_estimate(reason)
        signal=bool('concrete_crack' in labels or c.get('segment_catlak_adayi') or c.get('sdnet_catlak_adayi') or band(c.get('kart_tahmin_mm')))
        if raw=='O' and signal:
            return check_o(c,reason)
        return done(raw,reason+' Görsel tahmin korundu.','MRDenseNet',True)
    try:
        c=card()
    except ValueError as exc:
        out['kart_uyari']=str(exc)
        c=None
    if c is not None:
        out.update(_detail=c,catlak_analizi='ArUco',kenar_mm=c.get('kart_tahmin_mm'),maske_mm=c.get('maske_kesit_mm'))
        if c.get("yontem")=="subpixel":
            out.update(profil_medyan_mm=c.get("profil_medyan_mm"),kesit_sayisi=c.get("kesit_sayisi"),
                       tarama_payi_mm=c.get("tarama_payi_mm"),sinir_yakin=c.get("sinir_yakin"))
            w=c.get("kart_tahmin_mm")
            if not c.get("olcum_adayi_uygun") or not band(w):
                return fallback("Ölçüm için yeterli kesit yok. Daha yakın çekin veya ölçüm girin.")
            if c.get("sinir_yakin",True):
                return fallback("Ölçüm sınıf sınırına yakın. Genişliği doğrulayın.")
        else:
            w=card_check(c)
        if w:
            out['kullanilan_mm']=w
            if crack:
                return done(band(w),'Kart ölçümü esas alındı. Genişliği yerinde doğrulayın.','YOLO ve ArUco',raw!=band(w) or score<.50)
            if raw==band(w):
                return done(raw,'Ölçüm kalite kontrolünü geçti. MRDenseNet aynı sınıfı önerdi.','ArUco ve MRDenseNet')
            return done('C' if raw=='C' else band(w),'Kart ölçümü ve görsel tahmin uyuşmuyor. Genişliği sahada doğrulayın.','ArUco ve görsel kontrol',True)
        return fallback('Kart ölçümleri tutarsız. Genişliği doğrulayın.')
    p=pixel()
    out.update(_detail=p,catlak_analizi='Piksel')
    if crack:return crack_estimate('Fiziksel ölçek yok. Piksel analizi yapıldı.')
    if raw=='O' and (p['segment_catlak_adayi'] or p['sdnet_catlak_adayi'] or 'concrete_crack' in labels):
        return check_o(p,'Ölçek yok.')
    return done(raw,'Kullanılabilir ölçek yok. Yalnız görsel model tahmini.','MRDenseNet',True)
