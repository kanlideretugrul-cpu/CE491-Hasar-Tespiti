import unittest
from datetime import datetime, timezone

from model_support import percent
from record_utils import duplicate_photo, element_code, report_time
from test_ce491_scope import check, photo


class RecordTests(unittest.TestCase):
    def test_codes(self):
        for prefix in "SKPM":
            for suffix in ("1", "01", "0001"):
                self.assertEqual(element_code(f" {prefix.lower()}{suffix} "), prefix + "01")
        self.assertEqual(element_code("X-001"), "X-001")

    def test_count_once(self):
        a = check(photo("C", "S1"), photo("C", "s001"), permit_date="2010-01-01")
        self.assertEqual(a["ek1_result"]["vertical_C"], 1)
        self.assertIsNone(a["display_grade"])
        b = check(photo("B", "K01", kind="Kiriş"), photo("C", "k1", kind="Kiriş"),
                  photo("A", "K1", floor="1", kind="Kiriş"))
        self.assertEqual([e["confirmed_grade"] for e in b["aggregated_elements"]], ["C", "A"])

    def test_upload_identity(self):
        item = dict(filename="ilk.jpg", hash="abc", error=None)
        store = {"first": item, "bad": dict(hash="xyz", error="failed")}
        self.assertIs(duplicate_photo(store, "renamed", "abc"), item)
        self.assertIsNone(duplicate_photo(store, "first", "abc"))
        self.assertIsNone(duplicate_photo(store, "second", "different"))
        self.assertIsNone(duplicate_photo(store, "retry", "xyz"))

    def test_output(self):
        utc = datetime(2026, 12, 31, 22, 15, tzinfo=timezone.utc)
        self.assertEqual(report_time(utc).isoformat(), "2027-01-01T01:15:00+03:00")
        self.assertEqual(percent(.4445), "%44,45")
        self.assertEqual(percent(None), "—")
