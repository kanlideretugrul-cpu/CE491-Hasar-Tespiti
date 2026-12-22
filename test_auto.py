import unittest
from auto_rules import assess

def no():
    raise AssertionError('Unexpected measurement call')

def d(label,score=.79):
    return {'class':label,'confidence':score}

def card(a,b):
    return dict(olcum_adayi_uygun=True,kart_tahmin_mm=a,maske_kesit_mm=b,olcek_mm_px=.05)
class TestFlow(unittest.TestCase):
    def test_manual(self):
        for w,g in [(.3,'A'),(.5,'A'),(.6,'B'),(3,'B'),(3.1,'C')]:
            self.assertEqual(assess('B',[],w,no,no)['nihai_sinif'],g)
    def test_d(self):
        for tag in ['core_crushing','rebar_fracture']:
            self.assertEqual(assess('A',[d(tag)],.3,no,no)['nihai_sinif'],'D')
    def test_buckling(self):
        for visual,g in [('D','D'),('C','C'),('B','C'),('O','C')]:
            self.assertEqual(assess(visual,[d('rebar_buckling',.296)],None,no,no)['nihai_sinif'],g)
    def test_exposure(self):
        self.assertEqual(assess('A',[d('exposed_rebar')],.3,no,no)['nihai_sinif'],'B')
    def test_support(self):
        self.assertEqual(assess('A',[],None,lambda:card(.3,.32),no)['nihai_sinif'],'A')
        self.assertEqual(assess('B',[],None,lambda:card(.7,.72),no)['nihai_sinif'],'B')
    def test_inconsistent(self):
        self.assertEqual('A',assess('A',[],None,lambda:card(.36,.51),no)['nihai_sinif'])
        self.assertEqual('A',assess('B',[],None,lambda:card(.3,.31),no)['nihai_sinif'])
    def test_no_scale(self):
        self.assertEqual('O',assess('O',[],None,lambda:None,lambda:dict(segment_catlak_adayi=True))['nihai_sinif'])
