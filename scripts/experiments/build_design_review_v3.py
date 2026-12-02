"""Publish a new host packet without regenerating any previously issued original."""
import argparse
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

import fitz

from .audit_review_figures_v3 import inspect

ROOT=Path(__file__).resolve().parents[2]
EVIDENCE=ROOT/"docs/evidence"
DESIGN=ROOT/"docs/设计方案"


def digest(data):
    return sha256(data).hexdigest()


def bookmarks(original, audit):
    toc=[]
    for i,group in enumerate(("总体说明","Demo 1 单任务协作","Demo 2 自适应执行","Demo 3 人机共驾")):
        toc.append([1,group,4 if not i else audit["sections"]["场景需求说明书"][i-1]])
        if i:
            for title,pages in audit["sections"].items():
                toc.append([2,title,pages[i-1]])
        rows=[r for r in audit["figures"] if (0 if r["number"]<3 else 1 if r["number"]<9 else 2 if r["number"]<13 else 3)==i]
        toc.append([2,"图像索引",rows[0]["image_page"]])
        for r in rows:
            tail=f"（图题在第 {r['caption_page']} 页）" if r["image_page"]!=r["caption_page"] else ""
            toc.append([3,f"图 {r['number']}　{r['title']}{tail}",r["image_page"]])
    with fitz.open(stream=original,filetype="pdf") as d:
        d.set_toc(toc)
        d.set_pagemode("UseOutlines")
        out=d.tobytes(deflate=True)
        with fitz.open(stream=out,filetype="pdf") as copy:
            if copy.get_toc()!=toc or copy.page_count!=36:
                raise ValueError("incorrect bookmarks or page count")
            # No new marks on the printed pages; verify every persisted page, not only its count.
            for a,b in zip(d,copy,strict=True):
                if a.get_text()!=b.get_text() or a.get_pixmap().digest!=b.get_pixmap().digest:
                    raise ValueError(f"page {a.number+1} changed")
    return out


def atlas(rows):
    entries=[]
    for r in rows:
        n,page,cap=r["number"],r["image_page"],r["caption_page"]
        asset=f'../original/figures/{r["asset"]}.png'
        loc=f'<a href="bookmarked.pdf#page={page}">PDF 第 {page} 页</a>'
        if cap!=page:
            loc+=f' · <a href="bookmarked.pdf#page={cap}">图题第 {cap} 页</a>'
        entries.append(f'<article id="f{n}"><a href="{asset}"><img src="{asset}" alt="图 {n} 原图"></a>'
                       f'<div><small>图 {n:02}</small><h2>{escape(r["title"])}</h2><p>{loc}</p></div></article>')
    return ('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>18 图与方案页码</title><style>*{box-sizing:border-box}body{margin:0 auto;padding:24px;max-width:960px;color:#172827;background:#fff;font:16px/1.55 system-ui,sans-serif}header{border-bottom:3px solid #207664;padding-bottom:18px}h1{font-size:28px;margin:.5em 0}h2{font-size:18px;margin:.25em 0}p{margin:.5em 0}a{color:#115b82;text-underline-offset:3px}small{color:#426f65}article{display:grid;grid-template-columns:minmax(100px,32%) minmax(0,1fr);gap:22px;align-items:center;padding:16px 0;border-bottom:1px solid #d8dfdd}img{width:100%;height:124px;object-fit:contain;border:1px solid #e3e5e4}nav{display:flex;gap:18px;flex-wrap:wrap}@media(max-width:540px){body{padding:14px}h2{font-size:16px}article{gap:12px}img{height:80px}}</style>
<header><a href="../index.html">返回会场导航</a><h1>18 图与方案页码</h1><p>缩略图来自队友的原 PNG。页码按 PDF 实际顺序，含封面和目录。图像对应不等于功能或体验已验收。</p>
<nav><a href="#f1">总体</a><a href="#f3">Demo 1</a><a href="#f9">Demo 2</a><a href="#f13">Demo 3</a></nav></header><main>'''
            +"".join(entries)+"</main></html>").encode()


def build(v2,index,destination):
    if destination.exists():
        raise FileExistsError(destination)
    old_report=json.loads((EVIDENCE/"THREE-DEMO-REVIEW-V2-20261122.json").read_bytes())
    previous_hash=digest(v2.read_bytes())
    if previous_hash!=old_report["new_sha256"]:
        raise ValueError("not the previously verified v2 release")
    audit=inspect(v2)
    stored=(EVIDENCE/"THREE-DEMO-FIGURE-PROVENANCE-20261122.json").read_bytes()
    if audit!=json.loads(stored):
        raise ValueError("figure evidence drift")
    extra={"index.html":index.read_bytes(),"review/map.html":(DESIGN/"阶段评审会场导图_v3.html").read_bytes(),
           "review/map.md":(DESIGN/"阶段评审会场导图_v3.md").read_bytes(),"review/figures.json":stored,
           "review/atlas.html":atlas(audit["figures"]),
           "review/stops-v2.html":(DESIGN/"figma/demo2-two-stops/review.html").read_bytes()}
    for label,src in (("mixed.json","DEMO2-MIXED-ROUTES-20261122.json"),("mixed.png","DEMO2-MIXED-ROUTES-20261122.png"),
                      ("units.json","DEMO2-MIXED-UNITS-20261122.json"),("disputed.json","DEMO2-DISPUTED-REPLICATION-20261122.json"),
                      ("mixed-receipts.zip","DEMO2-MIXED-RECEIPTS-20261122.zip"),("disputed-receipts.zip","DEMO2-DISPUTED-RECEIPTS-20261122.zip")):
        extra["review/"+label]=(EVIDENCE/src).read_bytes()
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staging=Path(tmp)/"review.zip"
        records=[]
        with ZipFile(v2) as source,ZipFile(staging,"x",ZIP_DEFLATED,compresslevel=6) as out:
            prev=json.loads(source.read("manifest.json"))
            for row in prev["records"]:
                name=row["path"]
                data=source.read(name)
                if digest(data)!=row["sha256"]:
                    raise ValueError(name)
                name="index-v2.html" if name=="index.html" else name
                out.writestr(name,data)
                records.append({**row,"path":name})
            extra["review/bookmarked.pdf"]=bookmarks(source.read("review/design.pdf"),audit)
            for name,data in extra.items():
                if name in out.namelist():
                    raise ValueError("attempt to overwrite inherited item: "+name)
                out.writestr(name,data)
                records.append(dict(path=name,bytes=len(data),sha256=digest(data)))
            out.writestr("manifest.json",json.dumps(dict(source_commit=prev["source_commit"],based_on_sha256=previous_hash,
                        original_directory=prev["original_directory"],records=records),ensure_ascii=False,indent=2))
        with ZipFile(staging) as z:
            if z.testzip() or len(z.namelist())!=len(records)+1 or any(digest(z.read(r["path"]))!=r["sha256"] for r in records):
                raise ValueError("published packet failed verification")
        os.link(staging,destination)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("v2","index","new_zip"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    build(a.v2,a.index,a.new_zip)
