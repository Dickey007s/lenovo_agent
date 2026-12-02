"""Local source-only checks for OfficeVal 097/099; no formula evaluation."""
import math
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.chart import BarChart, PieChart
from openpyxl.utils.cell import range_boundaries


def _one(path):
    path = Path(path)
    return [path] if path.is_file() else sorted(path.glob("*.xlsx"))


def _values(book, data):
    """Follow only a literal internal one-dimensional A1 reference or literal points."""
    for typ in ("strRef", "numRef", "strLit", "numLit"):
        ref = getattr(data, typ, None)
        if ref is None:
            continue
        if typ.endswith("Lit"):
            pts = sorted(ref.pt, key=lambda p: p.idx)
            if [p.idx for p in pts] != list(range(len(pts))) or ref.ptCount != len(pts):
                return None
            return [p.v for p in pts]
        match = re.fullmatch(r"('(?:[^']|'')+'|[^!'\[\]]+)!([$]?[A-Z]+[$]?[1-9]\d*(?::[$]?[A-Z]+[$]?[1-9]\d*)?)", ref.f or "")
        if not match:
            return None
        sheet, address = match.groups()
        sheet = sheet.strip("'").replace("''", "'")
        if sheet not in book or "[" in sheet:
            return None
        a, b, c, d = range_boundaries(address)
        if (c-a+1)*(d-b+1) > 512 or (a != c and b != d):
            return None
        cells = [book[sheet].cell(i, j) for i in range(b,d+1) for j in range(a,c+1)]
        if any(cell.data_type in {"f", "e"} for cell in cells):
            return None
        return [cell.value for cell in cells]
    return None


def _number(value):
    if isinstance(value, bool):
        raise ValueError
    s = str(value).strip()
    n = float(s.rstrip("%")) / (100 if s.endswith("%") else 1)
    if not math.isfinite(n):
        raise ValueError
    return round(n, 8)


def verify(k, inputs: Path, delivery: Path) -> list[dict]:
    task = int(str(k).split("_")[-1])
    if task not in (97, 99):
        raise ValueError(k)
    [src] = _one(inputs)
    source = load_workbook(src).active
    heads = [(r, int(m[1])) for r in range(1,source.max_row+1)
             if (m := re.match(r"第(\d+)题", str(source.cell(r,1).value)))]
    files = _one(delivery)
    book = None
    unsupported = False
    if len(files) == 1:
        try:
            book = load_workbook(files[0])
            with ZipFile(files[0]) as z:
                unsupported = any("chartEx" in n or n.startswith("xl/media/") for n in z.namelist())
        except Exception:
            book = None
    sheet = book[source.title] if book and source.title in book else None
    changes = [c.coordinate for row in source.iter_rows() for c in row
               if sheet is not None and sheet[c.coordinate].value != c.value]
    result = []
    def add(id_, metric, kind, refs, protected, state, detail, progress):
        result.append(dict(id=id_, metric=metric, chart_kind=kind, source_refs=refs,
                           protected=protected, state=state, observed=detail, progress=progress))
    state = ("missing" if not files else "unknown" if book is None else
             "wrong" if sheet is None or changes else "correct")
    add("source_region", "source_preservation", "none",
        [source.title+"!"+source.calculate_dimension()], True, state,
        {"delivery_files":len(files), "sheet_present":sheet is not None,
         "changed_cells":changes}, float(state=="correct"))
    for i, (start,q) in enumerate(heads):
        if task == 99 and q < 4:
            continue
        end = heads[i+1][0]-1 if i+1<len(heads) else source.max_row
        kind = "pie" if task == 99 or q in (6,7,10,11,12,16) else "horizontal_bar"
        rows = [r for r in range(start+2,end+1) if source.cell(r,2).value is not None
                and source.cell(r,1).value != "本题有效填写人次"]
        refs = [f"{source.title}!A{start}:C{end}"]
        detail = {"question":q, "anchor_rows":[start,end], "right_of":"C"}
        score = 0.
        if not files:
            state, reason = "missing", "no_delivery"
        elif not rows:
            state, reason = "unknown", "no_source_distribution"
        elif book is None:
            state, reason = "unknown", "ambiguous_or_unreadable_workbook"
        elif sheet is None:
            state, reason = "wrong", "source_sheet_missing"
        else:
            charts = []
            unplaced = False
            for obj in sheet._charts:
                pos = getattr(obj.anchor, "_from", None)
                if pos is None:
                    unplaced = True
                elif start <= pos.row+1 <= end:
                    charts.append((pos.col, obj))
            if not charts:
                state, reason = ("unknown","unsupported_drawing") if unsupported or unplaced else ("missing","no_chart_in_question")
            elif len(charts) != 1:
                state, reason = "unknown", "multiple_charts_in_question"
            else:
                col, chart = charts[0]
                detail.update(anchor_column=col+1, actual_kind=type(chart).__name__)
                correct_type = (type(chart) is PieChart if kind=="pie" else
                                type(chart) is BarChart and chart.type=="bar")
                if col < 3 or not correct_type or len(chart.ser)!=1 or len(chart._charts)!=1:
                    state, reason, score = "wrong","placement_type_or_series",0.2
                else:
                    series = chart.ser[0]
                    labels, vals = _values(book, series.cat), _values(book, series.val)
                    if labels is None or vals is None:
                        state, reason, score = "unknown","unresolved_series",0.3
                    else:
                        expected_labels = [source.cell(r,1).value for r in rows]
                        try:
                            actual = Counter(zip(labels,map(_number,vals)))
                            matches = any(actual==Counter(zip(expected_labels,(_number(source.cell(r,j).value) for r in rows))) for j in (2,3))
                            matches = matches and len(labels)==len(vals)==len(rows)
                            if not matches:
                                state,reason,score = "wrong","source_pairs_differ",0.4
                            elif any(not isinstance(v,(int,float)) for v in vals):
                                state,reason,score = "unknown","numeric_series_stored_as_text",0.5
                            else:
                                state,reason,score = "correct","source_pairs_match",1.
                        except (TypeError, ValueError):
                            state,reason,score = "wrong","non_numeric_values",0.4
        detail["reason"] = reason
        add(f"q{q}_chart", "question_chart", kind, refs, False, state, detail, score)
    return result
