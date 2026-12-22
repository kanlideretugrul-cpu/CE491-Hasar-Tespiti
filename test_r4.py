import unittest
from subpixel import measure
from auto_rules import assess
import numpy as np
import cv2
class ProfileTests(unittest.TestCase):
    def test_lines(self):
        for angle in (0,27,55,90):
            for width in (6,10,20,60,70):
                y,x=np.mgrid[-300:300,-300:300]
                t=np.deg2rad(angle)
                dist=np.abs((x+.5)*np.cos(t)+(y+.5)*np.sin(t))
                a=np.uint8(190-150*np.clip(width/2+.5-dist,0,1))
                data=cv2.imencode('.png',a)[1]
                m=measure(data,dist<width/2+2,.05)
                self.assertIsNotNone(m,(angle,width))
                self.assertAlmostEqual(m['kart_tahmin_mm'],width*.05,delta=.05)
                self.assertEqual(m['sinir_yakin'],width in (10,60))
    def test_low_quality(self):
        a=np.full((300,300),180,np.uint8)
        mask=np.zeros_like(a);mask[:,145:155]=255
        for value in (180,170,20):
            a[:,149:151]=value
            self.assertIsNone(measure(cv2.imencode('.png',a)[1],mask,.05))
    def test_guard(self):
        def check(w,flag,raw):
            return assess(raw,[],None,lambda:dict(yontem='subpixel',kart_tahmin_mm=w,
                olcum_adayi_uygun=True,sinir_yakin=flag),None)['nihai_sinif']
        self.assertEqual(check(.32,False,'A'),'A')
        self.assertEqual('B',check(.52,True,'B'))
        self.assertEqual('C',check(3.02,True,'C'))
        self.assertEqual('A',check(.32,False,'B'))
