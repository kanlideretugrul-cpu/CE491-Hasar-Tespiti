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


class RegionTests(unittest.TestCase):
    def setUp(self):
        import io
        from PIL import Image
        from unittest.mock import Mock
        buf = io.BytesIO()
        Image.new("RGB", (100, 80)).save(buf, format="PNG")
        self.data = buf.getvalue()
        self.r = dict(nihai_sinif="B", oncelikli_etiket="concrete_crack",
                      oncelikli_skor=.3, _detail=dict(sdnet_max_score=1., segment_support=.9))
        self.boxes = [dict(x1=10, y1=20, x2=x, y2=40, confidence=v, **{"class": c})
                      for c, x, v in [("other", 70, .99), ("concrete_crack", 30, .29),
                                      ("concrete_crack", 50, .3)]]
        self.predict = Mock()

    def run_check(self):
        from model_support import region_support
        return region_support(self.data, self.r, [{"B": .3}], self.boxes, self.predict)

    def test_both_directions_and_box_choice(self):
        import io
        from PIL import Image
        from copy import deepcopy
        original = deepcopy(self.r)
        for score in (0., 1.):
            self.predict.return_value = {"member_support": [{"B": score}], "ham_tahmin": "D"}
            index = self.run_check()
            self.assertAlmostEqual(index["original_value"], .43)
            self.assertAlmostEqual(index["value"], .34 + .3 * score)
            self.assertEqual(self.r, original)
            with Image.open(io.BytesIO(self.predict.call_args.args[0])) as im:
                self.assertEqual(im.size, (48, 24))

    def test_cutoff_and_missing(self):
        from model_support import region_support
        for score in (.6, .61):
            self.assertAlmostEqual(region_support(self.data, {"nihai_sinif":"B",
                "oncelikli_etiket":"concrete_crack"}, [{"B": score}], self.boxes,
                self.predict)["value"], score)
        self.boxes.clear()
        self.assertAlmostEqual(self.run_check()["value"], .43)
        self.predict.assert_not_called()

    def test_error_preserves_support(self):
        self.predict.side_effect = RuntimeError("test")
        with self.assertLogs("model_support", level="ERROR"):
            self.assertAlmostEqual(self.run_check()["value"], .43)
