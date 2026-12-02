import tempfile
import unittest
import zipfile
from pathlib import Path

from lxml import etree as ET

from scripts.experiments.officeval_fix20_slice_gate import assess_slice

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
PNS = f"{{{P}}}"


def _write_deck(path: Path, effects: list[str], unknown: set[int] = frozenset()) -> list[str]:
    names = [f"ppt/slides/slide{i}.xml" for i in (5, 1, 4, 2, 3)[:len(effects)]]
    rels = []
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("ppt/presentation.xml",
                         (f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst>'
                          + "".join(f'<p:sldId id="{100+i}" r:id="rId{i}"/>'
                                    for i in range(1, len(effects) + 1))
                          + '</p:sldIdLst></p:presentation>').encode())
        for i, (name, effect) in enumerate(zip(names, effects), 1):
            rels.append(f'<Relationship Id="rId{i}" Target="slides/{Path(name).name}" '
                        f'Type="{R}/slide"/>')
            effect_attrs = {'push': ' dir="l"', 'wheel': ' spokes="4"'}.get(effect, "")
            transition = f"<p:transition><p:{effect}{effect_attrs}/></p:transition>" if effect else ""
            extension = ('<p:transition><p:wheel spokes="4"/><p:extLst>'
                         '<p:ext uri="unrecognized"/></p:extLst></p:transition>') if i in unknown else ""
            xml = (f'<p:sld xmlns:p="{P}"><p:cSld><p:spTree><p:sp><p:nvSpPr/></p:sp>'
                   f'</p:spTree></p:cSld>{extension or transition}</p:sld>').encode()
            archive.writestr(name, xml)
        archive.writestr("ppt/_rels/presentation.xml.rels",
                         (f'<Relationships xmlns="{PKG}">{"".join(rels)}</Relationships>').encode())
        archive.writestr("ppt/presProps.xml", b"<presProps>same</presProps>")
    return names


def _change_transition(source: Path, candidate: Path, name: str, effect: str) -> None:
    attrs = {'wipe': ' dir="r"'}.get(effect, "")
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(candidate, "w") as after:
        for info in before.infolist():
            payload = before.read(info.filename)
            if info.filename == name:
                root = ET.fromstring(payload)
                transition = root.find(PNS + "transition")
                if transition is not None:
                    root.remove(transition)
                root.append(ET.fromstring(
                    f'<p:transition xmlns:p="{P}"><p:{effect}{attrs}/></p:transition>'))
                payload = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            after.writestr(info, payload)


def _mutate_member(source: Path, candidate: Path, name: str, mutation) -> None:
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(candidate, "w") as after:
        for info in before.infolist():
            payload = before.read(info.filename)
            if info.filename == name:
                payload = mutation(payload)
            after.writestr(info, payload)


class SliceGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.pptx"
        self.candidate = self.root / "candidate.pptx"
        self.names = _write_deck(self.source, ["fade", "push", "push", "wheel", "fade"], {4})

    def tearDown(self):
        self.temp.cleanup()

    def test_admits_repaired_known_duplicate_and_retains_unknown_slide(self):
        _change_transition(self.source, self.candidate, self.names[2], "wipe")
        receipt = assess_slice(self.source, self.candidate)
        self.assertTrue(receipt["accepted"], receipt["reasons"])
        self.assertEqual(receipt["before"]["duplicate_positions"], [3])
        self.assertEqual(receipt["after"]["known_violations"], [])
        self.assertEqual(receipt["before"]["unknown_positions"], [4])
        with zipfile.ZipFile(self.source) as before, zipfile.ZipFile(self.candidate) as after:
            self.assertEqual(before.read(self.names[3]), after.read(self.names[3]))
            self.assertEqual(before.read(self.names[0]), after.read(self.names[0]))
            self.assertEqual(before.read(self.names[4]), after.read(self.names[4]))

    def test_rejects_no_progress(self):
        self.candidate.write_bytes(self.source.read_bytes())
        receipt = assess_slice(self.source, self.candidate)
        self.assertFalse(receipt["accepted"])
        self.assertIn("known_gap_set_did_not_strictly_shrink", receipt["reasons"])

    def test_rejects_unknown_slide_change(self):
        _change_transition(self.source, self.candidate, self.names[2], "wipe")
        _mutate_member(self.candidate, self.root / "mutated.pptx", self.names[3],
                       lambda data: data.replace(b"<p:cSld>", b"<p:cSld><p:timing/>"))
        receipt = assess_slice(self.source, self.root / "mutated.pptx")
        self.assertFalse(receipt["accepted"])
        self.assertTrue(any(reason.startswith("unknown_slide_bytes_changed")
                            for reason in receipt["reasons"]))

    def test_rejects_change_to_previously_correct_slide(self):
        _change_transition(self.source, self.candidate, self.names[2], "wipe")
        changed = self.root / "mutated.pptx"
        _mutate_member(self.candidate, changed, self.names[1],
                       lambda data: data.replace(b"<p:sp>", b"<p:sp><p:extLst/>"))
        receipt = assess_slice(self.source, changed)
        self.assertFalse(receipt["accepted"])
        self.assertTrue(any("previously_correct_slide_changed" in reason
                            for reason in receipt["reasons"]))

    def test_rejects_non_slide_zip_member_change(self):
        _change_transition(self.source, self.candidate, self.names[2], "wipe")
        changed = self.root / "mutated.pptx"
        _mutate_member(self.candidate, changed, "ppt/presProps.xml",
                       lambda data: data.replace(b"same", b"changed"))
        receipt = assess_slice(self.source, changed)
        self.assertFalse(receipt["accepted"])
        self.assertIn("non_target_zip_member_changed", receipt["reasons"])

    def test_rejects_endpoint_change(self):
        _change_transition(self.source, self.candidate, self.names[2], "wipe")
        changed = self.root / "mutated.pptx"
        _change_transition(self.candidate, changed, self.names[4], "push")
        receipt = assess_slice(self.source, changed)
        self.assertFalse(receipt["accepted"])
        self.assertIn("endpoints_not_proven_equal", receipt["reasons"])

    def test_relationship_order_not_filename_order(self):
        _change_transition(self.source, self.candidate, self.names[2], "wipe")
        receipt = assess_slice(self.source, self.candidate)
        self.assertEqual(receipt["before"]["slide_names"], self.names)


if __name__ == "__main__":
    unittest.main()
