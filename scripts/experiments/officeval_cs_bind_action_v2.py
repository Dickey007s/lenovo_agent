"""Execute a proposed chart binding; never infer the intended metric or range."""
import math
import re
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.chart import LineChart, BarChart, PieChart
from openpyxl.chart.data_source import AxDataSource, NumDataSource, NumRef, StrRef
from openpyxl.chart.series import Series
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor
from openpyxl.utils.cell import absolute_coordinate, get_column_letter, quote_sheetname, range_boundaries


def _binding_range(sheet, address):
    atom = r"\$?[A-Z]{1,3}\$?[1-9]\d{0,6}"
    if not isinstance(address,str) or not re.fullmatch(atom + ":" + atom,address):
        raise ValueError("expected bounded literal A1 range")
    a,b,c,d=range_boundaries(address)
    if (a>c or b>d or c>sheet.max_column or d>sheet.max_row or
            (a!=c and b!=d) or (c-a+1)*(d-b+1)>512):
        raise ValueError("range outside source bounds or not a vector")
    vals=[cell.value for row in sheet.iter_rows(min_col=a,max_col=c,min_row=b,max_row=d)
          for cell in row]
    if any(v is None for v in vals):
        raise ValueError("empty source cell")
    return quote_sheetname(sheet.title)+"!"+absolute_coordinate(address),vals


def _binding_number(v):
    if type(v) in (int,float):
        n=float(v)
    elif isinstance(v,str) and re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)%?",v.strip()):
        s=v.strip()
        n=float(s.rstrip("%"))/(100 if s.endswith("%") else 1)
    else:
        raise ValueError("non-numeric survey data")
    if not math.isfinite(n):
        raise ValueError("nonfinite source")
    return n


def edit(obj, actions, ownership, source_path):
    """Validate a complete package before touching any existing chart or worksheet."""
    if not isinstance(actions,list) or not isinstance(ownership,list):
        raise ValueError("actions and ownership must be lists")
    fields={"id","kind","source_sheet","categories","values","target_sheet","anchor"}
    byid={r["id"]:r.get("observed",r) for r in ownership}
    if (not byid or len(byid)!=len(ownership) or len(actions)!=len(byid)
            or any(not isinstance(a,dict) or set(a)!=fields or not all(
                isinstance(v,str) for v in a.values()) for a in actions)
            or {a["id"] for a in actions}!=set(byid)):
        raise ValueError("unexpected schema, duplicate, missing, or out-of-package id")
    path=Path(source_path)
    if path.is_dir():
        [path]=path.glob("*.xlsx")
    source=load_workbook(path,read_only=False)
    changes=[]
    used=set()
    try:
        for action in actions:
            owner=byid[action["id"]]
            kind=action["kind"]
            name=action["source_sheet"]
            target=action["target_sheet"]
            if name not in source.sheetnames or name not in obj.sheetnames or target not in obj.sheetnames:
                raise ValueError("source or target sheet absent")
            src=source[name]
            dst=obj[target]
            cf,cats=_binding_range(src,action["categories"])
            vf,vals=_binding_range(src,action["values"])
            if len(cats)!=len(vals):
                raise ValueError("unequal vector lengths")
            category=AxDataSource(strRef=StrRef(f=cf))
            if owner.get("candidates"):
                if action["anchor"]!="existing" or dst!=obj.worksheets[1]:
                    raise ValueError("must update existing financial chart")
                candidates=owner["candidates"]
                if len(candidates)!=1:
                    raise ValueError("ambiguous series ownership")
                cand=candidates[0]
                key=tuple(cand[n] for n in ("chart_index","plot_index","series_index"))
                if key in used or any(type(i)!=int or i<0 for i in key):
                    raise ValueError("invalid owned indices")
                used.add(key)
                try:
                    plot=dst._charts[key[0]]._charts[key[1]]
                    series=plot.ser[key[2]]
                except IndexError as exc:
                    raise ValueError("absent owned series") from exc
                if not ((isinstance(plot,LineChart) and kind=="line") or
                        (isinstance(plot,BarChart) and plot.type=="col" and kind=="column")):
                    raise ValueError("cannot change existing plot kind")
                changes.append(("existing",series,category,NumDataSource(numRef=NumRef(f=vf))))
            else:
                anchor=action["anchor"]
                if ("anchor_rows" not in owner or dst.title!=source.worksheets[0].title or
                        not re.fullmatch(r"[A-Z]{1,3}[1-9]\d{0,6}",anchor)):
                    raise ValueError("target outside owned survey region")
                col,row,_,_=range_boundaries(anchor)
                start,end=owner["anchor_rows"]
                key=(target,start,end)
                if key in used or not (4<=col<=16384 and start<=row<=end):
                    raise ValueError("unowned or duplicate question region")
                used.add(key)
                for chart in dst._charts:
                    point=getattr(chart.anchor,"_from",None)
                    oldrow=(point.row+1 if point is not None else
                            range_boundaries(chart.anchor)[1] if isinstance(chart.anchor,str) else None)
                    if oldrow is None or start<=oldrow<=end:
                        raise ValueError("cannot append chart to occupied or ambiguous region")
                if kind=="pie":
                    chart=PieChart()
                elif kind=="horizontal_bar":
                    chart=BarChart()
                    chart.type="bar"
                else:
                    raise ValueError("unsupported proposed survey chart kind")
                numbers=[_binding_number(v) for v in vals]
                chart.title=action["id"]
                frame=TwoCellAnchor(_from=AnchorMarker(col=col-1,row=row-1),
                                    to=AnchorMarker(col=min(16383,col+6),row=end))
                if frame.to.col==frame._from.col:
                    raise ValueError("no chart width available at right sheet edge")
                changes.append(("new",dst,chart,(frame,category,cf,vf,numbers)))
    finally:
        source.close()
    helper=None
    for op,x,y,z in changes:
        if op=="new":
            if helper is None:
                helper=obj.create_sheet("CS02_data")
                helper.append(["source_categories","source_values","source_cell","number"])
            anchor,category,cf,vf,numbers=z
            name,addr=vf.rsplit("!",1)
            a,b,c,d=range_boundaries(addr)
            first=helper.max_row+1
            for i,n in enumerate(numbers):
                cell=get_column_letter(a+i if a!=c else a)+str(b+i if b!=d else b)
                helper.append([cf,vf,name+"!"+cell,n])
            formula=quote_sheetname(helper.title)+f"!$D${first}:$D${helper.max_row}"
            y.ser.append(Series(cat=category,val=NumDataSource(numRef=NumRef(f=formula))))
            x.add_chart(y,anchor)
        else:
            x.cat,x.val=y,z
    return {"applied":[a["id"] for a in actions]}
