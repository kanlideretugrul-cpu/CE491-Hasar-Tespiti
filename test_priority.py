import unittest
from yolo_engine import buckling_score,buckling_grade,fuse

class TestPriority(unittest.TestCase):
    def test_wall(self):
        self.assertEqual(buckling_score([dict(**{'class':k},confidence=v) for k,v in [('cover_spalling',.79),('rebar_buckling',.296),('exposed_rebar',.282)]]),.296)
    def test_column(self):
        self.assertIsNone(buckling_score([]))
    def test_measured(self):
        self.assertEqual(buckling_grade(4,100,200)[2],'C')
        self.assertEqual(buckling_grade(6,100,200)[2],'D')
        self.assertIsNone(buckling_grade(4,100)[2])
        self.assertIsNone(buckling_grade(5,100,200)[2])
    def test_no_downgrade(self):
        self.assertEqual(fuse('D',['C']),'D')
