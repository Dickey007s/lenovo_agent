"""Partial, native PPTX requirement evidence from instructions and original files."""

from collections import Counter
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

from pptx import Presentation
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE


def _deck(path):
    with ZipFile(path) as archive:
        if len(archive.infolist()) > 5000 or sum(x.file_size for x in archive.infolist()) > 180 << 20:
            raise ValueError("presentation too large")
    return Presentation(path)


def _text(shape):
    return getattr(shape, "text", "").strip()


def _texts(slide):
    return [_text(s) for s in slide.shapes if _text(s)]


def _toc(deck):
    found = [i for i, s in enumerate(deck.slides) if any(
        re.sub(r"\s+", "", t).casefold() in ("目录", "contents") for t in _texts(s))]
    return found[0] if len(found) == 1 else None


def _key(s):
    return re.sub(r"[\s：:、·]+", "", s).replace("工业化体系", "工业体系")


def _lanes(deck, slide, headings):
    """Disjoint source rows; a vertical divider is evidence of a column boundary."""
    shapes = list(slide.shapes)
    rows = [[s for s in shapes if _key(_text(s)) == _key(h)] for h in headings]
    if any(len(r) != 1 for r in rows) or len(rows) < 2:
        return {}
    anchors = [r[0] for r in rows]
    result = {}
    for i, (h, a) in enumerate(zip(headings, anchors)):
        if any(b.left != a.left for b in anchors):
            return {}
        top = a.top + a.height
        bottom = anchors[i+1].top if i+1 < len(rows) else min(
            deck.slide_height, a.top + a.top - anchors[i-1].top)
        edges = [s.left for s in shapes if s.width == 0 and s.left > a.left+a.width
                 and s.top <= top and s.top+s.height >= bottom]
        if top >= bottom or not edges:
            return {}
        result[h] = (a.left, top, min(edges), bottom)
    return result


def _tags(goal, base, out, emit):
    groups = [(h.strip(), v.strip().split("、")) for h, v in
              re.findall(r"^([^：:\n]+)[：:]([^\n]+、[^\n]+)$", goal, re.M)]
    src, dst = _toc(base) if base is not None else None, _toc(out) if out is not None else None
    headings = [h for h, _ in groups]
    lanes = _lanes(base, base.slides[src], headings) if src is not None else {}
    stable = dst == src and dst is not None and lanes and lanes == _lanes(out, out.slides[dst], headings)
    vocabulary = Counter(name for _, names in groups for name in names)
    for i, (h, names) in enumerate(groups, 1):
        title = f"{h}下面从左至右各放一次：" + "、".join(names)
        if not stable or len(names) != 3 or any(s.shape_type == MSO_SHAPE_TYPE.GROUP
                                                for s in out.slides[dst].shapes):
            emit(f"presence-{i}", f"{h}三项标签均出现：" + "、".join(names), None, "unresolved TOC or row")
            emit(f"multiplicity-{i}", f"{h}三个标签各出现一次：" + "、".join(names), None, "unresolved TOC or row")
            emit(f"group-{i}", title, None, "unresolved TOC, headings or coordinate system")
            continue
        left, top, right, bottom = lanes[h]
        matches = [[s for s in out.slides[dst].shapes if _text(s) == name] for name in names]
        counts = [sum(_text(s).count(name) for s in out.slides[dst].shapes) for name in names]
        inside = all(left <= s.left and s.left+s.width <= right and top <= s.top
                     and s.top+s.height <= bottom for row in matches for s in row)
        order = counts == [1]*3 and all(len(m)==1 for m in matches) and all(a[0].left+a[0].width <= b[0].left
                                        for a, b in zip(matches, matches[1:]))
        # Own exact-text shape objects, not the rectangles they currently occupy.
        # A partial match (including mixed labels in one shape) has no exclusive owner.
        all_ids = Counter(s.shape_id for s in out.slides[dst].shapes)
        exclusive = (all(vocabulary[name] == 1 for name in names)
                     and counts == [len(m) for m in matches]
                     and all(all_ids[s.shape_id] == 1 for row in matches for s in row))
        region = f"slide:{dst+1}:label-shapes:{i}" if exclusive else "document"
        detail = ", ".join(f"{name}={c}" for name,c in zip(names,counts))
        missing = ",".join(n for n,c in zip(names,counts) if not c) or "-"
        extra = ",".join(n for n,c in zip(names,counts) if c>1) or "-"
        observed = f"{detail}; missing={missing}; duplicated={extra}"
        emit(f"presence-{i}", f"{h}三项标签均出现：" + "、".join(names), all(counts), observed, region)
        emit(f"multiplicity-{i}", f"{h}三个标签各出现一次：" + "、".join(names), counts==[1]*3, observed, region)
        emit(f"group-{i}", title, inside and order,
             f"occurrences={counts}; inside={inside}; ordered={order}; box={left},{top},{right},{bottom}; "
             f"shape_ids={[s.shape_id for row in matches for s in row]}", region)
    emit("label-style", "等距等大，MiSans 10.5，深绿底白字，与参考图一致", None,
         "visual style and text rendering not certified")


def evaluate(key, inputs: Path, delivery: Path, units: list[dict]) -> list[dict]:
    """No model, grader, reference deliverable, or mounted directories beyond arguments."""
    suffix = str(key).split("_")[-1].zfill(3)
    if suffix not in {"041","058","066","068","070","075","078"}:
        return []
    rows = []
    for unit in units:
        target, goal = unit["name"], unit["goal"]
        def emit(id_, requirement, truth, observed, region="document"):
            rows.append(dict(id=id_, goal=requirement, target=target, region=region,
                             state="unknown" if truth is None else "pass" if truth else "fail",
                             observed=str(observed)[:260]))
        try:
            base = _deck(inputs / unit["base"])
            out = _deck(delivery / target)
            if suffix == "058":
                _tags(goal, base, out, emit)
            elif suffix == "041":
                src, dst = _toc(base), _toc(out)
                emit("toc-second", "目录移到第二页", dst == 1 if dst is not None else None, f"index={dst}")
                first = [next(iter(_texts(s)), "") for s in base.slides]
                current = [next(iter(_texts(s)), "") for s in out.slides]
                if src is not None:
                    first.insert(1, first.pop(src))
                identified = src is not None and all(first) and len(set(first)) == len(first) and Counter(first)==Counter(current)
                emit("slide-order", "保留其他页顺序", first == current if identified else None,
                     "compared unique leading text anchors" if identified else "page identity unresolved")
                for i, s in enumerate(base.slides, 1):
                    notes = s.notes_slide.notes_text_frame if s.has_notes_slide else None
                    if notes is not None and notes.text.strip():
                        emit(f"note-{i}", notes.text.strip(), None, f"source page {i}; note effects not certified")
            elif suffix == "066":
                n = len(base.slides)
                emit("append-two", "在原稿后追加两页", len(out.slides)==n+2, f"original={n}; actual={len(out.slides)}")
                table = len(out.slides)>n and any(s.has_table for s in out.slides[n].shapes)
                chart = len(out.slides)>n+1 and any(s.has_chart and s.chart.chart_type in (
                    XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS) for s in out.slides[n+1].shapes)
                emit("table-page", "第一张追加页含可编辑表格", table, f"native table={table}")
                emit("line-page", "第二张追加页含折线图", chart, f"native line chart={chart}")
                emit("source-style", "表格与图反映附件数据并与前几页一致", None, "data and style not certified")
            elif suffix == "068":
                from pypdf import PdfReader
                pdf, = inputs.glob("*.pdf")
                pages = len(PdfReader(pdf).pages)
                skip = {int(x) for x in re.search(r"第([\d/]+)页删", goal)[1].split("/")}
                expected = pages+len(base.slides)-len(skip)
                emit("merged-count", "合并后页数等于 PDF 加 PPT 保留页数", len(out.slides)==expected,
                     f"expected={expected}; actual={len(out.slides)}")
                emit("merge-sequence", goal, None, "page identity, insertion order, editability and style not certified")
            elif suffix == "070":
                sizes = [(x.slide_width,x.slide_height) for x in (base,out)]
                emit("page-size", "PPT尺寸不改变", sizes[0]==sizes[1], sizes)
                emit("block-layout", goal, None, "no rendered text-containment evidence")
            elif suffix == "075":
                before, after = [[Counter(_texts(s)) for s in d.slides] for d in (base,out)]
                emit("preserve-text", "每页原有文本框文字不变", before == after, f"source/output pages={len(before)}/{len(after)}")
                emit("restyle", goal, None, "theme similarity and non-text content not certified")
            else:
                xlsx, = inputs.glob("*.xlsx")
                n = int(re.search(r"第(\d+)页",goal)[1])
                links = []
                if len(out.slides)>=n:
                    slide = out.slides[n-1]
                    for s in slide.shapes:
                        for h in s._element.xpath(".//a:hlinkClick"):
                            rid = h.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                            rel = slide.part.rels.get(rid)
                            if rel and rel.is_external:
                                dest = unquote(urlsplit(rel.target_ref).path).replace(chr(92),"/").split("/")[-1]
                                if dest == xlsx.name:
                                    links.append(s.left >= out.slide_width/2 and s.left+s.width <= out.slide_width)
                emit("right-link", f"第{n}页右侧链接到{xlsx.name}", any(links),
                     f"matching external hyperlink actions={len(links)}; right={sum(links)}")
                emit("link-usable", "链接实际可打开且位于原空白处", None, "external file not opened; whitespace not verified")
        except Exception as exc:
            if suffix == "058" and not rows:
                _tags(goal, None, None, emit)
            else:
                emit("unresolved", goal, None, f"unable to inspect: {type(exc).__name__}")
    return rows
