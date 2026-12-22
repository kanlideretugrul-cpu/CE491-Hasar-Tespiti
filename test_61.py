import unittest
from auto_rules import assess
from test_auto import d,no
class SingleGrade(unittest.TestCase):
    def test_screenshot(self):
        for raw in (*'OABCD','DEGERLENDIRILEMEZ'):
            for w in (None,.3):
                r=assess(raw,[d('core_crushing',.331)],w,no,no)
                self.assertEqual((r['nihai_sinif'],r['kontrol'],r['catlak_analizi']),('D',True,'Atlandı'))
    def test_votes(self):
        for votes,g in [('BBD','C'),('BCC','C'),('BAB','C')]:
            self.assertEqual(assess('B',[d('rebar_buckling',.296)],None,no,no,votes=votes)['nihai_sinif'],g)
        self.assertEqual(assess('O',[],None,lambda:None,lambda:dict(segment_catlak_adayi=True,sdnet_catlak_adayi=True),votes='OOOBBA')['nihai_sinif'],'B')
    def test_reject(self):
        x='DEGERLENDIRILEMEZ'
        self.assertIsNone(assess(x,[],None,no,no,votes=[x]*6)['nihai_sinif'])
        self.assertEqual(assess(x,[],.3,no,no)['nihai_sinif'],'A')
    def test_matrix(self):
        for raw in 'OABCD':
            for label in ['core_crushing','cover_spalling','rebar_buckling','exposed_rebar','rebar_fracture','cover_crushing']:
                for width in (None,.3,1,4):
                    for score in (.27,.85):
                        result=assess(raw,[d(label,score)],width,no,no)
                        self.assertIn(result['nihai_sinif'],list('OABCD'))
                        self.assertEqual(result['catlak_analizi'],'Atlandı')
    def test_card(self):
        for raw in 'OABCD':
            for w in (.3,.5,.8,3,3.2):
                for near in (True,False):
                    c=dict(yontem='subpixel',olcum_adayi_uygun=True,sinir_yakin=near,kart_tahmin_mm=w)
                    r=assess(raw,[],None,lambda:c,no)
                    self.assertIn(r['nihai_sinif'],list('OABCD'))
                    if near:self.assertTrue(r['kontrol'])
