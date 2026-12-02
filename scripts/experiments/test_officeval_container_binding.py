import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference

from officeval_container_binding import bind, target
from officeval_differential_witness import choose


class BindingTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.src = Path(self.temp.name) / "source.xlsx"
        self.draft = Path(self.temp.name) / "draft.xlsx"
        self.w = Workbook()
        self.w.active.title = "Original"
        self.w.save(self.src)

    def add_owner(self, title):
        sheet = self.w.create_sheet(title)
        sheet.append([4])
        sheet.append([7])
        chart = BarChart()
        chart.add_data(Reference(sheet, min_col=1, min_row=1, max_row=2))
        sheet.add_chart(chart, "B2")
        self.w.save(self.draft)

    def test_rename_and_reference_with_unseen_titles(self):
        self.add_owner("Manager's plots")
        original = self.src.read_bytes(), self.draft.read_bytes()
        data, r = bind(self.src, self.draft, "Sheet17")
        wb = load_workbook(BytesIO(data))
        self.assertEqual(wb["Sheet17"]._charts[0].series[0].val.numRef.f, "'Sheet17'!$A$1:$A$2")
        self.assertEqual(r["reference_rewrites"], 1)
        self.assertEqual((self.src.read_bytes(), self.draft.read_bytes()), original)
        self.assertEqual(target("请在sheet17中绘制销售图表"), "Sheet17")

    def test_ambiguous_owners_must_not_be_guessed(self):
        self.add_owner("Graphics")
        self.add_owner("Dashboard")
        self.assertIsNone(bind(self.src, self.draft, "Sheet17")[0])
        self.assertIsNone(target("在Sheet17与Sheet18中绘制销售图表"))

    def test_existing_sheet_is_protected(self):
        self.add_owner("Graphics")
        self.assertIsNone(bind(self.src, self.draft, "Original")[0])

    def test_cross_sheet_formula_outside_supported_scope(self):
        self.add_owner("Graphics")
        self.w["Original"]["C2"] = "='Graphics'!A1"
        self.w.save(self.draft)
        self.assertEqual(bind(self.src, self.draft, "Sheet17"), (None, "unsupported-reference"))

    def test_witness_gate_never_accepts_an_exchange_or_invalid_candidate(self):
        base = {"valid": True, "facts": ["a"]}
        self.assertEqual(choose("CDF", {"reference": base, "C": {"valid": True, "facts": ["b"]},
            "D": {"valid": False, "facts": ["a", "c"]}, "F": {"valid": True, "facts": ["c", "a"]}}), "F")


if __name__ == "__main__":
    unittest.main()
