"""Unit & integration tests for single-page redesign: 3D model, map, assessment engine, and Turkish PDF report."""
import io
import unittest
from datetime import date, datetime
from pathlib import Path

from PIL import Image

from assessment_engine import evaluate_building_assessment
from building_3d import building_3d_html, building_dimensions, render_building_3d_png
from map_component import DEFAULT_LAT, DEFAULT_LON, _draw_fallback_map, build_location_map
from pdf_report import generate_building_pdf


ROOT = Path(__file__).resolve().parent


class TestBuilding3D(unittest.TestCase):
    def test_dimensions_scale(self):
        d1 = building_dimensions(4, 200)
        d2 = building_dimensions(10, 500)
        self.assertEqual(d1["floors"], 4)
        self.assertEqual(d2["floors"], 10)
        self.assertGreater(d2["total_height_m"], d1["total_height_m"])
        self.assertAlmostEqual(d1["width_m"] * d1["depth_m"], 200.0, delta=1.5)

    def test_html_contains_controls_and_escaped_title(self):
        html_doc = building_3d_html(6, 320, building_name="Çınar <Apt>", building_code="BNA-09", damage_grade="Orta hasarlı")
        self.assertIn("requestAnimationFrame", html_doc)
        self.assertIn("toggleRot", html_doc)
        self.assertIn("zoomIn", html_doc)
        self.assertIn("Çınar &lt;Apt&gt;", html_doc)
        self.assertIn("Orta hasarlı", html_doc)

    def test_3d_png_is_valid_image(self):
        png = render_building_3d_png(5, 250, building_name="Test Bina", damage_grade="Az hasarlı")
        img = Image.open(io.BytesIO(png))
        self.assertEqual(img.format, "PNG")
        self.assertGreater(img.width, 400)
        self.assertGreater(img.height, 300)


class TestMapComponent(unittest.TestCase):
    def test_folium_map_created(self):
        fmap = build_location_map(DEFAULT_LAT, DEFAULT_LON, building_label="GTÜ Test")
        rendered = fmap.get_root().render()
        self.assertIn("openstreetmap", rendered.lower())
        self.assertIn("40.8027", rendered)

    def test_fallback_map_png(self):
        png = _draw_fallback_map(DEFAULT_LAT, DEFAULT_LON, building_label="Çelik Apartmanı")
        img = Image.open(io.BytesIO(png))
        self.assertEqual(img.format, "PNG")
        self.assertGreater(img.width, 400)


class TestAssessmentEngine(unittest.TestCase):
    def _base_building(self):
        return {
            "code": "BNA-101",
            "name": "Güneş Apartmanı",
            "floors": 5,
            "area": 300.0,
            "year": 1998,
            "usage": "Konut",
            "system": "Betonarme",
            "special": False,
            "address": "Gebze / Kocaeli",
            "lat": DEFAULT_LAT,
            "lon": DEFAULT_LON,
        }

    def _base_exterior(self, **overrides):
        data = {
            "full": False,
            "partial": False,
            "drift": 0.0,
            "rotation": 0.0,
            "settlement": 0.0,
            "blocked": False,
            "unsafe": False,
            "tilting": "Gözlenmedi",
            "ground_deformations": ["Gözlenmedi"],
            "facade_damage": "Hasarsız",
            "floor_exterior_notes": "",
            "exterior_notes": "",
        }
        data.update(overrides)
        return data

    def _base_interior(self, **overrides):
        data = {
            "performed": "Tam",
            "unable_reason": "",
            "unable_notes": "",
            "column_damage": "Hasarsız / O",
            "beam_damage": "Hasarsız / O",
            "shear_wall_damage": "Mevcut Değil / İncelenemedi",
            "slab_damage": "Hasarsız",
            "stair_damage": "Hasarsız / O",
            "infill_damage": "Hasarsız",
            "crack_observation": "Gözlenmedi",
            "concrete_crushing": "Gözlenmedi",
            "rebar_damage": "Gözlenmedi",
            "critical_floor": "Zemin",
            "complete": True,
            "nonstructural": False,
            "permit_date": date(1998, 5, 1),
            "law4708": False,
            "interior_notes": "",
        }
        data.update(overrides)
        return data

    def test_exterior_collapse_and_drift_thresholds(self):
        res_full = evaluate_building_assessment(self._base_building(), self._base_exterior(full=True), self._base_interior(), [])
        self.assertEqual(res_full["display_grade"], "Yıkık")

        res_drift = evaluate_building_assessment(self._base_building(), self._base_exterior(drift=0.035), self._base_interior(), [])
        self.assertEqual(res_drift["display_grade"], "Acil yıktırılacak")

        res_rot = evaluate_building_assessment(self._base_building(), self._base_exterior(rotation=1.8), self._base_interior(), [])
        self.assertEqual(res_rot["display_grade"], "Ağır hasarlı")

    def test_interior_photo_aggregation_and_manual_override(self):
        photos = [
            {
                "filename": "kolon1.jpg",
                "model_grade": "B",
                "final_grade": "D",
                "manual_override": True,
                "floor": "Zemin",
                "element_type": "Kolon",
                "element_code": "S01",
                "include_in_building": True,
                "user_note": "Sahada çekirdek ezilmesi doğrulandı.",
                "control_required": True,
            }
        ]
        res = evaluate_building_assessment(self._base_building(), self._base_exterior(), self._base_interior(), photos)
        self.assertEqual(res["display_grade"], "Ağır hasarlı")
        self.assertEqual(res["override_count"], 1)
        self.assertEqual(res["grade_counts"]["D"], 1)

    def test_interior_unable_to_inspect(self):
        res = evaluate_building_assessment(
            self._base_building(),
            self._base_exterior(),
            self._base_interior(performed="Yapılamadı", unable_reason="Bina kilitli / erişim sağlanamadı"),
            [],
        )
        self.assertIsNone(res["ek1_result"]["grade"])
        self.assertTrue(any("İçeriden inceleme yapılamadı" in w for w in res["warnings"]))


class TestPDFReport(unittest.TestCase):
    def test_turkish_utf8_pdf_with_images_and_overrides(self):
        sample_img = (ROOT / "ornek_sentetik.png").read_bytes()
        b_info = {
            "code": "BNA-042",
            "name": "Şehit Ömer Çığır Apartmanı",
            "floors": 6,
            "area": 340.0,
            "year": 2004,
            "usage": "Konut",
            "system": "Betonarme",
            "special": False,
            "address": "Çayırova / Gebze, Kocaeli — İstasyon Cd. No: 12",
            "lat": 40.802712,
            "lon": 29.430745,
        }
        ext = {
            "full": False,
            "partial": False,
            "drift": 0.005,
            "rotation": 0.4,
            "settlement": 0.05,
            "blocked": False,
            "unsafe": False,
            "tilting": "Hafif",
            "ground_deformations": ["Zemin yarılması / çatlaması"],
            "facade_damage": "Dış dolgu duvar hasarı / düşme riski",
            "floor_exterior_notes": "Zemin kat köşe kolonda dış cephe çatlağı gözlendi.",
            "exterior_notes": "Üst katlarda belirgin şakül sapması görülmedi.",
        }
        intr = {
            "performed": "Tam",
            "unable_reason": "",
            "unable_notes": "",
            "column_damage": "Orta / B",
            "beam_damage": "Hafif / A",
            "shear_wall_damage": "Hasarsız / O",
            "slab_damage": "Hasarsız",
            "stair_damage": "Hafif / A",
            "infill_damage": "X-şekilli kesme çatlağı",
            "crack_observation": "Geniş (1,0–3,0 mm)",
            "concrete_crushing": "Yerel kabuk dökülmesi",
            "rebar_damage": "Gözlenmedi",
            "critical_floor": "Zemin",
            "complete": True,
            "nonstructural": True,
            "permit_date": date(2004, 3, 15),
            "law4708": False,
            "interior_notes": "Zemin kat S01 kolonunda kesme çatlağı ve yerel sıva dökülmesi mevcut.",
        }
        photos = [
            {
                "filename": "ornek_sentetik.png",
                "image_bytes": sample_img,
                "model_grade": "B",
                "final_grade": "C",
                "manual_override": True,
                "floor": "Zemin",
                "element_type": "Kolon",
                "element_code": "S01",
                "include_in_building": True,
                "user_note": "Çatlak genişliği saha ölçümüyle doğrulandı; sınıf C olarak güncellendi.",
                "reason": "Beton çatlağı tespit edildi ve alt piksel ölçüm yapıldı.",
                "source": "ArUco kart ölçümü",
                "crack_analysis": "SDNET + DeepCrack",
                "used_mm": 1.45,
                "priority_finding": "Beton çatlağı",
                "priority_score": 0.87,
                "control_required": False,
                "yolo_findings": "Beton çatlağı %87.0",
            }
        ]
        assessment = evaluate_building_assessment(b_info, ext, intr, photos)
        map_png = _draw_fallback_map(b_info["lat"], b_info["lon"], b_info["name"])
        model_png = render_building_3d_png(b_info["floors"], b_info["area"], b_info["name"], assessment["display_grade"])

        pdf_bytes = generate_building_pdf(
            building_info=b_info,
            exterior_inputs=ext,
            interior_inputs=intr,
            photo_records=photos,
            assessment=assessment,
            inspector_name="İnş. Müh. Tuğrul Kanlıdere",
            final_notes="Ayrıntılı performans analizi ve güçlendirme etüdü önerilmektedir.",
            inspection_dt=datetime(2026, 12, 22, 14, 30),
            map_png=map_png,
            model_3d_png=model_png,
        )
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 40000)


if __name__ == "__main__":
    unittest.main()
