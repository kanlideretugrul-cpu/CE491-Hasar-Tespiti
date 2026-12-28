"""Run with python -m unittest test_ce491_scope."""
import unittest
from assessment_engine import evaluate_building_assessment
from building_rules import category

EXT = dict(full=False, partial=False, drift=0, rotation=0, settlement=0,
           blocked=False, unsafe=False)


def photo(grade, code="S1", floor="Zemin", kind="Kolon", include=True):
    return dict(final_grade=grade, floor=floor, element_type=kind,
                element_code=code, include_in_building=include)


def check(*photos, complete=True, ext=None, **building):
    return evaluate_building_assessment(
        dict(area=300, floors=5, system="Betonarme", special=False) | building,
        EXT | (ext or {}),
        dict(critical_floor="Zemin", complete=complete, nonstructural=False),
        list(photos))


class ScopeTests(unittest.TestCase):
    def test_category(self):
        for area, floors, permit, law, expected in [
            (600, 10, None, None, "KATEGORI_1"),
            (601, 10, None, None, "EKSIK"),
            (601, 10, "2021-06-23", True, "KATEGORI_1"),
            (601, 10, "2021-06-24", True, "KATEGORI_2"),
            (500, 11, "2022-01-01", False, "KATEGORI_1"),
            (500, 15, "2022-01-01", True, "KATEGORI_2"),
            (600, 16, None, None, "KATEGORI_3"),
        ]:
            self.assertEqual(category(area, floors, "Betonarme", False, permit, law), expected)
        self.assertEqual(category(100, 3, "Betonarme", True), "KATEGORI_3")
        self.assertEqual(check(photo("O"), year=2024)["category"], "KATEGORI_1")

    def test_no_fallback(self):
        for kwargs in [dict(complete=False), dict(special=True), dict(area=700),
                       dict(area=700, permit_date="2022-01-01", law4708=True),
                       dict(ext={"unsafe":True}), dict(ext={"drift":None})]:
            self.assertIsNone(check(photo("O"), **kwargs)["display_grade"])
        self.assertIsNone(check(photo("D", include=False))["display_grade"])
        self.assertEqual(check(photo("O"), photo("D", "S2", include=False))["display_grade"], "Hasarsız")

    def test_floors_and_duplicate(self):
        c = photo("C")
        for other in [c, photo("C", floor="1")]:
            r = check(c, other, permit_date="2010-01-01")
            self.assertIsNone(r["display_grade"])
            self.assertEqual(r["ek1_result"]["vertical_C"], 1)
        self.assertIsNone(check(c, photo("D",floor="1"))["display_grade"])
        self.assertEqual(check(c, photo("C","S2"), permit_date="2015-01-01")["display_grade"],"Ağır hasarlı")

    def test_route(self):
        r = check(photo("D"), permit_date="2021-06-24", law4708=True)
        self.assertEqual(r["category"], "KATEGORI_2")
        self.assertIsNone(r["display_grade"])
        self.assertIsNone(check(photo("D"))["display_grade"])
        self.assertEqual(check(photo("D"), permit_date="2015-01-01",law4708=True)["display_grade"], "Ağır hasarlı")

    def test_interior(self):
        self.assertEqual(check(photo("A"))["display_grade"], "Az hasarlı")
        for kind in ("Merdiven", "Kiriş"):
            self.assertEqual(check(photo("O"), photo("D","K1",kind=kind))["display_grade"], "Orta hasarlı")

    def test_shared_exterior(self):
        for special in (True, False):
            self.assertEqual(check(special=special,ext={"full":True})["display_grade"], "Yıkık")
            self.assertEqual(check(special=special,ext={"rotation":3.1})["display_grade"], "Acil yıktırılacak")
