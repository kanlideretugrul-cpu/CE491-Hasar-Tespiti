import io
import unittest
from copy import deepcopy
from unittest.mock import Mock

from PIL import Image

from tta_check import compare_views


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        buf = io.BytesIO()
        Image.new("RGB", (40, 24), "grey").save(buf, "PNG")
        self.data = buf.getvalue()
        self.result = dict(nihai_sinif="D", ham_tahmin="B", catlak_analizi="Atlandı",
                           support_index={"value": .54, "parts": {
                               "Görsel modeller": (.5, .6), "YOLO": (.6, .4)}})

    def test_fixed_target_and_weights(self):
        for support in (0, .5, 1):
            before = deepcopy(self.result)
            def predict(data, width):
                self.assertIsNone(width)
                with Image.open(io.BytesIO(data)) as im:
                    self.assertEqual(im.size, (40, 24))
                return dict(ham_tahmin="D" if support > .5 else "B",
                            member_support=[{"D": support, "B": 1-support}])
            trial = compare_views(self.data, self.result, predict)
            self.assertEqual(self.result, before)
            self.assertEqual(len(trial["views"]), 5)
            self.assertEqual(trial["matches"], 0 if support > .5 else 4)
            self.assertAlmostEqual(trial["value"], .24 + .6*(.5 + 4*support)/5)

    def test_error_leaves_original_intact(self):
        before = deepcopy(self.result)
        with self.assertRaises(RuntimeError):
            compare_views(self.data, self.result, Mock(side_effect=RuntimeError))
        self.assertEqual(self.result, before)
