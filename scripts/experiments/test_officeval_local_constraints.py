import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scripts.experiments.officeval_local_constraints import DOC, W, run, xml


class LocalConstraintsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.candidates = Path(tmp.name) / "candidates"
        self.candidates.mkdir()
        self.inputs = Path(tmp.name) / "inputs"
        self.inputs.mkdir()
        self.path = self.candidates / "test.docx"

    def write_document(self, props):
        data = (f'<w:document xmlns:w="{W[1:-1]}"><w:body><w:tbl><w:tblPr>{props}'
                '</w:tblPr><w:tr><w:tc><w:p><w:r><w:t>Keep this text.</w:t></w:r>'
                '</w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
        with ZipFile(self.path, "w") as z:
            z.writestr(DOC, data)
            z.writestr("custom.xml", b"untouched")

    def test_center_only_existing_body_table(self):
        self.write_document("<w:tblW/><w:tblBorders/>")
        self.assertFalse(run("024", self.inputs, self.candidates)["checks"]["all_tables_centered"])
        run("024", self.inputs, self.candidates, True)
        with ZipFile(self.path) as z:
            doc = xml(z, DOC)
            self.assertEqual(z.read("custom.xml"), b"untouched")
            self.assertEqual(list(doc.itertext(W + "t")), ["Keep this text."])
            self.assertEqual([el.tag for el in doc.find(".//" + W + "tblPr")],
                             [W + s for s in ("tblW", "jc", "tblBorders")])
        frozen = self.path.read_bytes()
        run("024", self.inputs, self.candidates, True)
        self.assertEqual(self.path.read_bytes(), frozen)

    def test_never_override_floating_layout(self):
        self.write_document('<w:tblpPr w:tblpX="1234"/>')
        frozen = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "floating"):
            run("024", self.inputs, self.candidates, True)
        self.assertEqual(self.path.read_bytes(), frozen)
