import tempfile
import unittest
from pathlib import Path

from docx import Document
from pptx import Presentation

from scripts.experiments.officeval_fix20_select import choose


class Fix20SelectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.seed = self.root / "seed"
        self.candidate = self.root / "candidate"
        self.seed.mkdir()
        self.candidate.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_blank_draft_can_improve_by_becoming_usable_deliverable(self):
        units = [{"name": "report.docx", "goal": "edit original"}]
        result = choose("Revise the report.", units, self.seed, self.candidate)
        self.assertFalse(result["accepted"])
        Document().save(self.candidate / "report.docx")
        result = choose("Revise the report.", units, self.seed, self.candidate)
        self.assertTrue(result["accepted"])
        self.assertEqual(result["checks"]["newly_usable"], ["package.1"])
        self.assertIn("semantic_correctness", [x["id"] for x in result["unknown"]])

    def test_manifest_name_is_required_and_extra_file_does_not_help(self):
        units = [{"name": "report.txt"}]
        (self.seed / "report.txt").write_text("draft", encoding="utf-8")
        (self.candidate / "report.txt").write_text("draft", encoding="utf-8")
        (self.candidate / "bonus.txt").write_text("improved", encoding="utf-8")
        result = choose("Add the quoted example \"improved\"?", units, self.seed, self.candidate)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["checks"]["after"] , [])
        self.assertIn("candidate_incomplete_or_unparseable", result["rejection_reasons"])

    def test_contract_fields_use_compiled_rg_hg_schema_and_regression_blocks(self):
        units = [{"name": "slide.pptx", "goal": "change title"}]
        checks = [{"id": "check.1", "target": "slide.pptx", "goal": "set title",
                   "region": "slide:1", "kind": "slide_title", "value": "Summary"}]
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[0])
        slide.shapes.title.text = "Summary"
        prs.save(self.seed / "slide.pptx")
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[0])
        slide.shapes.title.text = "Other"
        prs.save(self.candidate / "slide.pptx")
        result = choose("Change title from \"Summary\" to \"Other\".",
                        {"units": units, "checks": checks}, self.seed, self.candidate)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["checks"]["regressed"], ["check.1"])

    def test_pptx_native_slide_count_and_shape_text_are_readable(self):
        units = [{"name": "deck.pptx"}]
        checks = [{"id": "check.1", "target": "deck.pptx", "goal": "create one slide",
                   "region": "document", "kind": "slide_count", "value": "1", "count": 1}]
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        box = slide.shapes.add_textbox(0, 0, 2000000, 300000)
        box.text = "Status"
        prs.save(self.candidate / "deck.pptx")
        result = choose("Create one slide.", {"units": units, "checks": checks}, self.seed, self.candidate)
        self.assertTrue(result["accepted"])
        self.assertEqual(result["checks"]["after"][0]["state"], "pass")

    def test_docx_parse_includes_paragraph_text_and_never_claims_page_count(self):
        units = [{"name": "report.docx"}]
        checks = [{"id": "check.1", "target": "report.docx", "goal": "include literal",
                   "region": "document", "kind": "contains", "value": "Verified"}]
        doc = Document()
        doc.add_paragraph("Verified")
        doc.save(self.candidate / "report.docx")
        result = choose('Delete "old wording" and include "Verified".',
                        {"units": units, "checks": checks}, self.seed, self.candidate)
        self.assertTrue(result["accepted"])
        self.assertEqual(result["checks"]["after"][0]["state"], "pass")
        self.assertIn("docx_page_count", [x["id"] for x in result["unknown"]])

    def test_instruction_quotes_and_negative_or_replacement_context_are_not_mined(self):
        units = [{"name": "report.txt"}]
        (self.seed / "report.txt").write_text("old wording", encoding="utf-8")
        (self.candidate / "report.txt").write_text("old wording", encoding="utf-8")
        result = choose('Do not include "example"; replace "old wording" with "new wording".',
                        units, self.seed, self.candidate)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["checks"]["after"], [])

    def test_oversized_office_package_is_unknown_and_not_usable(self):
        units = [{"name": "deck.pptx"}]
        # A ZIP container with many members trips the fixed parser bound before OOXML loading.
        import zipfile
        with zipfile.ZipFile(self.candidate / "deck.pptx", "w") as zf:
            for i in range(10_001):
                zf.writestr(f"f{i}", "")
        result = choose("Create a deck.", units, self.seed, self.candidate)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["checks"]["deliverables_after"][0]["state"], "unknown")


if __name__ == "__main__":
    unittest.main()
