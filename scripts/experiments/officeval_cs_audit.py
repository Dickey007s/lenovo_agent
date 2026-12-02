"""Independent CS01 semantic slice: 089 native line/column series on worksheet 2.

Checks every report period, not layout, presentation quality, or all OfficeVal tasks.
No Excel execution, external links, macros, official graders or model calls.
"""
import ast
import math
import operator
import re
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.chart import AreaChart, BarChart, LineChart, ScatterChart
from openpyxl.utils.cell import range_boundaries


SPEC = (("B", "毛利率", "line"), ("C", "净利率", "line"),
        ("B", "毛利率", "column"), ("C", "净利率", "column"),
        ("D", "净资产收益率(ROE)", "line"), ("H", "资产负债率", "line"),
        ("K", "营业收入增长率", "line"), ("L", "净利润增长率", "line"))
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv}
CELL = r"[A-Z]{1,3}[1-9][0-9]{0,6}"


def splitref(ref, default):
    s, sep, r = ref.rpartition("!")
    sheet = s.strip("'").replace("''", "'") if sep else default
    if "[" in sheet or "]" in sheet:
        raise ValueError("external")
    return sheet, r.replace("$", "")


def value(wb, sheet, coord, depth=0):
    if depth > 10 or sheet not in wb or not re.fullmatch(CELL, coord):
        raise ValueError("unsupported reference")
    v = wb[sheet][coord].value
    if not isinstance(v, str) or not v.startswith("="):
        return v
    formula = v[1:].strip()
    if len(formula) > 128:
        raise ValueError("unsupported formula")
    target, address = splitref(formula, sheet)
    if re.fullmatch(CELL, address):
        return value(wb, target, address, depth + 1)
    m = re.fullmatch(r"IFERROR\(([^,]+),0\)", formula)
    expr = m[1] if m else formula
    if not re.fullmatch(r"[A-Z0-9.()+*/$ -]+", expr):
        raise ValueError("unsupported formula")
    def calc(node):
        if isinstance(node, ast.Name):
            item = value(wb, sheet, node.id, depth + 1)
            return 0 if item is None else item
        if isinstance(node, ast.Constant) and type(node.value) in (float, int):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](calc(node.left), calc(node.right))
        raise ValueError("unsupported arithmetic")
    try:
        return calc(ast.parse(expr.replace("$", ""), mode="eval").body)
    except ZeroDivisionError:
        if m:
            return 0
        raise


def vector(wb, field, default):
    for name in ("numRef", "strRef"):
        ref = getattr(field, name, None)
        if ref is not None:
            s, a = splitref(ref.f, default)
            if not re.fullmatch(CELL + "(?::" + CELL + ")?", a):
                raise ValueError("unsupported range")
            x,y,X,Y = range_boundaries(a)
            if s not in wb or (x != X and y != Y) or max(X-x,Y-y) > 1024:
                raise ValueError("unsupported range")
            return [value(wb,s,c.coordinate) for row in wb[s][a if ":" in a else a+":"+a] for c in row], ref.f
    raise ValueError("missing or unsupported reference")


def files(p):
    p = Path(p)
    return [p] if p.is_file() else sorted(p.glob("*.xlsx"))


def verify(k, inputs, delivery):
    if str(k).split("_")[-1].lstrip("0") != "89":
        raise ValueError("unsupported task: " + str(k))
    orig = load_workbook(files(inputs)[0])
    src = orig.worksheets[0]
    periods = [src[f"A{i}"].value for i in range(4,13)]
    outs = files(delivery)
    wb = None
    if len(outs) == 1:
        try:
            wb = load_workbook(outs[0])
        except Exception:
            pass
    protected = bool(wb and src.title in wb and all(
        wb[src.title][c.coordinate].value == c.value for row in src for c in row
        if c.value is not None))
    dst = wb.worksheets[1] if wb and len(wb.worksheets)>1 else None
    result = []
    aliases = {}
    for _,name,_ in SPEC:
        for alias in [name,*re.findall(r"[^()]+",name)]:
            aliases[alias] = name
    for col, metric, kind in SPEC:
        expected = dict(zip(periods,[value(orig,src.title,f"{col}{i}") for i in range(4,13)]))
        state = "unknown" if outs and not wb else "missing"
        evidence = {}
        count = 0
        candidates = []
        for ci,top in enumerate(dst._charts if dst else []):
            for gi,chart in enumerate(top._charts):
                if kind=="line" and isinstance(chart,(AreaChart,ScatterChart)) and state=="missing":
                    state,evidence="unknown",{"reason":"alternate trend encoding not verified"}
                if not (isinstance(chart,LineChart) if kind=="line" else
                        isinstance(chart,BarChart) and chart.type=="col"):
                    continue
                for si,series in enumerate(chart.ser):
                    obs = dict(chart_index=ci,plot_index=gi,series_index=si,
                               plot_count=len(top._charts),series_count=len(chart.ser))
                    bound = False
                    matched = 0
                    try:
                        title = series.tx
                        label = getattr(title,"v",None)
                        if getattr(title,"strRef",None):
                            label = vector(wb,title,dst.title)[0][0]
                        label = aliases.get(label,label)
                        obs["label"] = label
                        if label in {s[1] for s in SPEC} and label!=metric:
                            continue
                        raw = getattr(getattr(series.val,"numRef",None),"f",None)
                        if raw:
                            sh,addr = splitref(raw,dst.title)
                            obs["values"] = raw
                            bound = sh==src.title and bool(re.fullmatch(col+r"\d+:"+col+r"\d+",addr))
                        bound = bound or label==metric
                        vals, obs["values"] = vector(wb,series.val,dst.title)
                        cats, obs["categories"] = vector(wb,series.cat,dst.title)
                        if any(x is None for x in cats+vals):
                            raise ValueError("unresolved cells")
                        obs["mismatches"] = [
                            {"period":str(t),"observed":v,"expected":expected.get(t)}
                            for t,v in zip(cats,vals) if t not in expected or not
                            (type(v) in (int,float) and math.isclose(v,expected[t],rel_tol=1e-7,abs_tol=1e-10))]
                        matched = len({t for t,v in zip(cats,vals) if t in expected and
                                      isinstance(v,(float,int)) and math.isclose(v,expected[t],rel_tol=1e-7,abs_tol=1e-10)})
                        status = "correct" if (matched==len(expected)==len(vals)==len(cats)
                                              and len(set(cats))==len(expected)) else "wrong"
                        if status=="wrong":
                            # An unrelated series is not evidence this metric was attempted.
                            sh, addr = splitref(obs["values"],dst.title)
                            if (label != metric and not (sh==src.title and re.fullmatch(
                                col+r"\d+:"+col+r"\d+",addr)) and not
                                (len(vals)==len(expected) and vals==list(expected.values()))):
                                continue
                    except (ValueError, TypeError, AttributeError, ArithmeticError, SyntaxError, KeyError) as exc:
                        status = "unknown"
                        obs["reason"] = str(exc)
                    if bound or status!="unknown":
                        candidates.append(dict(obs,state=status,matched_periods=matched))
                    priority = {"missing":0,"unknown":1,"wrong":2,"correct":3}
                    if (priority[status],matched) > (priority[state],count):
                        state,evidence,count = status,obs,matched
        if candidates:
            # The least-supported bound series controls; an extra correct plot cannot repair it.
            worst = min(candidates,key=lambda c:(
                {"wrong":0,"unknown":1,"correct":2}[c["state"]],c["matched_periods"]))
            state,count,evidence=worst["state"],worst["matched_periods"],dict(worst)
            if len({c["state"] for c in candidates})>1:
                evidence["reason"]="conflicting candidate series; repair the indexed existing series"
        evidence.update(matched_periods=count,total_periods=len(periods),candidates=candidates,
                        index_base=0)
        result.append(dict(id=f"089-{col}-{kind}",metric=metric,chart_kind=kind,
                           source_refs=[f"{src.title}!A4:A12",f"{src.title}!{col}4:{col}12"],
                           protected=protected,state=state,observed=evidence,
                           progress=count/len(periods)))
    return result
