import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path

from docx import Document
from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart import LineChart
from pptx import Presentation

from scripts.experiments.officeval_fix20_plus import choose_plus


def _save_pptx(path, title):
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = title
    prs.save(path)


def _survey(path, questions, chart_questions=()):
    wb = Workbook()
    ws = wb.active
    ws.title = "Survey"
    row = 1
    for q in questions:
        ws.cell(row, 1, f"第{q}题")
        ws.cell(row + 1, 1, "选项")
        ws.cell(row + 1, 2, "人数")
        ws.cell(row + 2, 1, "甲")
        ws.cell(row + 2, 2, 10)
        ws.cell(row + 3, 1, "乙")
        ws.cell(row + 3, 2, 20)
        if q in chart_questions:
            if q in (4, 6):
                chart = PieChart()
            else:
                chart = BarChart()
                chart.type = "bar"
            chart.add_data(Reference(ws, min_col=2, min_row=row + 1, max_row=row + 3), titles_from_data=True)
            chart.set_categories(Reference(ws, min_col=1, min_row=row + 2, max_row=row + 3))
            chart.anchor = "D" + str(row)
            ws.add_chart(chart)
        row += 5
    wb.save(path)


class Fix20PlusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.base = self.root / "base"
        self.candidate = self.root / "candidate"
        self.source = self.root / "source"
        for path in (self.base, self.candidate, self.source):
            path.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_explicit_slide_title_gain_is_native_and_accepted(self):
        name = "deck.pptx"
        _save_pptx(self.base / name, "Old")
        _save_pptx(self.candidate / name, "Summary")
        contract = {"units": [{"name": name}], "checks": []}
        result = choose_plus("officeval_x", "将第1页标题设置为“Summary”。", contract,
                             self.base, self.candidate, {"accepted": True})
        self.assertTrue(result["accepted"])
        self.assertEqual(result["gate_changes"]["w_newly_satisfied_titles"], ["title.slide.1"])

    def test_nonexplicit_negative_or_visual_constraints_are_unknown_and_inherit_v(self):
        name = "deck.pptx"
        _save_pptx(self.base / name, "Old")
        _save_pptx(self.candidate / name, "Old")
        result = choose_plus("officeval_x", "不要把首页标题当作定稿，视觉上更突出即可。",
                             {"units": [{"name": name}], "checks": []}, self.base,
                             self.candidate, {"accepted": True})
        self.assertTrue(result["accepted"])
        self.assertFalse(result["gate_changes"]["w_added_gate"])
        self.assertEqual(result["gate_changes"]["w_gate_coverage"], "inherited_v")

    def test_parented_docx_subheading_uses_native_heading_objects(self):
        name = "report.docx"
        for folder, child in ((self.base, "Old subheading"), (self.candidate, "Method")):
            doc = Document()
            doc.add_heading("Research", level=1)
            if child:
                doc.add_heading(child, level=2)
            doc.save(folder / name)
        result = choose_plus("officeval_x", "在“Research”章节下新增小节标题“Method”。",
                             {"units": [{"name": name}], "checks": []}, self.base,
                             self.candidate, {"accepted": True})
        self.assertTrue(result["accepted"])
        self.assertEqual(result["checks"]["titles"][0]["after"], "pass")

    def test_frozen_cs_audit_accepts_new_correct_chart_even_if_v_rejected(self):
        name = "ledger.xlsx"
        source_path = self.source / name
        _survey(source_path, [6])
        shutil.copyfile(source_path, self.base / name)
        _survey(self.candidate / name, [6], [6])
        contract = {"units": [{"name": name, "base": name}], "checks": [],
                    "inputs": {name: hashlib.sha256(source_path.read_bytes()).hexdigest()}}
        task = {"id": "officeval_097", "source_dir": self.source,
                "inputs": contract["inputs"]}
        result = choose_plus(task, "在每道题右边插入图表。", contract, self.base,
                             self.candidate, {"accepted": False, "rejection_reasons": ["no_verifiable_improvement"]})
        self.assertTrue(result["accepted"])
        self.assertEqual(result["gate_changes"]["w_chart_gains"], ["q6_chart"])
        self.assertEqual(result["checks"]["chart_source_protection"]["state"], "pass")

    def test_frozen_cs_audit_099_uses_question_scoped_pie_correctness(self):
        name = "survey.xlsx"
        source_path = self.source / name
        _survey(source_path, [4])
        shutil.copyfile(source_path, self.base / name)
        _survey(self.candidate / name, [4], [4])
        contract = {"units": [{"name": name}], "checks": [],
                    "inputs": {name: hashlib.sha256(source_path.read_bytes()).hexdigest()}}
        task = {"id": "officeval_099", "source_dir": self.source, "inputs": contract["inputs"]}
        result = choose_plus(task, "从第四题起插入饼图。", contract, self.base,
                             self.candidate, {"accepted": False})
        self.assertTrue(result["accepted"])
        self.assertEqual(result["gate_changes"]["w_chart_gains"], ["q4_chart"])

    def test_frozen_cs_audit_089_uses_each_source_bound_metric(self):
        name = "finance.xlsx"
        src = Workbook()
        ws = src.active
        ws.title = "Source"
        cols = {"A": "Period", "B": "毛利率", "C": "净利率", "D": "净资产收益率(ROE)",
                "H": "资产负债率", "K": "营业收入增长率", "L": "净利润增长率"}
        for col, title in cols.items():
            ws[f"{col}3"] = title
        for i in range(4, 13):
            ws[f"A{i}"] = 2013 + i
            for n, col in enumerate(("B", "C", "D", "H", "K", "L"), 1):
                ws[f"{col}{i}"] = n * i / 100
        source_path = self.source / name
        src.save(source_path)
        shutil.copyfile(source_path, self.base / name)
        out = Workbook()
        srcws = out.active
        srcws.title = "Source"
        from openpyxl import load_workbook
        raw = load_workbook(source_path, data_only=False)
        for row in raw["Source"].iter_rows():
            for cell in row:
                if cell.value is not None:
                    srcws[cell.coordinate] = cell.value
        charts = out.create_sheet("Charts")
        spec = [("B", "line"), ("C", "line"), ("B", "col"), ("C", "col"),
                ("D", "line"), ("H", "line"), ("K", "line"), ("L", "line")]
        for i, (col, kind) in enumerate(spec):
            chart = BarChart() if kind == "col" else LineChart()
            if kind == "col":
                chart.type = "col"
            chart.add_data(Reference(srcws, min_col=ord(col) - ord("A") + 1, min_row=3, max_row=12),
                           titles_from_data=True)
            chart.set_categories(Reference(srcws, min_col=1, min_row=4, max_row=12))
            chart.anchor = f"A{i * 15 + 1}"
            charts.add_chart(chart)
        out.save(self.candidate / name)
        raw.close()
        contract = {"units": [{"name": name, "base": name}], "checks": [],
                    "inputs": {name: hashlib.sha256(source_path.read_bytes()).hexdigest()}}
        task = {"id": "officeval_089", "source_dir": self.source, "inputs": contract["inputs"]}
        result = choose_plus(task, "制作趋势图和柱形图。", contract, self.base,
                             self.candidate, {"accepted": False})
        self.assertTrue(result["accepted"])
        self.assertEqual(len(result["gate_changes"]["w_chart_gains"]), 8)
        self.assertEqual(result["checks"]["chart_source_protection"]["state"], "pass")

    def test_chart_requirement_regression_blocks_other_chart_gain(self):
        name = "ledger.xlsx"
        source_path = self.source / name
        _survey(source_path, [6, 8])
        _survey(self.base / name, [6, 8], [6])
        _survey(self.candidate / name, [6, 8], [8])
        contract = {"units": [{"name": name}], "checks": [],
                    "inputs": {name: hashlib.sha256(source_path.read_bytes()).hexdigest()}}
        task = {"id": "officeval_097", "source_dir": self.source,
                "inputs": contract["inputs"]}
        result = choose_plus(task, "在每道题右边插入图表。", contract, self.base,
                             self.candidate, {"accepted": True})
        self.assertFalse(result["accepted"])
        self.assertIn("native_chart_or_source_regression", result["reasons"])

    def test_source_mismatch_blocks_chart_extension(self):
        name = "ledger.xlsx"
        _survey(self.source / name, [6])
        shutil.copyfile(self.source / name, self.base / name)
        shutil.copyfile(self.source / name, self.candidate / name)
        contract = {"units": [{"name": name}], "checks": [],
                    "inputs": {name: "0" * 64}}
        task = {"id": "officeval_099", "source_dir": self.source,
                "inputs": contract["inputs"]}
        result = choose_plus(task, "在每道题右边插入图表。", contract, self.base,
                             self.candidate, {"accepted": True})
        self.assertFalse(result["accepted"])
        self.assertEqual(result["checks"]["chart_source_protection"]["state"], "fail")

    def test_empty_contract_evidence_inherits_v_and_reports_coverage(self):
        name = "report.docx"
        Document().save(self.base / name)
        Document().save(self.candidate / name)
        result = choose_plus("officeval_x", "请改善版式。", {"units": [{"name": name}], "checks": []},
                             self.base, self.candidate, {"accepted": True})
        self.assertTrue(result["accepted"])
        self.assertEqual(result["gate_changes"]["w_gate_coverage"], "inherited_v")

    def test_existing_v_regression_remains_a_hard_rejection(self):
        name = "report.docx"
        Document().save(self.base / name)
        Document().save(self.candidate / name)
        result = choose_plus("officeval_x", "请改善版式。", {"units": [{"name": name},], "checks": []},
                             self.base, self.candidate,
                             {"accepted": True, "checks": {"regressed": ["check.old"]}})
        self.assertFalse(result["accepted"])
        self.assertIn("V_check_regression", result["reasons"])


if __name__ == "__main__":
    unittest.main()
