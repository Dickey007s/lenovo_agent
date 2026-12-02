"""Read-only artifact inventory, independent of task instructions and grades."""
from collections import Counter
import json
from pathlib import Path
import posixpath
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from officeval_hg_chart_probe import A,C,D,P,R,S,REPO


def inspect(path):
    with ZipFile(path) as z:
        files=set(z.namelist())
        if len(files)!=len(z.namelist()) or len(files)>20000: raise ValueError("ZIP bounds")
        cache={}
        budget=48*1024**2
        def xml(n):
            nonlocal budget
            if n not in cache:
                size=z.getinfo(n).file_size
                if size>min(12*1024**2,budget): raise ValueError("XML bounds")
                budget-=size
                b=z.read(n)
                if b"<!" in b or b"\0" in b: raise ValueError("unsupported XML")
                cache[n]=ET.fromstring(b)
            return cache[n]
        def link(parent,node,kind):
            d,n=posixpath.split(parent)
            side=posixpath.join(d,"_rels",n+".rels")
            if side not in files: return
            hits=[e for e in xml(side).findall(f"{{{P}}}Relationship")
                  if e.get("Id")==node.get(f"{{{R}}}id") and e.get("Type")==R+"/"+kind
                  and e.get("TargetMode","Internal")=="Internal"]
            if len(hits)!=1: return
            t=unquote(hits[0].get("Target",""))
            if not t or any(x in t for x in ("\\",":","?","#")): return
            t=posixpath.normpath(t.lstrip("/") if t.startswith("/") else posixpath.join(d,t))
            if t in files: return t
        book="xl/workbook.xml"
        found={}
        for s in xml(book).findall(f"{{{S}}}sheets/{{{S}}}sheet"):
            ws=link(book,s,"worksheet")
            if not ws: continue
            for d in xml(ws).findall(f"{{{S}}}drawing"):
                dr=link(ws,d,"drawing")
                if not dr: continue
                for anchor in xml(dr):
                    if anchor.tag not in {f"{{{D}}}"+i for i in ("absoluteAnchor","twoCellAnchor","oneCellAnchor")}: continue
                    for node in anchor.findall(f"{{{D}}}graphicFrame/{{{A}}}graphic/{{{A}}}graphicData[@uri='{C}']/{{{C}}}chart"):
                        ch=link(dr,node,"chart")
                        if not ch or ch in found: continue
                        kinds=set()
                        for plot in xml(ch).findall(f"{{{C}}}chart/{{{C}}}plotArea"):
                            for t in plot:
                                if not t.tag.startswith("{"+C+"}") or not t.tag.endswith("Chart"): continue
                                name=t.tag.split("}")[-1]
                                direction=t.find(f"{{{C}}}barDir")
                                if direction is not None: name+=":"+direction.get("val","?")
                                if t.find(f"{{{C}}}ser") is None: name+="(无系列)"
                                kinds.add(name)
                        found[ch]="+".join(sorted(kinds)) or "未识别图类"
        return len(found),Counter(found.values())


def report(root):
    m=json.loads((root/"manifest.json").read_bytes())
    lines=["# HG20 XLSX 原生图表文件盘点","",
           "逐臂枚举实际交付目录的 XLSX。单元格为文件名、由工作表绘图锚点实际引用的唯一经典 OOXML 图表部件数及类型；组合图只计一个部件。未计外链、图片、孤儿部件、chartEx 或专用图表工作表。0 是已读工作簿的结构观察。",
           "「无工作簿」表示没有 XLSX，且契约未列 XLSX；「缺文件」表示契约有 XLSX 但交付目录未见。相同字节的多臂复用仍逐臂枚举，不是独立样本。不读指令或官方分，不判断图表是否满足要求。","",
           "|题号|F|B|G|S|D|","|---|---|---|---|---|---|---|"]
    for k in m["tasks"]:
        cells=[]
        expected={u["name"] for u in m["contracts"][k]["units"] if Path(u["name"]).suffix.lower()==".xlsx"}
        for a in "FBGSD":
            folder=root/a/k/"delivery"
            parts=[]
            files={p.name:p for p in folder.glob("*") if p.is_file() and p.suffix.lower()==".xlsx"}
            for name in sorted(expected | files.keys()):
                if name not in files:
                    parts.append("缺文件："+name)
                else:
                    count,types=inspect(files[name])
                    parts.append(name+"："+str(count)+("（"+", ".join(f"{t}×{n}" for t,n in sorted(types.items()))+"）" if types else ""))
            cells.append("<br>".join(parts) if parts else "无工作簿")
        lines.append("|"+"|".join([k,*cells])+"|")
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    import sys
    body=report(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("x",encoding="utf8") as f:
        f.write(body)
