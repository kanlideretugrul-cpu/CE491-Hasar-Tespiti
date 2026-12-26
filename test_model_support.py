import unittest
from model_support import combined_support, percent


class SupportTests(unittest.TestCase):
    def test_priority(self):
        result = dict(nihai_sinif="C", oncelikli_etiket="rebar_buckling",
                      oncelikli_skor=.6, _detail=dict(sdnet_max_score=1.0))
        score = combined_support(result, [{"C": v} for v in (.8, .8, .9)])
        self.assertEqual(percent(score["value"]), "%74,0")
        self.assertNotIn("SDNET", score["parts"])

    def test_missing_and_conflict(self):
        r = dict(nihai_sinif="D", oncelikli_etiket="concrete_crack", oncelikli_skor=.99)
        score = combined_support(r, [{"A": .9, "D": .1}, {"A": 1.0}])
        self.assertEqual(percent(score["value"]), "%5,0")
        self.assertFalse(combined_support(r, []))
        self.assertFalse(combined_support({"nihai_sinif": None}, [{"A": 1.0}]))

    def test_crack(self):
        r = dict(nihai_sinif="A", oncelikli_etiket="concrete_crack", oncelikli_skor=.6,
                 _detail=dict(sdnet_max_score=.8, segment_support=0.0))
        score = combined_support(r, [{"A": .8}])
        self.assertEqual(percent(score["value"]), "%68,0")
        del r["_detail"]
        self.assertEqual(percent(combined_support(r, [{"A": .8}])["value"]), "%75,0")
