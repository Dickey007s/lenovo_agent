import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from officeval_hg_chart_probe import requested, native_counts


class ChartProbe(unittest.TestCase):
    def test_scope_direction_series_and_orphans(self):
        units=[{"name":"out.xlsx"}]
        self.assertEqual(requested("请创建横向条形图、柱形图和饼状图。",units)[0],["bar","col","pie"])
        for s in ("请创建趋势图。","不要添加折线图。","请创建柱形图或饼图。"):
            self.assertFalse(requested(s,units)[0])
        self.assertFalse(requested("请插入折线图。",[{"name":"out.pptx"}])[0])
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"charts.xlsx"
            wb=Workbook();ws=wb.active
            ws.append([1]);ws.append([2])
            for i, kind in enumerate(("col","bar","pie","line","empty")):
                c=PieChart() if kind=="pie" else LineChart() if kind in ("line","empty") else BarChart()
                if kind in ("col","bar"): c.type=kind
                if kind!="empty": c.add_data(Reference(ws,min_col=1,min_row=1,max_row=2))
                ws.add_chart(c,f"C{1+15*i}")
            wb.save(p)
            with ZipFile(p,"a") as z:
                z.writestr("xl/charts/chart999.xml",z.read("xl/charts/chart1.xml"))
            self.assertEqual(native_counts(p),dict(col=1,bar=1,pie=1,line=1))


if __name__=="__main__":
    unittest.main()
