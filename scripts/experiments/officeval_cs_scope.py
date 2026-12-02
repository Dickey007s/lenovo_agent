"""Fail-closed drawing-scope check, independent of the official evaluator."""
from collections import Counter
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.xml.functions import tostring
from openpyxl.utils.cell import range_boundaries


def _read(path):
    path = Path(path)
    files = [path] if path.is_file() else list(path.glob("*.xlsx"))
    if len(files) != 1:
        raise ValueError("expected exactly one workbook")
    with ZipFile(files[0]) as z:
        if any("chartEx" in n for n in z.namelist()):
            raise ValueError("unsupported extended chart")
        nxml = sum(bool(re.fullmatch(r"xl/charts/chart\d+\.xml", n)) for n in z.namelist())
    w = load_workbook(files[0])
    objects = [(s.title,c) for s in w.worksheets for c in s._charts]
    if len(objects) != nxml:
        raise ValueError("cannot bind all chart parts")
    return w, objects


def _range(w, f):
    m = re.fullmatch(r"('(?:[^']|'')+'|[^!'\[\]]+)!([$]?[A-Z]+[$]?[1-9]\d*(?::[$]?[A-Z]+[$]?[1-9]\d*)?)", f or "")
    if not m:
        raise ValueError("unresolved chart formula")
    name, addr = m.groups()
    s = w[name.strip("'").replace("''","'")]
    a,b,c,d = range_boundaries(addr)
    if (c-a+1)*(d-b+1)>5000:
        raise ValueError("chart reference exceeds bounded scope")
    cells = [s.cell(r,col) for r in range(b,d+1) for col in range(a,c+1)]
    return tuple((cell.data_type, cell.value) for cell in cells)


def _tag(e):
    return e.tag.split("}")[-1]


def _xml(e):
    return (_tag(e),tuple(sorted(e.attrib.items())),e.text,tuple(_xml(k) for k in e))


def _snapshot(w, obj):
    sheet, chart = obj
    a = chart.anchor
    if not hasattr(a,"_from"):
        raise ValueError("cannot resolve chart anchor")
    anc = ET.fromstring(tostring(a.to_tree()))
    parts = tuple(_xml(e) for e in anc if _tag(e) in {"from","to","ext"})
    key = (sheet,_tag(anc),parts)
    root = ET.fromstring(tostring(chart._write()))
    series = {}
    for pi,plot in enumerate(chart._charts):
        for si,s in enumerate(plot.ser):
            el = ET.fromstring(tostring(s.to_tree()))
            raw = _xml(el)
            deps = tuple(_range(w,e.text) for e in el.iter() if _tag(e)=="f")
            label = getattr(s.tx,"v",None)
            if not label and getattr(s.tx,"strRef",None):
                label = _range(w,s.tx.strRef.f)[0][1]
            series[pi,si] = (raw,deps,label,plot.tagname,getattr(plot,"type",None))
    for parent in root.iter():
        for child in list(parent):
            if _tag(child)=="ser":
                parent.remove(child)
    return dict(key=key,sheet=sheet,sheet_pos=w.sheetnames.index(sheet),row=a._from.row+1,col=a._from.col+1,
                frame=_xml(root),series=series)


def _signature(c):
    return (c["key"],c["frame"],tuple(sorted(c["series"].items())))


def _survey(before,after,assigned):
    regions = []
    for req in assigned:
        obs = req["observed"]
        start,end = obs["anchor_rows"]
        sheet = req["source_refs"][0].rsplit("!",1)[0]
        if req["metric"]!="question_chart" or req["id"]!=f"q{obs['question']}_chart" or not 0<start<=end:
            raise ValueError("invalid survey assignment")
        regions.append((sheet,start,end))
    def partition(items, check_right=False):
        outside,counts = Counter(),Counter()
        for c in items:
            matches = [g for g in regions if c["sheet"]==g[0] and g[1]<=c["row"]<=g[2]]
            if not matches:
                outside[_signature(c)] += 1
            elif len(matches)!=1:
                raise ValueError("overlapping survey assignments")
            else:
                if check_right and c["col"]<=3:
                    raise ValueError("assigned chart not anchored to the right")
                counts[matches[0]] += 1
        return outside,counts
    old,oc = partition(before)
    new,nc = partition(after,True)
    if old!=new:
        raise ValueError("unassigned survey drawing or referenced data changed")
    for g in regions:
        if nc[g]>1 or nc[g]<oc[g]:
            raise ValueError("assigned question chart removed or duplicated")


def _kind(ser):
    return {"lineChart":"line","barChart":"column" if ser[4]=="col" else "bar"}.get(ser[3],"unsupported")


def _finance(before,after,assigned):
    external = lambda cs: Counter(_signature(c) for c in cs if c["sheet_pos"]!=1)
    if external(before)!=external(after):
        raise ValueError("drawing outside the second financial worksheet changed")
    before = [c for c in before if c["sheet_pos"]==1]
    after = [c for c in after if c["sheet_pos"]==1]
    by_anchor = {c["key"]:c for c in after}
    if len(by_anchor)!=len(after) or len({c["key"] for c in before})!=len(before):
        raise ValueError("ambiguous coincident chart anchors")
    writable, fresh = {}, []
    for r in assigned:
        obs = r["observed"]
        candidates = list(obs.get("candidates",[]))
        if not candidates and ("chart_index" in obs or obs.get("chart_indices")):
            indices = obs.get("chart_indices",[obs.get("chart_index")])
            for ci in indices:
                if not isinstance(ci,int) or not 0<=ci<len(before):
                    raise ValueError("invalid pre-edit chart index")
                candidates.extend({"chart_index":ci,"plot_index":pi,"series_index":si}
                                  for (pi,si),s in before[ci]["series"].items() if _matches(r,s))
            if not candidates:
                raise ValueError("chart index does not contain the assigned metric")
        if not candidates and r["state"]=="missing":
            fresh.append(r)
            continue
        if len(candidates)!=1:
            raise ValueError("cannot resolve assigned financial series")
        t = candidates[0]
        ci,pi,si = (t[n] for n in ("chart_index","plot_index","series_index"))
        if not (isinstance(ci,int) and 0<=ci<len(before)):
            raise ValueError("invalid pre-edit chart index")
        key = (ci,pi,si)
        if key in writable:
            raise ValueError("duplicate series assignment")
        writable[key] = r
    for ci,c in enumerate(before):
        new = by_anchor.pop(c["key"],None)
        if new is None:
            raise ValueError("existing financial chart removed or moved")
        if c["frame"]!=new["frame"] or set(c["series"])!=set(new["series"]):
            raise ValueError("existing chart frame or series inventory changed")
        for (pi,si),s in c["series"].items():
            dest = new["series"][pi,si]
            r = writable.pop((ci,pi,si),None)
            if r:
                if not _matches(r,s) or not _matches(r,dest):
                    raise ValueError("financial metric/plot binding changed")
            elif s!=dest:
                raise ValueError("unassigned financial series or referenced data changed")
    if writable:
        raise ValueError("assigned series absent before edit")
    for c in by_anchor.values():
        if not c["series"]:
            raise ValueError("unassigned empty chart")
        for s in c["series"].values():
            matches = [r for r in fresh if _matches(r,s)]
            if len(matches)!=1:
                raise ValueError("new series not bound to a unique missing metric")
            fresh.remove(matches[0])


def _matches(r,s):
    labels = {r["metric"], *re.findall(r"[^()]+",r["metric"])}
    return s[2] in labels and r["chart_kind"]==_kind(s)


def scope(k,before_delivery:Path,after_delivery:Path,assigned:list[dict])->dict:
    try:
        task = int(str(k).split("_")[-1])
        if task not in (89,97,99):
            raise ValueError("unsupported chart task")
        before,after = ([_snapshot(w,o) for o in objs] for w,objs in
                        (_read(before_delivery),_read(after_delivery)))
        (_finance if task==89 else _survey)(before,after,assigned)
    except Exception as exc:
        return {"ok":False,"reasons":[f"{type(exc).__name__}: {exc}"]}
    return {"ok":True,"reasons":[]}
