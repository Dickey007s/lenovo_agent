"""Post-hoc deterministic survey writer; independent of both authored arms."""
from pathlib import Path
import re

from openpyxl import load_workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor


def edit(obj, assigned:list[dict], source_path:Path):
    if not assigned:
        return
    path = Path(source_path)
    if path.is_dir():
        [path] = sorted(path.glob("*.xlsx"))
    srcbook = load_workbook(path, read_only=True)
    try:
        source = srcbook.worksheets[0]
        sheet = obj[source.title]
        rows = list(source.values)
        heads = [(i,int(m[1])) for i,row in enumerate(rows,1)
                 if (m:=re.match(r"第(\d+)题",str(row[0])))]
        if len({q for _,q in heads})!=len(heads):
            raise ValueError("ambiguous source question")
        regions = {q:(i,heads[j+1][0]-1 if j+1<len(heads) else len(rows))
                   for j,(i,q) in enumerate(heads)}
        planned = {}
        for req in assigned:
            q=req["observed"]["question"]
            if req["metric"]!="question_chart" or req["id"]!=f"q{q}_chart" or q in planned:
                raise ValueError("invalid survey assignment")
            start,end=regions[q]
            if list(req["observed"]["anchor_rows"])!=[start,end]:
                raise ValueError("question source boundary changed")
            if tuple(rows[start][:2])!=("选项","小计"):
                raise ValueError("question has no tabulated source distribution")
            options=[]
            for row in rows[start+1:end]:
                if row[0]=="本题有效填写人次":
                    break
                if not isinstance(row[0],str) or not re.fullmatch(r"[0-9]+",str(row[1])):
                    raise ValueError("unresolved category/count")
                options.append((row[0],int(row[1])))
            else:
                raise ValueError("cannot establish end of question data")
            kind=req["chart_kind"]
            if not options or kind not in ("pie","horizontal_bar"):
                raise ValueError("unsupported survey chart assignment")
            for chart in sheet._charts:
                if not hasattr(chart.anchor,"_from"):
                    raise ValueError("unresolved chart anchor")
            planned[q]=(start,end,kind,options)
    finally:
        srcbook.close()

    # A newly allocated sheet never overwrites old helpers or their dependencies.
    helper=obj.create_sheet("CS_question_data")
    helper.append(("question","option","count"))
    helper.column_dimensions["B"].width=60
    for q,(start,end,kind,options) in planned.items():
        first=helper.max_row+1
        for label,n in options:
            helper.append((q,label,n))
        last=helper.max_row
        sheet._charts[:]=[c for c in sheet._charts if not start<=c.anchor._from.row+1<=end]
        chart=PieChart() if kind=="pie" else BarChart()
        if kind=="horizontal_bar":
            chart.type="bar"
            chart.legend=None
        else:
            chart.legend.position="r"
        chart.title=f"第{q}题"
        chart.add_data(Reference(helper,min_col=3,min_row=first,max_row=last))
        chart.set_categories(Reference(helper,min_col=2,min_row=first,max_row=last))
        # Cell-relative corners track the actual question row heights, even after resize.
        chart.anchor=TwoCellAnchor(
            _from=AnchorMarker(col=4,row=start-1,colOff=19050,rowOff=19050),
            to=AnchorMarker(col=21,row=end-1),
        )
        sheet.add_chart(chart)
