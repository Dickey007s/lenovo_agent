import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scripts.experiments.officeval_price_constraint import PART, W, inspect


class PriceSubsetTest(unittest.TestCase):
    def test_only_exact_retail_cells_repaired(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,dst=(Path(tmp)/n for n in ("src","dst"))
            src.mkdir()
            dst.mkdir()
            rows=(("编号","零售价（元）","尺寸"),("A","20","100"),("B","31","89"))
            table="".join("<w:tr>"+"".join(
                "<w:tc><w:p><w:r><w:t>"+s+"</w:t></w:r></w:p></w:tc>" for s in row
            )+"</w:tr>" for row in rows)
            xml=f'<w:document xmlns:w="{W[1:-1]}"><w:tbl>{table}</w:tbl></w:document>'.encode()
            for folder in (src,dst):
                with ZipFile(folder/"file.docx","w") as z:
                    z.writestr(PART,xml)
                    z.writestr("aux",b"preserve")
            old=(src/"file.docx").read_bytes()
            before=inspect(src,dst)
            self.assertFalse(before["checks"]["exact_retail_subset_scaled"])
            self.assertEqual(before["detail"]["tested"],1)
            self.assertEqual(before["detail"]["skipped"],1)
            inspect(src,dst,True)
            after=inspect(src,dst)
            self.assertEqual(before["detail"]["membership"],after["detail"]["membership"])
            self.assertTrue(after["checks"]["exact_retail_subset_scaled"])
            self.assertEqual(old,(src/"file.docx").read_bytes())
            with ZipFile(dst/"file.docx") as z:
                self.assertEqual(z.read("aux"),b"preserve")
                for text in (b">22<",b">100<",b">31<",b">89<"):
                    self.assertIn(text,z.read(PART))
            with self.assertRaisesRegex(ValueError,"cannot be source"):
                inspect(src,src,True)
