import unittest
from decision_r2 import band,card_check,conflict
from engine import hybrid_grade
class R2Tests(unittest.TestCase):
    def test_width(self):
        for w,g in [(.3,'A'),(.5,'A'),(.51,'B'),(3,'B'),(3.1,'C')]:
            self.assertEqual(band(w),g)
            self.assertEqual(hybrid_grade("O",w)[0],g)
            self.assertEqual(hybrid_grade("D",w)[0],"D")
    def test_card(self):
        c=dict(olcum_adayi_uygun=True,kart_tahmin_mm=.36,maske_kesit_mm=.38,olcek_mm_px=.05)
        self.assertEqual(card_check(c),.36)
        for a,b in [(.36,.51),(.49,.51),(.31,.42),(None,None)]:
            self.assertIsNone(card_check(dict(c,kart_tahmin_mm=a,maske_kesit_mm=b)))
    def test_block(self):
        self.assertTrue(conflict("O",dict(segment_catlak_adayi=True)))
        self.assertTrue(conflict("O",dict(sdnet_catlak_adayi=True)))
        self.assertFalse(conflict("A",dict(sdnet_catlak_adayi=True)))
        self.assertFalse(conflict("O",{}))
