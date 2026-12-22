import unittest
from auto_rules import assess
from test_auto import d,no
class EvidenceTests(unittest.TestCase):
    def crack(self,sd,seg,votes='OOO',rows=()):
        return assess('O',rows,None,lambda:None,lambda:dict(sdnet_catlak_adayi=sd,segment_catlak_adayi=seg),votes=votes)
    def test_one_signal(self):
        for pair in [(True,False),(False,True)]:
            r=self.crack(*pair,votes='OOA')
            self.assertEqual(r['nihai_sinif'],'O')
            self.assertTrue(r['kontrol'])
    def test_joint_without_support(self):
        self.assertEqual(self.crack(True,True)['nihai_sinif'],'O')
    def test_joint_supported(self):
        self.assertEqual(self.crack(True,True,'OOB')['nihai_sinif'],'B')
        self.assertEqual(self.crack(True,True,rows=[d('concrete_crack')])['nihai_sinif'],'A')
    def test_cover(self):
        for raw in 'OABC':
            r=assess(raw,[d('cover_spalling',.27)],None,no,no)
            self.assertEqual(r['nihai_sinif'],'B')
            self.assertTrue(r['kontrol'])
        self.assertEqual(assess('O',[d('cover_spalling',.5)],None,no,no)['nihai_sinif'],'B')
    def test_exposure(self):
        for w in (None,.3):
            self.assertEqual(assess('A',[d('exposed_rebar',.28)],w,no,no)['nihai_sinif'],'B')
    def test_reject_votes(self):
        x='DEGERLENDIRILEMEZ'
        self.assertIsNone(assess(x,[],None,no,no,votes=[x,'B',x])['nihai_sinif'])
        self.assertEqual(assess(x,[d('cover_crushing',.32)],None,no,no,votes=[x,'B',x])['nihai_sinif'],'B')
    def test_unreliable_card(self):
        r=assess('O',[],None,lambda:dict(yontem='subpixel',kart_tahmin_mm=.5,olcum_adayi_uygun=True,sinir_yakin=True),no)
        self.assertEqual(r['nihai_sinif'],'O')
        self.assertTrue(r['kontrol'])
