import io
from unittest import TestCase
from unittest.mock import patch,Mock
from PIL import Image
import project_storage as db
from building_rules import aggregate


def item(n,grade="B"):
    data=bytes([n])
    return dict(number=n,name="test.jpg",path=db.photo_key(data),data=data,hash=str(n),
                result={"nihai_sinif":"D","kontrol":True,"_boxes":b"bytes"},
                floor="Z",code="S1",type="Kolon",grade=grade,confirmed=True)


class ReviewTests(TestCase):
    def test_correction_and_selection(self):
        with patch.object(db,"get_rows",return_value=[]),patch.object(db,"insert",side_effect=lambda t,r:r) as insert:
            result=db.save_reviewed("building",[item(1),dict(item(2),confirmed=False),item(3,"C")])
            self.assertEqual(result.keys(),{1,3})
            rows=[call.args[1] for call in insert.call_args_list]
            self.assertEqual(rows[0]["confirmed_grade"],"B")
            self.assertEqual(rows[0]["payload"]["nihai_sinif"],"D")
            self.assertNotIn("_boxes",rows[0]["payload"])
            self.assertEqual([x["confirmed_grade"] for x in aggregate(rows)],["C"])

    def test_invalid_duplicates_and_partial_failure(self):
        def insert(table,row):
            if row["image_hash"]=="2":raise RuntimeError("unavailable")
            return row
        with patch.object(db,"get_rows",return_value=[]),patch.object(db,"insert",side_effect=insert):
            results=db.save_reviewed("building",[item(1),item(2),dict(item(3),hash="1"),item(4,None),
                                                 dict(item(5),type="Perde"),item(6),dict(item(7),path="")])
            self.assertEqual([k for k,v in results.items() if v[0]],[1,6])

    def test_read_only_check(self):
        def fake(method,path,**kwargs):
            self.assertEqual(method,"GET")
            return Mock(**{"json.return_value":{"id":db.BUCKET,"public":False} if "storage" in path else []})
        with patch.object(db,"call",side_effect=fake) as fn:
            db.check_connection()
            self.assertEqual(fn.call_count,4)

    def test_no_public_bucket(self):
        with patch.object(db,"call",return_value=Mock(**{"json.return_value":{"id":db.BUCKET,"public":True}})):
            with self.assertRaises(RuntimeError):
                db.check_bucket()

    def test_duplicate_requires_exact_content(self):
        buf=io.BytesIO()
        Image.new("RGB",(20,20)).save(buf,"PNG")
        data=buf.getvalue()
        with patch.object(db,"call",side_effect=RuntimeError("duplicate")),patch.object(db,"get_photo",return_value=data) as get:
            self.assertEqual(db.archive_photo(data),db.photo_key(data))
            get.return_value=b"different"
            with self.assertRaises(RuntimeError):
                db.archive_photo(data)
