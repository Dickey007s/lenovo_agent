"""Partial, read-only checks from the frozen user instructions and visible inputs."""
from __future__ import annotations

import re
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _text(node):
    return "".join(t.text or "" for t in node.iter(W + "t"))


def _compact(text):
    return "".join(str(text).split())


def _word(path):
    with ZipFile(path) as z:
        if z.getinfo("word/document.xml").file_size > 64 * 1024 * 1024:
            raise ValueError("document XML exceeds bounded inspection")
        return ET.fromstring(z.read("word/document.xml"))


def _props(ps, tag, attribute, wanted):
    values = [e.get(W + attribute) if e is not None else None
              for e in (p.find("./" + W + "pPr/" + W + tag) for p in ps)]
    if not values:
        return None, "target text not uniquely located"
    explicit = [v for v in values if v is not None]
    ok = False if any(v != wanted for v in explicit) else True if len(explicit) == len(values) else None
    return ok, f"{values.count(wanted)}/{len(values)} explicit matches; absent values may inherit"


def _prices(doc):
    found = {}
    for table in doc.iter(W + "tbl"):
        rows = [[_text(c).strip() for c in row.findall(W + "tc")] for row in table.findall(W + "tr")]
        if not rows or "料号" not in rows[0][0]:
            continue
        for j, title in enumerate(rows[0]):
            if "零售价" not in title:
                continue
            for row in rows[1:]:
                if len(row) > j and re.fullmatch(r"[\d,.]+", row[j]):
                    key = (row[0], title)
                    if key in found:
                        raise ValueError("ambiguous product identifier")
                    found[key] = Decimal(row[j].replace(",", ""))
    return found


def _match_price(src, out):
    a, b = _prices(src), _prices(out)
    n = sum(b.get(k) == v * Decimal("1.1") for k, v in a.items())
    return (n == len(a) if a else None), f"{n}/{len(a)} keyed prices in explicitly titled retail columns"


def _chart_data(book, source):
    from openpyxl.utils.cell import range_boundaries

    expected = [tuple(r[:2]) for r in source.worksheets[0].values
                if len(r) >= 2 and all(isinstance(v, (int, float)) for v in r[:2])]
    if not expected:
        return None, "no reference frequency/S11 pairs"

    def series_values(ref):
        f = getattr(getattr(ref, "numRef", None), "f", None)
        if not f or "!" not in f:
            return None
        sheet, cells = f.rsplit("!", 1)
        sheet = sheet.strip("'").replace("''", "'")
        if sheet not in book.sheetnames or not re.fullmatch(r"\$?[A-Z]+\$?\d+:\$?[A-Z]+\$?\d+", cells):
            return None
        a, b, c, d = range_boundaries(cells)
        if a != c or d - b + 1 != len(expected):
            return []
        return [book[sheet].cell(i, a).value for i in range(b, d + 1)]

    ambiguous = False
    for s in book:
        for chart in s._charts:
            for series in chart.series:
                x = series_values(getattr(series, "xVal", None) or getattr(series, "cat", None))
                y = series_values(getattr(series, "yVal", None) or getattr(series, "val", None))
                if x is None or y is None or any(isinstance(v, str) and v.startswith("=") for v in (x or []) + (y or [])):
                    ambiguous = True
                elif list(zip(x, y)) == expected:
                    return True, f"chart references all {len(expected)} ordered source pairs in this workbook"
    return (None if ambiguous else False), "no verified series referencing every ordered source pair"


def evaluate(key, inputs: Path, delivery: Path, units: list[dict]) -> list[dict]:
    """Evaluate final files only; never launch an Office application or follow a link."""
    inputs, delivery = Path(inputs), Path(delivery)
    rows = []
    word = lru_cache(None)(_word)

    @lru_cache(None)
    def book(path):
        from openpyxl import load_workbook
        return load_workbook(path, data_only=False, keep_links=False)

    for i, unit in enumerate(units, 1):
        name = unit["name"]
        if Path(name).suffix.lower() not in (".docx", ".xlsx"):
            continue
        base, out = inputs / unit["base"], delivery / name

        def add(code, goal, fn=None, region="document"):
            try:
                if not out.is_file():
                    ok, detail = False, "delivery file absent"
                else:
                    ok, detail = fn() if fn else (None, "requires content, rendering or human verification")
            except Exception as exc:
                ok, detail = None, f"not decidable by this parser ({type(exc).__name__})"
            rows.append(dict(id=f"{key}.{i}.{code}", goal=goal, target=name, region=region,
                             state={True: "pass", False: "fail", None: "unknown"}[ok], observed=detail))

        if key.endswith("_004"):
            def paragraphs():
                return list(word(out).iter(W + "p"))

            if "鉴定" in name:
                def assessment():
                    for row in word(out).iter(W + "tr"):
                        cells = row.findall(W + "tc")
                        if len(cells) > 1 and _compact(_text(cells[0])) == "自我评价":
                            return [p for p in cells[1].iter(W + "p") if _text(p).strip()]
                    return []

                add("self-indent", "自我评价正文首行缩进两个字符", lambda: _props(assessment(), "ind", "firstLineChars", "200"))
                add("self-line", "自我评价正文单倍行距", lambda: _single_line(assessment(), "240"))
                add("self-type", "自我评价宋体小四；其余文字、数字字体与签章留位按图核对")
            else:
                def cover():
                    return [p for p in paragraphs() if _compact(_text(p)).startswith(("实习单位：", "实习日期："))][:2]
                add("cover-align", "封面实习单位及实习日期两行居中", lambda: _props(cover() if len(cover()) == 2 else [], "jc", "val", "center"))
                add("cover-line", "封面实习单位及实习日期两行用1.5倍行距", lambda: _single_line(cover() if len(cover()) == 2 else [], "360"))
                add("body", "正文不少于2500字，宋体四号，两字符首行缩进，1.1倍行距，其余标题及手写留位按图核对")
        elif key.endswith("_022"):
            if "呈报" in name:
                def cover_lines():
                    ref, = inputs.glob("*封面.docx")
                    lines = [_compact(_text(p)) for p in word(ref).iter(W + "p") if _text(p).strip()]
                    output = _compact(_text(word(out)))
                    pos = [output.find(line) for line in lines]
                    n = sum(j >= 0 for j in pos)
                    return (True if lines and n == len(lines) and pos == sorted(pos) else None), f"{n}/{len(lines)} exact ordered cover-source text fragments sought"
                add("cover-source", "保留指定封面原文及其顺序", cover_lines)
                add("contents-format", "核对封面位置、有效目录与说明书参照格式")
            else:
                title = "华中区域零售项目财务资金异常、库存占用及现金流风险专项核查材料"
                def revised_title():
                    ps = [_compact(_text(p)) for p in word(out).iter(W + "p") if _text(p).strip()]
                    return "".join(ps[:3]).startswith(title), "compared opening title paragraphs with requested exact topic"
                add("title", "将开篇标题主题改为“" + title + "”", revised_title)
        elif key.endswith("_033"):
            add("retail", "按料号核对明确标为零售价的列，数值乘以1.1", lambda: _match_price(word(base), word(out)))
            add("remaining", "其余价格区域与整本文档原格式不变")
        elif key.endswith("_059"):
            def ppt_link():
                ref, = inputs.glob("*.pptx")
                rns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
                for row in word(out).iter(W + "tr"):
                    cells = row.findall(W + "tc")
                    if not cells or _compact(_text(cells[0])) != "项目介绍材料":
                        continue
                    with ZipFile(out) as z:
                        rels = ET.fromstring(z.read("word/_rels/document.xml.rels"))
                    ids = {n.get(rns + "id") for n in row.iter(W + "hyperlink")}
                    if any(r.get("Id") in ids and r.get("Type", "").endswith("/hyperlink")
                           and unquote(r.get("Target", "")).replace("\\", "/").rsplit("/", 1)[-1] == ref.name for r in rels):
                        return True, "target row contains hyperlink relationship naming the supplied PPT"
                    if ids or any(n.tag.rsplit("}", 1)[-1] in ("OLEObject", "fldSimple", "instrText", "hlinkClick", "drawing") for n in row.iter()):
                        return None, "alternative field/object target not verified"
                    return False, "target row contains no link field, drawing or embedded object"
                return None, "target row not uniquely locatable"
            add("linked-ppt", "项目介绍材料栏内插入指向给定演示稿的链接或对象", ppt_link)
            add("open", "在交付环境实际点击并验证演示稿打开")
        elif key.endswith("_085"):
            add("editable-chart", "本工作簿嵌入可编辑 Excel 图表", lambda: (any(s._charts for s in book(out)), "inspected charts attached to workbook sheets"))
            add("series-data", "同一图表系列引用本簿完整的频率与S11数值对", lambda: _chart_data(book(out), book(base)))
            add("appearance", "曲线、坐标及排版与参考图相符")
        elif key.endswith("_087"):
            def copied():
                ref, = inputs.glob("*识字*.xlsx")
                texts = {v for row in book(ref).active.values for v in row if isinstance(v, str) and len(v.strip()) >= 12}
                dest = _compact("".join(str(v) for s in book(out) for row in s.values for v in row if v is not None))
                n = sum(_compact(v) in dest for v in texts)
                return (True if texts and n == len(texts) else None), f"{n}/{len(texts)} long source passages located verbatim"
            add("source-text", "保留识字表中的长段作业原文", copied)
            add("layout", "核对完整内容、粘贴位置及分层设计模板原始格式")
        elif key.endswith("_088"):
            def products():
                pairs = {}
                for path in inputs.glob("*产品说明*.docx"):
                    paragraphs = [_compact(_text(p)) for p in word(path).iter(W + "p")]
                    product, = [p.split("：", 1)[1] for p in paragraphs if p.startswith("产品名称：")]
                    price, = [p for p in paragraphs if p.startswith("指导价格：")]
                    amount, = re.findall(r"(\d+(?:\.\d+)?)元", price)
                    pairs[product] = Decimal(amount)
                if len(pairs) != 5:
                    raise ValueError("not five unique source products")
                return pairs

            if out.suffix == ".xlsx":
                def prices():
                    expected = products()
                    data = list(book(out).worksheets[0].values)
                    prod, price = (data[0].index(k) for k in ("产品名称", "指导价格"))
                    matched, formula = set(), False
                    for row in data[1:]:
                        name_in_cell = _compact(row[prod])
                        if name_in_cell not in expected:
                            continue
                        val = _compact(row[price])
                        formula |= val.startswith("=")
                        numbers = re.findall(r"\d+(?:\.\d+)?", val.replace(",", ""))
                        if len(numbers) == 1 and Decimal(numbers[0]) == expected[name_in_cell]:
                            matched.add(name_in_cell)
                    return (None if formula else len(matched) == len(expected)), f"{len(matched)}/5 source product name and price pairs found"
                add("source-prices", "汇总表逐项保留五份说明中的产品名称及指导价", prices)
                add("records", "依据五份产品说明核对汇总表的价格、参数和适用场景")
                add("product-images", "五件产品均配有正确的对应图片，并裁去营销文字和保留模板样式")
            else:
                def top_three():
                    pairs = products()
                    top = sorted(pairs, key=pairs.get, reverse=True)[:3]
                    text = _compact(_text(word(out)))
                    n = sum(k in text for k in top)
                    return (True if n == 3 else None), f"{n}/3 highest source-price product names located verbatim"
                add("top-three", "报告中包含源文件指导价最高的三个产品名称", top_three)
                add("product-details", "核对图文对应、参数与已填汇总表一致")
                add("page-layout", "核对单品不跨页、居中带横线页眉及居中页码")
        elif key.endswith("_090"):
            for code, label in (("weights", "总重量合计"), ("volume", "砼体积")):
                add(code, f"按汇总表中的子表标识提取{label}", lambda: _summary_values(book(base), book(out), label),
                    f"汇总:{label}")
        elif key.endswith("_094"):
            add("two-charts", "为两份成绩数据制作两张图", lambda: _two_charts(book(out)))
            add("hierarchy", "每份成绩按探究表现及能力层级建立嵌套合并饼图并与原始人数一致")
        else:
            add("content", unit["goal"])
    return rows


def _single_line(ps, wanted):
    line, detail = _props(ps, "spacing", "line", wanted)
    if any(p.find("./" + W + "pPr/" + W + "spacing") is not None
           and p.find("./" + W + "pPr/" + W + "spacing").get(W + "lineRule") not in ("auto", None) for p in ps):
        return False, "line uses fixed or minimum length rather than a multiplier"
    return line, detail


def _two_charts(wb):
    n = sum(len(s._charts) for s in wb)
    return (True if n == 2 else None), f"{n} native charts; drawing-based alternatives not assessed"


def _summary_values(src, dst, label):
    source = src["汇总"]
    dest = dst["汇总"]
    values, unresolved = {}, 0
    for row in list(source.values)[2:]:
        if len(row) < 4 or row[2] not in src.sheetnames:
            continue
        source_rows = list(src[row[2]].values)
        if label == "总重量合计":
            subtotal = []
            for r in source_rows:
                if label not in r:
                    continue
                j = r.index(label)
                candidates = [v for v in r if isinstance(v, (int, float))]
                if len(candidates) == 1:
                    subtotal += candidates
                elif j + 1 < len(r) and isinstance(r[j + 1], (int, float)):
                    subtotal.append(r[j + 1])
        else:
            subtotal = [source_rows[i + 1][j] for i, r in enumerate(source_rows[:-1]) for j, v in enumerate(r)
                        if str(v).startswith("砼体积(m³)") and isinstance(source_rows[i + 1][j], (float, int))]
        if len(subtotal) != 1:
            unresolved += 1
            continue
        if row[2] in values:
            return None, "duplicate sub-sheet reference"
        values[row[2]] = subtotal[0]
    output = list(dest.values)
    header = output[1]
    col = next(j for j, v in enumerate(header) if str(v).startswith(label))
    sheet_col = header.index("子表")
    hits, formulas, seen = 0, 0, set()
    for row in output[2:]:
        k = row[sheet_col]
        if k not in values:
            continue
        if k in seen:
            return None, "duplicate sub-sheet key"
        seen.add(k)
        val = row[col]
        formulas += int(isinstance(val, str) and val.startswith("="))
        hits += int(isinstance(val, (int, float)) and abs(val - values[k]) < 1e-8)
    state = False if hits + formulas < len(values) else None if unresolved or formulas or not values else True
    return state, f"{hits}/{len(values)} numeric matches; {unresolved} ambiguous source layouts; {formulas} unevaluated formulas"
