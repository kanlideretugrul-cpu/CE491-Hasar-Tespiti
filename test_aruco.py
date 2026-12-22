import unittest
import cv2
import numpy as np
from aruco_scale import rectify, dictionary, transverse

def encode(arr):
    return cv2.imencode(".png",arr)[1].tobytes()

def scene(w=6,marker=23):
    im=np.full((1600,3000),200,np.uint8)
    im[300:1300,300:1300]=cv2.aruco.generateImageMarker(dictionary(),marker,1000)
    im[:,2000:2000+w]=0
    return im

class TestCard(unittest.TestCase):
    def test_rectified_lines(self):
        for w in [6,7,10,20]:
            patch,scale,meta=rectify(encode(scene(w)))
            mask=cv2.imdecode(np.frombuffer(patch,np.uint8),0)<100
            self.assertAlmostEqual(transverse(mask,scale)['en_genis_mm'],w/20,delta=.055)
    def test_perspective(self):
        a=scene(10)
        H=np.array([[.97,.04,10.],[.02,1,0],[.000015,.00001,1]])
        patch,scale,_=rectify(encode(cv2.warpPerspective(a,H,(3000,1600),borderValue=200)))
        mask=cv2.imdecode(np.frombuffer(patch,np.uint8),0)<100
        self.assertAlmostEqual(transverse(mask,scale)['en_genis_mm'],.5,delta=.07)
    def test_rotation(self):
        for i in range(4):
            _,scale,_=rectify(encode(np.rot90(scene(),i)))
            self.assertAlmostEqual(scale,.05,delta=.001)
    def test_invalid(self):
        for a in [scene(marker=7), np.full((800,800),255,np.uint8),scene()[:,:1850],scene()[::2,::2],np.hstack([scene(),scene()])]:
            with self.assertRaises(ValueError):rectify(encode(a))
    def test_empty(self):
        self.assertIsNone(transverse(np.zeros((200,200)),.05))
    def test_sides(self):
        a=np.full((3600,3600),200,np.uint8)
        a[1300:2300,1300:2300]=cv2.aruco.generateImageMarker(dictionary(),23,1000)
        for d in ["Alt","Sağ","Sol","Üst"]:
            _,scale,_=rectify(encode(a),d)
            self.assertAlmostEqual(scale,.05,delta=.001)
