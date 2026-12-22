import unittest
from model5_ab import advise,estimate
from auto_rules import assess

class TestAdvisory(unittest.TestCase):
    def case(self,raw="A",rows=None,width=None,card=None,positive=True,score=.34):
        rows=rows or []
        result=assess(raw,rows,width,lambda:card,lambda:dict(segment_catlak_adayi=positive,sdnet_catlak_adayi=False))
        before=result.copy()
        def run():
            if score is None:self.fail("Unexpected M5 invocation")
            return score
        extra=advise(result,rows,run)
        self.assertEqual(before,result)
        self.assertFalse(result.keys() & extra.keys())
        return extra
    def test_eligible(self):
        for grade,val,expected in [('A',.5,'uyumlu'),('B',.5001,'uyumlu'),('A',3,'uyuşmazlık'),('B',.4,'uyuşmazlık'),('A',3.1,'kapsam dışı')]:
            r=self.case(grade,score=val)
            self.assertEqual(r['model5_durum'],expected)
            self.assertIn(r['model5_ab'],('A','B',None))
    def test_skip(self):
        for raw in ['O','C','D','X']:self.case(raw,score=None)
        for label in ['cover_spalling','core_crushing','rebar_buckling','exposed_rebar','rebar_fracture']:
            self.case(rows=[dict(**{'class':label},confidence=.8)],score=None)
        self.case(width=.3,score=None)
        self.case(positive=False,score=None)
        for near in (True,False):
            self.case(card=dict(yontem='subpixel',olcum_adayi_uygun=True,sinir_yakin=near,kart_tahmin_mm=.31),score=None)
    def test_unusable(self):
        self.assertEqual(self.case(score=float('nan'))['model5_durum'],'kullanılamadı')
