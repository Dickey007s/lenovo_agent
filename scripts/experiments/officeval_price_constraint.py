"""A deliberately partial price witness: exact arithmetic at the source's scale."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
from zipfile import ZipFile

from lxml import etree as E

W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
PART="word/document.xml"
HEADER=re.compile(r"(?:标准|基础|核算后)?零售价(?:格)?(?:[（(]元[）)])?|retail price",re.I)
NUMBER=re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")


def one(directory):
    paths=list(directory.glob("*.docx"))
    if len(paths)!=1 or paths[0].is_symlink():
        raise ValueError("need one DOCX")
    return paths[0]


def document(z):
    if len(z.namelist())!=len(set(z.namelist())) or z.getinfo(PART).file_size>20_000_000:
        raise ValueError("ambiguous or oversized document part")
    return E.fromstring(z.read(PART), E.XMLParser(resolve_entities=False,no_network=True))


def content(cell):
    return "".join(cell.itertext(W+"t"))


def inspect(source_dir, candidate_dir, fix=False):
    source, candidate=one(source_dir),one(candidate_dir)
    if candidate.resolve()==source.resolve():
        raise ValueError("candidate cannot be source")
    temp=None
    try:
        with ZipFile(source) as zs, ZipFile(candidate) as z:
            orig, draft=document(zs),document(z)
            a,b=list(orig.iter(W+"tbl")),list(draft.iter(W+"tbl"))
            if len(a)!=len(b):
                raise ValueError("table sets differ")
            tested=skipped=0
            repairs=[]
            members=[]
            for i,(x,y) in enumerate(zip(a,b)):
                rows,other=x.findall(W+"tr"),y.findall(W+"tr")
                if not rows:
                    continue
                headers=[content(c) for c in rows[0].findall(W+"tc")]
                cols=[j for j,h in enumerate(headers) if HEADER.fullmatch(h.strip())]
                if not cols:
                    continue
                if len(rows)!=len(other) or headers!=[content(c) for c in other[0].findall(W+"tc")]:
                    raise ValueError("retail table headers or row count changed")
                for r,(s,t) in enumerate(zip(rows[1:],other[1:]),1):
                    sc,tc=s.findall(W+"tc"),t.findall(W+"tc")
                    if len(sc)!=len(headers) or len(tc)!=len(sc):
                        skipped+=1
                        continue
                    # Validate row identity from stable, non-price first column.
                    if 0 in cols or not content(sc[0]).strip() or content(sc[0])!=content(tc[0]):
                        skipped+=1
                        continue
                    for j in cols:
                        val=content(sc[j])
                        atoms=list(tc[j].iter(W+"t"))
                        if not NUMBER.fullmatch(val) or len(atoms)!=1 or not NUMBER.fullmatch(atoms[0].text or ""):
                            skipped+=1
                            continue
                        v=Decimal(val); expected=v*Decimal("1.1")
                        if expected!=expected.quantize(Decimal(1).scaleb(v.as_tuple().exponent)):
                            skipped+=1
                            continue
                        tested+=1
                        members.append((i,r,j,val))
                        if Decimal(atoms[0].text)!=expected:
                            rendered=format(expected,f".{-v.as_tuple().exponent}f")
                            repairs.append((atoms[0],rendered,dict(table=i+1,row=r+1,column=j+1,
                                source=val,observed=atoms[0].text,required=rendered)))
            if not tested:
                raise ValueError("no unambiguous retail prices at original scale")
            if fix and repairs:
                for node,value,_ in repairs:
                    node.text=value
                with tempfile.NamedTemporaryFile(dir=candidate_dir,delete=False) as f:
                    temp=Path(f.name)
                with ZipFile(temp,"w") as written:
                    written.comment=z.comment
                    for info in z.infolist():
                        written.writestr(info,E.tostring(draft,encoding="UTF-8",xml_declaration=True) if info.filename==PART else z.read(info))
        if temp:
            temp.replace(candidate)
        return dict(eligible=True,checks=dict(exact_retail_subset_scaled=not repairs or fix),
                    detail=dict(scope="Explicit retail headers; only rows with a matching first column and exact original precision. Table/row/column are one-based; skips count rows or cells.",tested=tested,skipped=skipped,
                                membership=sha256(json.dumps(members).encode()).hexdigest(),
                                mismatches_before=len(repairs),examples=[item for _,_,item in repairs[:4]]))
    finally:
        if temp:
            temp.unlink(missing_ok=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("task",choices=["officeval_033"])
    p.add_argument("source",type=Path)
    p.add_argument("candidate",type=Path)
    p.add_argument("--fix",action="store_true")
    args=p.parse_args()
    try:
        result=inspect(args.source,args.candidate,args.fix)
    except (ValueError,OSError,KeyError,E.XMLSyntaxError) as exc:
        result=dict(eligible=False,checks={},detail=str(exc))
    print(json.dumps(result,ensure_ascii=False))
