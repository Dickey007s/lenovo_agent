"""Instruction-grounded, closed-vocabulary Office checks (no model or grader)."""
import re
import unicodedata
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from xml.etree.ElementTree import ParseError


def _norm(value):
    return unicodedata.normalize("NFC", str(value)).strip()


def _quoted(value):
    v = re.escape(value)
    return "(?:" + "|".join(a + v + b for a, b in
                             [('"', '"'), ("'", "'"), ("“", "”"), ("‘", "’"), ("「", "」")]) + ")"


def compile_checks(raw, instruction, units):
    """Accept only complete, unconditional imperative clauses, not quoted examples."""
    checks, reasons, seen = [], [], set()
    names = {u["name"] for u in units}
    clauses = set()
    blocked=False
    for line in instruction.splitlines():
        if not line.strip():
            blocked=False
        if re.search(r"(?i)(?:\bif\b|conditional|example|for reference|do not perform|如果|若|示例|举例|仅供参考).*[:：]\s*$",line):
            blocked=True
        if not blocked:
            clauses.update(re.sub(r"^\s*(?:[-*]|\d+[.)、])\s*", "", s).strip().rstrip(".。;；")
                           for s in re.split(r"(?<=[。；;])|(?<=\.)\s+",line))
    for i, spec in enumerate(raw if isinstance(raw, list) else []):
        try:
            target, quote, kind, v, region = (spec[k] for k in ("target","quote","kind","value","region"))
            if not all(isinstance(x, str) for x in (target,quote,kind,v,region)):
                raise ValueError("non-string field")
            q = quote.strip().rstrip(".。;；")
            if (target not in names or not v.strip() or len(v)>200 or q not in clauses
                    or quote.strip() not in instruction or re.search(r'[\n\r"“”‘’「」]', v)):
                raise ValueError("unapproved target, literal or incomplete instruction clause")
            ext = Path(target).suffix.lower()
            if ext not in (".docx",".xlsx",".pptx"):
                raise ValueError("unsupported format")
            loc = ""
            if region.startswith("slide:") and ext==".pptx" and re.fullmatch(r"[1-9]\d{0,3}", region[6:]):
                n=region[6:]
                loc=rf"(?:slide\s+{n}|第\s*{n}\s*(?:页|[張张])(?:幻灯片)?)"
            elif region.startswith("sheet:") and ext==".xlsx" and region[6:].strip():
                loc=r"(?:worksheet|sheet|工作表)\s*"+_quoted(region[6:])
            elif region!="document":
                raise ValueError("unsupported region")
            val=_quoted(v)
            count=None
            direct=None
            if kind=="contains":
                action=rf"(?:include|insert|add|write|添加|插入|写入|包含)\s*{val}"
            elif kind=="absent":
                action=rf"(?:remove|exclude|delete|删除|移除|去掉)\s*{val}"
            elif kind=="count":
                count=spec.get("count")
                if type(count)!=int or not 0<=count<=999:
                    raise ValueError("invalid count")
                action=rf"(?:include|insert|write|包含|写入)\s*{val}\s*(?:exactly\s+{count}\s+times?|恰好\s*{count}\s*次)"
            elif kind=="sheet_exists" and ext==".xlsx" and region=="document":
                action=rf"(?:create|add|insert|新建|添加)\s*(?:a\s+)?(?:worksheet|sheet|工作表)\s*(?:(?:named|called|名为)\s*)?{val}"
            elif kind=="slide_title" and ext==".pptx" and region.startswith("slide:"):
                action=rf"(?:set (?:the )?title to|使用标题|标题(?:为|设为|设置为))\s*{val}"
                direct=rf"(?:{loc}(?:的)?\s*(?:标题(?:为|设为|设置为)|title\s*[:：])\s*{val}|(?:将|把)\s*{loc}\s*(?:的)?标题(?:设为|设置为|改为)\s*{val}|(?:title|name)\s+{loc}\s+{val})"
            elif kind in ("slide_count","sheet_count") and region=="document" and ext=={"slide_count":".pptx","sheet_count":".xlsx"}[kind]:
                if not re.fullmatch(r"[1-9]\d{0,2}",v) or type(spec.get("count",int(v)))!=int or spec.get("count",int(v))!=int(v):
                    raise ValueError("invalid native count")
                count=int(v)
                zh=r"(?:页(?:幻灯片|\s*PPT)|张幻灯片)" if kind=="slide_count" else r"(?:个|张)工作表"
                en="slides?" if kind=="slide_count" else "(?:work)?sheets?"
                action=rf"(?:(?:共|制作|创建|制作共|创建共)\s*{count}\s*{zh}|(?:create|include|use)\s+(?:exactly\s+)?{count}\s+{en})"
            elif kind=="replace" and ext==".docx":
                old=spec.get("old")
                if not isinstance(old,str) or not old.strip() or len(old)>200 or old not in q or _norm(old) in _norm(v) or _norm(v) in _norm(old):
                    raise ValueError("unusable replacement source")
                action=rf"(?:replace\s*{_quoted(old)}\s+with\s+{val}|(?:将|把)\s*{_quoted(old)}\s*(?:替换为|替换成|改为)\s*{val})"
            else:
                raise ValueError("unsupported kind")
            dest=_quoted(target)+"|"+re.escape(target)
            scope=rf"(?:{dest})"
            if loc:
                scope=rf"{loc}(?:\s+(?:of|in)\s+{scope})?" if len(names)==1 else rf"{loc}\s+(?:of|in)\s+{scope}"
            optional="?" if region=="document" and len(names)==1 else ""
            pattern=rf"(?:(?:(?:in|on|在)\s*{scope}\s*[,，:：]?\s*){optional}{action}|{action}\s+(?:in|on|to|from)\s+{scope})"
            if direct and len(names)==1:
                pattern=rf"(?:{pattern}|{direct})"
            if not re.fullmatch(pattern,q,re.I) or v not in q or (region.startswith("sheet:") and region[6:] not in q):
                raise ValueError("unsupported instruction semantics or location")
            old=spec["old"] if kind=="replace" else None
            key=(target,region,kind,v,count,old)
            if key in seen:
                raise ValueError("duplicate")
            seen.add(key)
            checks.append(dict(id=f"check.{i+1}",target=target,region=region,kind=kind,value=v,count=count,old=old,goal=q))
        except (TypeError, KeyError, ValueError) as exc:
            reasons.append(dict(index=i,reason=str(exc)))
    return checks,reasons


class _Content(dict):
    def __init__(self, regions, opaque=False):
        super().__init__(regions)
        self.opaque=opaque
        self.titles={}


def _read(path):
    from docx import Document
    from openpyxl import load_workbook
    from pptx import Presentation
    with ZipFile(path) as z:
        entries=z.infolist()
        if len(entries)>10000 or sum(e.file_size for e in entries)>128<<20:
            raise OverflowError("package exceeds audit bounds")
        if len(set(z.namelist()))!=len(entries):
            raise ValueError("duplicate members")
        opaque=any(re.search(r"/(?:media|charts|embeddings|diagrams|drawings)/|word/(?:header|footer|footnotes|endnotes)",e.filename)
                   for e in entries)
    if path.suffix.lower()==".docx":
        from docx.oxml.ns import qn
        body=Document(path).element.body
        return _Content({"document":["".join(t.text or "" for t in p.iter(qn("w:t"))) for p in body.iter(qn("w:p"))]},opaque)
    if path.suffix.lower()==".pptx":
        prs=Presentation(path)
        from pptx.oxml.ns import qn
        content=_Content({f"slide:{n}":["".join(t.text or "" for t in p.iter(qn("a:t")))
                              for p in slide.shapes._spTree.iter(qn("a:p"))]
                for n,slide in enumerate(prs.slides,1)},opaque)
        content.titles={f"slide:{n}":s.shapes.title.text for n,s in enumerate(prs.slides,1) if s.shapes.title is not None}
        return content
    if path.suffix.lower()!=".xlsx":
        raise NotImplementedError("unsupported format")
    wb=load_workbook(path,read_only=False,data_only=False,keep_links=False)
    try:
        opaque=opaque or any(c.data_type=="f" for ws in wb.worksheets for c in ws._cells.values())
        return _Content({"sheet:"+ws.title:[str(c.value) for c in ws._cells.values()
                                   if c.value is not None and c.data_type!="f"] for ws in wb.worksheets},opaque)
    finally:
        wb.close()


def evaluate(checks, units, delivery, inputs):
    rows=[]
    for i,u in enumerate(units,1):
        name=u["name"]
        structure=f"package.{i}"
        path=Path(delivery)/name
        data={}
        state="pass"
        obs="Office main part opened; no semantic claim"
        try:
            if Path(name).name!=name or path.is_symlink():
                raise ValueError("invalid output path")
            data=_read(path)
        except (FileNotFoundError,BadZipFile,KeyError,ParseError) as e:
            state,obs="fail",type(e).__name__
        except Exception as e:
            state,obs="unknown",type(e).__name__
        rows.append(dict(id=structure,target=name,region="document",goal="Open the named Office output",state=state,observed=obs,progress=int(state=="pass")))
        for c in checks:
            if c["target"]!=name:
                continue
            r={k:c[k] for k in ("id","target","goal","region")}
            region=c["region"]
            st,ob,pr="unknown","no structurally verified output",0
            if state=="pass":
                if c["kind"]=="sheet_exists":
                    pr=int("sheet:"+c["value"] in data)
                    st,ob=("pass" if pr else "fail"),f"exact worksheet name matches: {pr}"
                elif c["kind"] in ("slide_count","sheet_count"):
                    distance=abs(len(data)-c["count"])
                    st,ob,pr=("fail" if distance else "pass"),f"observed {len(data)} native regions; difference: {distance}",1/(1+distance)
                elif c["kind"]=="slide_title":
                    title=data.titles.get(region)
                    if title is not None:
                        pr=int(_norm(title)==_norm(c["value"]))
                        st,ob=("pass" if pr else "fail"),("native title matches" if pr else "native title differs")
                    else:
                        ob="no native title placeholder; visual title not assessed"
                elif c["kind"]=="replace":
                    ob="source paragraph absent or non-unique; replacement not assessed"
                    try:
                        base=u.get("base")
                        if not isinstance(base,str) or Path(base).name!=base:
                            raise ValueError("no approved source")
                        source=_read(Path(inputs)/base)["document"]
                        old,new=_norm(c["old"]),_norm(c["value"])
                        hits=[j for j,t in enumerate(source) if old in _norm(t)]
                        if len(hits)==1 and _norm(source[hits[0]]).count(old)==1 and len(source)==len(data["document"]):
                            j=hits[0]
                            before=_norm(source[j])
                            after=_norm(data["document"][j])
                            # A changed paragraph can contain other valid edits; abstain instead of demanding byte identity.
                            if after==before or after==before.replace(old,new):
                                pr=int(after!=before)
                                st="pass" if pr else "fail"
                                r["region"]=f"paragraph:{j+1}"
                                ob=f"unique source paragraph {j+1}: "+("exact substitution" if pr else "unchanged")
                    except Exception:
                        pass
                elif region=="document" or region in data:
                    texts=(t for vals in data.values() for t in vals) if region=="document" else iter(data[region])
                    matches=sum(_norm(t).count(_norm(c["value"])) for t in texts)
                    desired=c["count"] if c["kind"]=="count" else int(c["kind"]=="contains")
                    distance=max(0,desired-matches) if c["kind"]=="contains" else abs(desired-matches)
                    st="pass" if not distance else "fail"
                    ob=f"native text literal occurrences: {matches}; difference: {distance}"
                    pr=1/(1+distance)
                    if data.opaque and not ((c["kind"]=="contains" and matches) or
                                            (c["kind"]=="absent" and matches) or
                                            (c["kind"]=="count" and matches>desired)):
                        st,ob,pr="unknown",f"observed {matches} native occurrences; additional content not inspected",0
                else:
                    ob="requested region missing; semantic property not assessed"
            rows.append(dict(r,state=st,observed=ob,progress=pr))
    return rows


def groups(rows):
    failed=[r for r in rows if r["state"]=="fail"]
    if not failed:
        return []
    if len({r["target"] for r in failed})!=1 or any(
            not re.fullmatch(r"(?:paragraph|slide):[1-9]\d*|sheet:.+",r["region"]) or r.get("coupled") for r in failed):
        return [failed]
    by={}
    for r in failed:
        by.setdefault(r["region"],[]).append(r)
    return list(by.values())
