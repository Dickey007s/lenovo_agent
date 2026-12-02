import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.experiments.officeval_fix20_local_office import apply, inspect, verify

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"


def _docx(path: Path, bordered: bool = False) -> None:
    borders = ('<w:tblBorders><w:top w:val="double" w:sz="12"/>'
               '<w:left w:val="single"/><w:bottom w:val="single"/>'
               '<w:right w:val="single"/><w:insideH w:val="single"/>'
               '<w:insideV w:val="single"/></w:tblBorders>') if bordered else ""
    document = (f'<w:document xmlns:w="{W}"><w:body><w:tbl><w:tblPr>{borders}</w:tblPr>'
                '<w:tr><w:tc><w:p><w:r><w:t>Keep me</w:t></w:r></w:p></w:tc></w:tr>'
                '</w:tbl></w:body></w:document>').encode()
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", document)
        archive.writestr("word/styles.xml", b"<styles>unchanged</styles>")


def _pptx(path: Path, slides: list[str | None]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        ids = []
        rels = []
        for index, effect in enumerate(slides, 1):
            attrs = ' dir="l"' if effect == "push" else ' spokes="4"' if effect == "wheel" else ""
            transition = f'<p:transition><p:{effect}{attrs}/></p:transition>' if effect else ""
            xml = (f'<p:sld xmlns:p="{P}"><p:cSld/><p:clrMapOvr><p:masterClrMapping/>'
                   f'</p:clrMapOvr>{transition}</p:sld>').encode()
            archive.writestr(f"ppt/slides/slide{index}.xml", xml)
            ids.append(f'<p:sldId id="{255 + index}" r:id="rId{index}"/>')
            rels.append(f'<Relationship Id="rId{index}" Target="slides/slide{index}.xml" '
                        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"/>')
        archive.writestr("ppt/presentation.xml",
                         (f'<p:presentation xmlns:p="{P}" '
                          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                          f'<p:sldIdLst>{"".join(ids)}</p:sldIdLst></p:presentation>').encode())
        archive.writestr("ppt/_rels/presentation.xml.rels",
                         ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                          f'{"".join(rels)}</Relationships>').encode())


class LocalOfficeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_docx_explicit_border_requirement_is_applicable_and_native(self):
        src, dst = self.root / "in.docx", self.root / "out.docx"
        _docx(src)
        instruction = "所有表格补齐边框"
        self.assertEqual(inspect(instruction, src)[0]["state"], "missing")
        self.assertEqual(apply(instruction, src, dst, ["docx.table.explicit_borders"]),
                         ["docx.table.explicit_borders"])
        self.assertTrue(verify(instruction, src, dst, ["docx.table.explicit_borders"]))
        with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
            self.assertEqual(a.read("word/styles.xml"), b.read("word/styles.xml"))
            self.assertNotEqual(a.read("word/document.xml"), b.read("word/document.xml"))
            self.assertIn(b"Keep me", b.read("word/document.xml"))

    def test_docx_noop_and_existing_explicit_border_preservation(self):
        instruction = "所有表格补齐边框"
        good, out = self.root / "good.docx", self.root / "out.docx"
        _docx(good, bordered=True)
        self.assertEqual(inspect(instruction, good)[0]["state"], "met")
        self.assertEqual(apply(instruction, good, out, ["docx.table.explicit_borders"]), [])
        self.assertFalse(out.exists())

    def test_unrecognized_or_wrong_id_is_noop(self):
        src, dst = self.root / "in.docx", self.root / "out.docx"
        _docx(src)
        self.assertEqual(inspect("Make it look nicer", src), [])
        self.assertEqual(apply("所有表格补齐边框", src, dst, ["pptx.slide.transitions"]), [])
        self.assertFalse(dst.exists())

    def test_pptx_assigns_unique_interiors_and_matching_endpoints(self):
        src, dst = self.root / "in.pptx", self.root / "out.pptx"
        _pptx(src, [None, None, None, None])
        instruction = "每页设置不同的切换动画，但是开头结尾要一样"
        self.assertEqual(inspect(instruction, src)[0]["state"], "missing")
        self.assertEqual(apply(instruction, src, dst, ["pptx.slide.transitions"]),
                         ["pptx.slide.transitions"])
        self.assertEqual(inspect(instruction, dst)[0]["state"], "met")
        self.assertTrue(verify(instruction, src, dst, ["pptx.slide.transitions"]))
        with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
            self.assertEqual(a.read("ppt/presentation.xml"), b.read("ppt/presentation.xml"))
            self.assertNotEqual(a.read("ppt/slides/slide2.xml"), b.read("ppt/slides/slide2.xml"))

    def test_pptx_preserves_existing_effects_when_filling_missing_slides(self):
        src, dst = self.root / "in.pptx", self.root / "out.pptx"
        _pptx(src, ["fade", None, None, "fade"])
        instruction = "每页设置不同的切换动画，但是开头结尾要一样"
        with zipfile.ZipFile(src) as original:
            endpoints = [original.read("ppt/slides/slide1.xml"), original.read("ppt/slides/slide4.xml")]
        self.assertEqual(apply(instruction, src, dst, ["pptx.slide.transitions"]),
                         ["pptx.slide.transitions"])
        with zipfile.ZipFile(dst) as result:
            self.assertEqual(endpoints[0], result.read("ppt/slides/slide1.xml"))
            self.assertEqual(endpoints[1], result.read("ppt/slides/slide4.xml"))
        self.assertTrue(verify(instruction, src, dst, ["pptx.slide.transitions"]))

    def test_pptx_repairs_only_repeated_explicit_interior_effects(self):
        src, dst = self.root / "in.pptx", self.root / "out.pptx"
        _pptx(src, ["fade", "push", "push", "wheel", "fade"])
        instruction = "每页设置不同的切换动画，但是开头结尾要一样"
        with zipfile.ZipFile(src) as original:
            keep = {name: original.read(name) for name in (
                "ppt/slides/slide1.xml", "ppt/slides/slide2.xml",
                "ppt/slides/slide4.xml", "ppt/slides/slide5.xml")}
        self.assertEqual(inspect(instruction, src)[0]["state"], "missing")
        self.assertEqual(apply(instruction, src, dst, ["pptx.slide.transitions"]),
                         ["pptx.slide.transitions"])
        with zipfile.ZipFile(dst) as result:
            for name, payload in keep.items():
                self.assertEqual(payload, result.read(name))
        self.assertEqual(inspect(instruction, dst)[0]["state"], "met")
        self.assertTrue(verify(instruction, src, dst, ["pptx.slide.transitions"]))

    def test_pptx_retains_unknown_extension_while_repairing_known_duplicate(self):
        src, dst = self.root / "in.pptx", self.root / "out.pptx"
        _pptx(src, ["fade", "push", "push", "wheel", "fade"])
        rewritten = self.root / "rewrite.pptx"
        with zipfile.ZipFile(src) as original, zipfile.ZipFile(rewritten, "w") as result:
            for info in original.infolist():
                data = original.read(info.filename)
                if info.filename == "ppt/slides/slide4.xml":
                    data = data.replace(b"</p:transition>",
                                        b'<p:extLst><p:ext uri="unknown"/></p:extLst></p:transition>')
                result.writestr(info, data)
        rewritten.replace(src)
        instruction = "每页设置不同的切换动画，但是开头结尾要一样"
        self.assertEqual(inspect(instruction, src)[0]["state"], "missing")
        self.assertEqual(apply(instruction, src, dst, ["pptx.slide.transitions"]),
                         ["pptx.slide.transitions"])
        self.assertEqual(inspect(instruction, dst)[0]["state"], "unknown")
        with zipfile.ZipFile(src) as original, zipfile.ZipFile(dst) as result:
            self.assertEqual(original.read("ppt/slides/slide4.xml"),
                             result.read("ppt/slides/slide4.xml"))
            self.assertNotEqual(original.read("ppt/slides/slide3.xml"),
                                result.read("ppt/slides/slide3.xml"))
        self.assertFalse(verify(instruction, src, dst, ["pptx.slide.transitions"]))

    def test_pptx_keeps_existing_transitions_and_fails_closed_when_conflicting(self):
        src, dst = self.root / "in.pptx", self.root / "out.pptx"
        instruction = "每页设置不同的切换动画，但是开头结尾要一样"
        _pptx(src, ["fade", None, "push"])
        self.assertEqual(inspect(instruction, src)[0]["state"], "unknown")
        self.assertEqual(apply(instruction, src, dst, ["pptx.slide.transitions"]), [])
        self.assertFalse(dst.exists())

    def test_pptx_does_not_rewrite_already_satisfied_deck(self):
        src, dst = self.root / "in.pptx", self.root / "out.pptx"
        _pptx(src, ["fade", "push", "fade"])
        instruction = "每页设置不同的切换动画，但是开头结尾要一样"
        self.assertEqual(inspect(instruction, src)[0]["state"], "met")
        self.assertEqual(apply(instruction, src, dst, ["pptx.slide.transitions"]), [])
        self.assertFalse(dst.exists())


if __name__ == "__main__":
    unittest.main()
