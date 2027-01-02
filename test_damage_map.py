import unittest
from assessment_engine import evaluate_building_assessment
from damage_map import build_scene, interactive


def photo(code, kind="Kolon", floor="Zemin", grade="B", include=True):
    return dict(element_code=code, element_type=kind, floor=floor, final_grade=grade,
                include_in_building=include)


def scene(*records):
    a = evaluate_building_assessment(dict(floors=5, area=320), {}, {}, list(records))
    return build_scene(5, 320, a["aggregated_elements"], records)


class DamageMapTests(unittest.TestCase):
    def test_order(self):
        s = scene(photo("S01"), photo("S06"), photo("K01","Kiriş"), photo("K17","Kiriş"))
        self.assertEqual((s["nx"],s["ny"]), (5,4))
        pts = {m["code"]: m["points"] for m in s["marks"]}
        self.assertEqual(pts["S01"][0], [0,0,0])
        self.assertGreater(pts["S06"][0][1], 0)
        self.assertEqual(pts["K01"][1],[5,0,3])
        self.assertEqual(pts["K17"][1],[0,16/3,3])

    def test_aggregation(self):
        s=scene(photo("S01"),photo("s01", grade="D"),photo("S01", floor="1",grade="O"),
                photo("S02",include=False))
        self.assertEqual([(m["grade"],m["photos"]) for m in s["marks"]],[("D",[1,2]),("O",[3])])

    def test_shapes_and_basement(self):
        s=scene(photo("M01","Merdiven","Bodrum"),photo("P01","Perde"),photo("S02",floor="4"))
        self.assertEqual(s["levels"][0],"Bodrum")
        self.assertEqual([len(m["points"]) for m in s["marks"]],[4,4,2])
        self.assertEqual(s["size"][2],18)

    def test_unmatched(self):
        s=scene(photo("S1"),photo("S01"),photo("S99"),photo("K01"),photo("</script>"))
        self.assertEqual(len(s["issues"]),3)
        self.assertEqual([(m["code"], m["photos"]) for m in s["marks"]], [("S01", [1, 2])])
        self.assertEqual(interactive(s).count("</script>"),1)

    def test_capacity(self):
        for floors, area in [(1,15),(35,20000)]:
            s=build_scene(floors,area,[],[])
            self.assertGreaterEqual(s["limits"]["S"],4)
            self.assertLess(len(s["frame"]),6000)
