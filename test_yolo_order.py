import unittest
from itertools import combinations
from auto_rules import assess, PRIORITY
from test_auto import d, no, card

class YoloOrder(unittest.TestCase):
    def test_all_combinations(self):
        expected=dict(core_crushing='D',rebar_fracture='D',rebar_buckling='C',
                      cover_crushing='B',exposed_rebar='B',cover_spalling='B',concrete_crack='A')
        self.assertEqual(tuple(expected),PRIORITY)
        for n in range(1,8):
            for labels in combinations(expected,n):
                if labels==('concrete_crack',):continue
                rows=[d(tag,.26 if tag==labels[0] else .94) for tag in reversed(labels)]
                for order in (rows,rows[::-1]):
                    r=assess('A',order,None,no,no)
                    self.assertEqual((r['oncelikli_etiket'],r['nihai_sinif'],r['catlak_analizi']),
                                     (labels[0],expected[labels[0]],'Atlandı'))
                    self.assertTrue(r['kontrol'])
    def test_crack_vs_d(self):
        calls=[]
        def pixel():
            calls.append('p')
            return dict(segment_catlak_adayi=True,sdnet_catlak_adayi=False)
        r=assess('D',[d('concrete_crack',.258)],None,lambda:None,pixel,votes='DDD',ab_votes=['A','A','B'])
        self.assertEqual((r['nihai_sinif'],r['kontrol'],r['kullanilan_mm'],calls),('A',True,None,['p']))
    def test_buckling(self):
        for label,g in [('rebar_buckling_mild','C'),('rebar_buckling_severe','D')]:
            r=assess('D',[d('concrete_crack'),d(label)],.3,no,no)
            self.assertEqual((r['nihai_sinif'],r['kullanilan_mm']),(g,None))
    def test_physical(self):
        for w,g in [(.3,'A'),(.5,'A'),(.501,'B'),(3,'B'),(3.1,'C')]:
            for manual in (True,False):
                r=assess('D',[d('concrete_crack')],w if manual else None,no if manual else lambda:card(w,w),no)
                self.assertEqual((r['nihai_sinif'],r['kullanilan_mm'],r['kontrol']),(g,w,True))
    def test_cover(self):
        for w,g in [(.3,'B'),(4,'C')]:
            r=assess('D',[d('cover_spalling'),d('concrete_crack')],w,no,no)
            self.assertEqual(r['nihai_sinif'],g)
