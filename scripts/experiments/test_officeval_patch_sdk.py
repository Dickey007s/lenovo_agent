import io
from pathlib import Path
import tempfile
import unittest
import zipfile

import officeval_patch_sdk as sdk


class OfficeMutationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / "input"
        self.out = Path(temp.name) / "out"
        self.src.mkdir()
        self.out.mkdir()

    def edit(self, units, *edits):
        return sdk.run(units, {"edits": [{"target": n, "mutation": body} for n, body in edits]},
                       self.src, self.out)

    def test_three_formats_checkpoint_and_noop(self):
        for ext, body in {
            ".docx": "obj.add_paragraph('body')",
            ".xlsx": "obj.active['A1'] = 'body'",
            ".pptx": "obj.slides.add_slide(obj.slide_layouts[6])",
        }.items():
            with self.subTest(ext=ext):
                n = "result" + ext
                units = [{"name": n, "base": None}]
                self.assertEqual(self.edit(units, (n, "print('a' * 6000)"))[0]["status"], "unchanged")
                self.assertFalse((self.out / n).exists())
                self.assertEqual(self.edit(units, (n, body))[0]["status"], "saved")
                before = (self.out / n).read_bytes()
                self.assertEqual(self.edit(units, (n, "pass"))[0]["status"], "unchanged")
                self.assertEqual((self.out / n).read_bytes(), before)

    def test_raw_bytes_validation_ownership_and_failure_isolation(self):
        n = "base.docx"
        (self.src / n).write_bytes(sdk.serialize(sdk.open_object(".docx", None)))
        buf = io.BytesIO()
        with zipfile.ZipFile(self.src / n) as src, zipfile.ZipFile(buf, "w") as dst:
            for part in src.namelist():
                data = src.read(part)
                if part == "docProps/core.xml":
                    data += b"\n"
                dst.writestr(part, data)
        (self.src / "meta.docx").write_bytes(buf.getvalue())
        result = self.edit([n], ("../other.docx", "pass"), (n, "return b'bad'"),
                           (n, "return (source_dir/'meta.docx').read_bytes()"),
                           (n, "obj.add_paragraph('edited')"))
        self.assertEqual([r["status"] for r in result], ["failed", "failed", "unchanged", "saved"])
        doc = sdk.open_object(".docx", (self.out / n).read_bytes())
        self.assertEqual(doc.paragraphs[-1].text, "edited")


if __name__ == "__main__":
    unittest.main()
