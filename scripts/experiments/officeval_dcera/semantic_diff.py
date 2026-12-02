"""Deterministic Deep OOXML Semantic Diff for Pairwise Visual-Executable Judging.

Zero LLM calls. Zero task-ID hardcoding. Pure Python stdlib (zipfile + xml.etree).
Extracts deep, contract-relevant semantic structure from .xlsx/.xlsm, .pptx, .docx,
and .pdf across /input, /cand_a, and /cand_b, and identifies exact changed slides /
sheets / pages for Diff-Guided Targeted Visual Rendering.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .sandbox import ALLOWED_DELIVERY_EXTS, compute_structural_diff

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
C_NS = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
XDR_NS = "{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}"
S_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _hash_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Excel (.xlsx / .xlsm) Deep Semantic Inspector
# ---------------------------------------------------------------------------
def _read_shared_strings(zf: ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    try:
        root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    except ET.ParseError:
        return []
    out: list[str] = []
    for si in root.findall(f"{S_NS}si"):
        txt = "".join(t.text or "" for t in si.iter(f"{S_NS}t"))
        out.append(txt)
    return out


def _inspect_excel_charts(zf: ZipFile) -> list[dict[str, Any]]:
    names = zf.namelist()
    # Map chart xml path -> drawing anchor position if available
    chart_anchors: dict[str, str] = {}
    for dpath in sorted(n for n in names if re.fullmatch(r"xl/drawings/drawing\d+\.xml", n)):
        rel_path = dpath.replace("xl/drawings/", "xl/drawings/_rels/") + ".rels"
        rid_to_chart: dict[str, str] = {}
        if rel_path in names:
            try:
                rroot = ET.fromstring(zf.read(rel_path))
                for rel in rroot:
                    tgt = rel.get("Target", "")
                    if "charts/" in tgt:
                        norm = "xl/" + tgt.lstrip("./").replace("../", "")
                        rid_to_chart[rel.get("Id", "")] = norm
            except ET.ParseError:
                pass
        try:
            droot = ET.fromstring(zf.read(dpath))
            for anchor in list(droot):
                if _local(anchor.tag) not in {"twoCellAnchor", "oneCellAnchor"}:
                    continue
                fr = anchor.find(f"{XDR_NS}from")
                to = anchor.find(f"{XDR_NS}to")
                pos = ""
                if fr is not None:
                    fc = fr.findtext(f"{XDR_NS}col", "?")
                    frow = fr.findtext(f"{XDR_NS}row", "?")
                    pos = f"r{frow}c{fc}"
                if to is not None:
                    tc = to.findtext(f"{XDR_NS}col", "?")
                    trow = to.findtext(f"{XDR_NS}row", "?")
                    pos += f"->r{trow}c{tc}"
                for elem in anchor.iter():
                    if _local(elem.tag) == "chart":
                        for k, v in elem.attrib.items():
                            if k.endswith("}id") and v in rid_to_chart:
                                chart_anchors[rid_to_chart[v]] = pos
        except ET.ParseError:
            pass

    charts: list[dict[str, Any]] = []
    chart_files = sorted(
        (n for n in names if re.fullmatch(r"xl/charts/chart\d+\.xml", n)),
        key=lambda x: int(re.search(r"(\d+)", Path(x).stem).group(1)),  # type: ignore[union-attr]
    )
    for cpath in chart_files[:24]:
        info: dict[str, Any] = {"part": Path(cpath).name}
        if cpath in chart_anchors:
            info["anchor"] = chart_anchors[cpath]
        try:
            croot = ET.fromstring(zf.read(cpath))
            # Chart type(s) under plotArea
            plot = croot.find(f".//{C_NS}plotArea")
            ctypes: list[str] = []
            if plot is not None:
                for ch in plot:
                    lt = _local(ch.tag)
                    if lt.endswith("Chart"):
                        bar_dir = ch.find(f"{C_NS}barDir")
                        if bar_dir is not None and bar_dir.get("val"):
                            ctypes.append(f"{lt}({bar_dir.get('val')})")
                        else:
                            ctypes.append(lt)
            info["types"] = ctypes
            # Title text
            title_el = croot.find(f".//{C_NS}title")
            if title_el is not None:
                t_parts = [t.text or "" for t in title_el.iter(f"{A_NS}t")]
                if not t_parts:
                    t_parts = [v.text or "" for v in title_el.iter(f"{C_NS}v")]
                info["title"] = "".join(t_parts).strip()[:80]
            # Exact series references (CRITICAL for 089 / 097 / 099!)
            series_list: list[dict[str, Any]] = []
            for ser in croot.findall(f".//{C_NS}ser")[:6]:
                s_item: dict[str, Any] = {}
                tx_f = ser.findtext(f".//{C_NS}tx//{C_NS}f")
                tx_v = ser.findtext(f".//{C_NS}tx//{C_NS}v")
                cat_f = ser.findtext(f".//{C_NS}cat//{C_NS}f")
                val_f = ser.findtext(f".//{C_NS}val//{C_NS}f")
                xval_f = ser.findtext(f".//{C_NS}xVal//{C_NS}f")
                yval_f = ser.findtext(f".//{C_NS}yVal//{C_NS}f")
                if tx_f or tx_v:
                    s_item["name"] = (tx_f or tx_v or "")[:60]
                if cat_f:
                    s_item["cat"] = cat_f[:80]
                if val_f:
                    s_item["val"] = val_f[:80]
                if xval_f:
                    s_item["xVal"] = xval_f[:80]
                if yval_f:
                    s_item["yVal"] = yval_f[:80]
                if not any(k in s_item for k in ("cat", "val", "xVal", "yVal")):
                    # Check literal numCache/strCache fallback
                    pts = len(ser.findall(f".//{C_NS}val//{C_NS}pt"))
                    s_item["literal_pts"] = pts
                series_list.append(s_item)
            info["series"] = series_list
        except ET.ParseError:
            info["error"] = "xml_parse_error"
        charts.append(info)
    return charts


def _inspect_excel_sheets(zf: ZipFile) -> tuple[list[str], dict[str, dict[str, str]], dict[str, int]]:
    names = zf.namelist()
    sst = _read_shared_strings(zf)
    sheet_names: list[str] = []
    sheet_rid_map: list[tuple[str, str]] = []
    try:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        for sh in wb.findall(f".//{S_NS}sheet"):
            sname = sh.get("name", "")
            rid = ""
            for k, v in sh.attrib.items():
                if k.endswith("}id"):
                    rid = v
                    break
            sheet_names.append(sname)
            sheet_rid_map.append((sname, rid))
    except Exception:
        pass

    rid_to_part: dict[str, str] = {}
    if "xl/_rels/workbook.xml.rels" in names:
        try:
            rroot = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            for rel in rroot:
                tgt = rel.get("Target", "").lstrip("/")
                if not tgt.startswith("xl/"):
                    tgt = "xl/" + tgt
                rid_to_part[rel.get("Id", "")] = tgt
        except ET.ParseError:
            pass

    cells_by_sheet: dict[str, dict[str, str]] = {}
    formulas_by_sheet: dict[str, int] = {}
    for sname, rid in sheet_rid_map:
        part = rid_to_part.get(rid, "")
        if part not in names:
            continue
        cell_map: dict[str, str] = {}
        f_cnt = 0
        try:
            sroot = ET.fromstring(zf.read(part))
            for c in sroot.iter(f"{S_NS}c"):
                ref = c.get("r", "")
                if not ref:
                    continue
                f_el = c.find(f"{S_NS}f")
                v_el = c.find(f"{S_NS}v")
                ctype = c.get("t", "")
                val = ""
                if f_el is not None:
                    f_cnt += 1
                    ftxt = (f_el.text or "").strip()
                    vtxt = (v_el.text or "").strip() if v_el is not None else ""
                    val = f"={ftxt}" + (f" [v={vtxt}]" if vtxt else "")
                elif ctype == "s" and v_el is not None and (v_el.text or "").isdigit():
                    idx = int(v_el.text)  # type: ignore[arg-type]
                    val = sst[idx] if 0 <= idx < len(sst) else v_el.text or ""
                elif ctype == "inlineStr":
                    val = "".join(t.text or "" for t in c.iter(f"{S_NS}t"))
                elif v_el is not None and v_el.text is not None:
                    val = v_el.text
                if val:
                    cell_map[ref] = val[:70]
        except ET.ParseError:
            pass
        cells_by_sheet[sname] = cell_map
        formulas_by_sheet[sname] = f_cnt
    return sheet_names, cells_by_sheet, formulas_by_sheet


def _deep_diff_excel(in_path: Path | None, out_path: Path) -> dict[str, Any]:
    try:
        with ZipFile(out_path) as oz:
            o_sheets, o_cells, o_fcounts = _inspect_excel_sheets(oz)
            o_charts = _inspect_excel_charts(oz)
            has_vba = "xl/vbaProject.bin" in oz.namelist()
    except (BadZipFile, OSError):
        return {"error": "invalid_zip"}

    i_sheets: list[str] = []
    i_cells: dict[str, dict[str, str]] = {}
    i_fcounts: dict[str, int] = {}
    if in_path and in_path.is_file():
        try:
            with ZipFile(in_path) as iz:
                i_sheets, i_cells, i_fcounts = _inspect_excel_sheets(iz)
        except (BadZipFile, OSError):
            pass

    changed_sheets: list[str] = []
    sheet_diffs: dict[str, Any] = {}
    for sname in o_sheets:
        ic = i_cells.get(sname, {})
        oc = o_cells.get(sname, {})
        if sname not in i_cells:
            changed_sheets.append(sname)
            sample = list(oc.items())[:12]
            sheet_diffs[sname] = {
                "status": "new_sheet",
                "nonempty_cells": len(oc),
                "formulas": o_fcounts.get(sname, 0),
                "sample_cells": sample,
            }
        else:
            added = {k: oc[k] for k in oc if k not in ic}
            modified = {k: f"{ic[k]} -> {oc[k]}" for k in oc if k in ic and ic[k] != oc[k]}
            removed_cnt = sum(1 for k in ic if k not in oc)
            if added or modified or removed_cnt:
                changed_sheets.append(sname)
                sheet_diffs[sname] = {
                    "formulas": f"{i_fcounts.get(sname, 0)}->{o_fcounts.get(sname, 0)}",
                    "added_count": len(added),
                    "modified_count": len(modified),
                    "removed_count": removed_cnt,
                    "sample_added": list(added.items())[:10],
                    "sample_modified": list(modified.items())[:10],
                }
            else:
                sheet_diffs[sname] = {"status": "unchanged", "formulas": o_fcounts.get(sname, 0)}

    return {
        "sheets_in": i_sheets,
        "sheets_out": o_sheets,
        "has_vba": has_vba,
        "chart_count": len(o_charts),
        "charts": o_charts,
        "changed_sheets": changed_sheets,
        "sheet_diffs": sheet_diffs,
    }


# ---------------------------------------------------------------------------
# PowerPoint (.pptx) Deep Semantic Inspector
# ---------------------------------------------------------------------------
def _inspect_pptx_slides(zf: ZipFile) -> tuple[list[dict[str, Any]], set[str]]:
    names = zf.namelist()
    media = {n for n in names if n.startswith("ppt/media/")}
    slide_parts = sorted(
        (n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
        key=lambda x: int(re.search(r"(\d+)", Path(x).stem).group(1)),  # type: ignore[union-attr]
    )
    slides: list[dict[str, Any]] = []
    for idx, sp in enumerate(slide_parts, start=1):
        raw = zf.read(sp)
        item: dict[str, Any] = {"slide": idx}
        rel_part = sp.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
        rel_targets: list[str] = []
        if rel_part in names:
            try:
                rroot = ET.fromstring(zf.read(rel_part))
                rel_targets = sorted(r.get("Target", "") for r in rroot if "media/" in (r.get("Target") or ""))
            except ET.ParseError:
                pass
        try:
            root = ET.fromstring(raw)
            texts = [t.text.strip() for t in root.iter(f"{A_NS}t") if t.text and t.text.strip()]
            item["text_preview"] = " | ".join(texts)[:220]
            item["text_count"] = len(texts)
            item["shapes"] = len(root.findall(f".//{P_NS}sp")) + len(root.findall(f".//{P_NS}pic"))
            item["media_refs"] = rel_targets
            tr = root.find(f".//{P_NS}transition")
            if tr is not None:
                children = list(tr)
                if children:
                    eff = children[0]
                    eff_type = _local(eff.tag)
                    eff_attrs = ",".join(f"{k}={v}" for k, v in sorted(eff.attrib.items()))
                    item["transition_type"] = eff_type
                    item["transition_sig"] = f"{eff_type}({eff_attrs})" if eff_attrs else eff_type
                else:
                    # Check p14/mc:AlternateContent nested transition tags
                    nested = [
                        _local(el.tag)
                        for el in tr.iter()
                        if _local(el.tag) not in {"transition", "AlternateContent", "Choice", "Fallback"}
                    ]
                    eff_type = nested[0] if nested else "transition_bare"
                    item["transition_type"] = eff_type
                    item["transition_sig"] = eff_type
            sem_key = f"{'|'.join(texts)}||{item['shapes']}||{','.join(rel_targets)}||{item.get('transition_sig', '')}"
            item["hash"] = _hash_bytes(sem_key.encode("utf-8"))
        except ET.ParseError:
            item["error"] = "xml_parse_error"
            item["hash"] = _hash_bytes(raw)
        slides.append(item)
    return slides, media


def _deep_diff_pptx(in_path: Path | None, out_path: Path) -> dict[str, Any]:
    try:
        with ZipFile(out_path) as oz:
            o_slides, o_media = _inspect_pptx_slides(oz)
    except (BadZipFile, OSError):
        return {"error": "invalid_zip"}

    i_slides: list[dict[str, Any]] = []
    i_media: set[str] = set()
    if in_path and in_path.is_file():
        try:
            with ZipFile(in_path) as iz:
                i_slides, i_media = _inspect_pptx_slides(iz)
        except (BadZipFile, OSError):
            pass

    changed_indices: list[int] = []
    changed_details: list[dict[str, Any]] = []
    for idx, osld in enumerate(o_slides, start=1):
        isld = i_slides[idx - 1] if idx - 1 < len(i_slides) else None
        if isld is None or isld["hash"] != osld["hash"]:
            changed_indices.append(idx)
            if len(changed_details) < 8:
                changed_details.append({
                    "slide": idx,
                    "shapes": f"{isld['shapes'] if isld else 0}->{osld.get('shapes', 0)}",
                    "text_preview": osld.get("text_preview", "")[:140],
                    "transition": osld.get("transition_sig"),
                })

    tr_types = [s["transition_type"] for s in o_slides if "transition_type" in s]
    tr_sigs = [s["transition_sig"] for s in o_slides if "transition_sig" in s]
    tr_summary: dict[str, Any] = {"slides_with_transition": len(tr_sigs)}
    if tr_sigs:
        first_sig = o_slides[0].get("transition_sig")
        last_sig = o_slides[-1].get("transition_sig")
        middle_types = [s.get("transition_type") for s in o_slides[1:-1] if s.get("transition_type")]
        tr_summary.update({
            "unique_effect_types": len(set(tr_types)),
            "unique_full_sigs": len(set(tr_sigs)),
            "first_eq_last": bool(first_sig and first_sig == last_sig),
            "first_sig": first_sig,
            "last_sig": last_sig,
            "middle_unique_types": len(set(middle_types)),
        })

    return {
        "slides_in": len(i_slides),
        "slides_out": len(o_slides),
        "media_added": sorted(o_media - i_media)[:10],
        "media_removed": sorted(i_media - o_media)[:10],
        "changed_slide_indices": changed_indices[:20],
        "changed_slides_sample": changed_details,
        "transition_summary": tr_summary,
    }


# ---------------------------------------------------------------------------
# Word (.docx) Deep Semantic Inspector
# ---------------------------------------------------------------------------
def _inspect_docx(zf: ZipFile) -> dict[str, Any]:
    names = zf.namelist()
    doc = ET.fromstring(zf.read("word/document.xml"))
    paras = ["".join(t.text or "" for t in p.iter(f"{W_NS}t")).strip() for p in doc.findall(f".//{W_NS}p")]
    nonempty_paras = [p for p in paras if p]
    tables = doc.findall(f".//{W_NS}tbl")
    drawings = len(doc.findall(f".//{W_NS}drawing"))
    txbx = sum(1 for el in doc.iter() if _local(el.tag) in {"txbx", "txbxContent"})
    media = sorted(n for n in names if n.startswith("word/media/"))
    hf = sum(1 for n in names if re.fullmatch(r"word/(?:header|footer)\d+\.xml", n))

    # Font families & sizes histogram
    fonts: Counter[str] = Counter()
    sizes: Counter[str] = Counter()
    for rpr in doc.iter(f"{W_NS}rPr"):
        rf = rpr.find(f"{W_NS}rFonts")
        if rf is not None:
            for attr in ("eastAsia", "ascii", "hAnsi"):
                val = rf.get(f"{W_NS}{attr}")
                if val:
                    fonts[val] += 1
                    break
        sz = rpr.find(f"{W_NS}sz")
        if sz is not None and sz.get(f"{W_NS}val"):
            sizes[str(sz.get(f"{W_NS}val"))] += 1

    pg_sizes = [
        {"w": e.get(f"{W_NS}w"), "h": e.get(f"{W_NS}h"), "orient": e.get(f"{W_NS}orient")}
        for e in doc.findall(f".//{W_NS}pgSz")[:3]
    ]
    tbl_samples = []
    for tbl in tables[:4]:
        rows = tbl.findall(f"{W_NS}tr")
        first_row = ["".join(t.text or "" for t in tc.iter(f"{W_NS}t")).strip()[:30] for tc in (rows[0].findall(f"{W_NS}tc") if rows else [])][:6]
        tbl_samples.append({"rows": len(rows), "header_cells": first_row})

    return {
        "paragraphs": len(paras),
        "nonempty_paragraphs": len(nonempty_paras),
        "total_chars": sum(len(p) for p in nonempty_paras),
        "tables": len(tables),
        "table_samples": tbl_samples,
        "drawings": drawings,
        "textboxes": txbx,
        "headers_footers": hf,
        "media_count": len(media),
        "page_sizes": pg_sizes,
        "top_fonts": fonts.most_common(6),
        "top_sizes_halfpt": sizes.most_common(6),
        "first_paras": [p[:100] for p in nonempty_paras[:5]],
        "last_paras": [p[:100] for p in nonempty_paras[-3:]],
        "para_set": set(nonempty_paras),
    }


def _deep_diff_docx(in_path: Path | None, out_path: Path) -> dict[str, Any]:
    try:
        with ZipFile(out_path) as oz:
            o = _inspect_docx(oz)
    except Exception:
        return {"error": "invalid_docx"}

    i_set: set[str] = set()
    i_summary: dict[str, Any] = {}
    if in_path and in_path.is_file():
        try:
            with ZipFile(in_path) as iz:
                inp = _inspect_docx(iz)
                i_set = inp.pop("para_set", set())
                i_summary = {
                    "paragraphs": inp["paragraphs"],
                    "tables": inp["tables"],
                    "drawings": inp["drawings"],
                    "textboxes": inp["textboxes"],
                    "media_count": inp["media_count"],
                    "total_chars": inp["total_chars"],
                }
        except Exception:
            pass

    o_set: set[str] = o.pop("para_set", set())
    added = sorted(o_set - i_set) if i_set else []
    removed = sorted(i_set - o_set) if i_set else []
    o["input_baseline"] = i_summary
    o["added_paras_count"] = len(added)
    o["removed_paras_count"] = len(removed)
    o["sample_added_paras"] = [p[:110] for p in added[:6]]
    o["sample_removed_paras"] = [p[:110] for p in removed[:6]]
    return o


def _deep_inspect_dir(input_dir: Path, cand_dir: Path) -> dict[str, Any]:
    in_office = {
        p.name: p
        for p in sorted(input_dir.iterdir())
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in ALLOWED_DELIVERY_EXTS
    }
    out_office = (
        {
            p.name: p
            for p in sorted(cand_dir.iterdir())
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in ALLOWED_DELIVERY_EXTS
        }
        if cand_dir.is_dir()
        else {}
    )
    base_diff = compute_structural_diff(input_dir, cand_dir)
    details: dict[str, Any] = {}
    # Limit full deep inspection to 8 files (sufficient for batch-docx like 001!)
    for fname, opath in list(out_office.items())[:8]:
        ext = opath.suffix.lower()
        ipath = in_office.get(fname)
        if ipath is None:
            same_ext = [p for p in in_office.values() if p.suffix.lower() == ext]
            if len(same_ext) == 1:
                ipath = same_ext[0]
        if ext in (".xlsx", ".xlsm"):
            details[fname] = _deep_diff_excel(ipath, opath)
        elif ext == ".pptx":
            details[fname] = _deep_diff_pptx(ipath, opath)
        elif ext == ".docx":
            details[fname] = _deep_diff_docx(ipath, opath)
        elif ext == ".pdf":
            raw = opath.read_bytes()
            details[fname] = {"bytes": len(raw), "pdf_pages": len(re.findall(rb"/Type\s*/Page\b", raw))}
    return {
        "files": sorted(out_office.keys()),
        "alarms": base_diff.get("alarms") or [],
        "details": details,
    }


def extract_deep_ooxml_semantic_diff(
    input_dir: Path,
    cand_a_dir: Path,
    cand_b_dir: Path,
) -> dict[str, Any]:
    """Compute side-by-side deep semantic diff for Candidate A and B + targeted render pages."""
    da = _deep_inspect_dir(input_dir, cand_a_dir)
    db = _deep_inspect_dir(input_dir, cand_b_dir)

    # Recommend exact 1-based page/slide indices to render for Diff-Guided Visual Judging!
    target_pages: list[int] = []
    for d in (da, db):
        for fname, info in (d.get("details") or {}).items():
            if not isinstance(info, dict):
                continue
            if fname.lower().endswith(".pptx"):
                for sidx in (info.get("changed_slide_indices") or [])[:3]:
                    if sidx not in target_pages:
                        target_pages.append(int(sidx))
    target_pages = sorted(target_pages)[:3]

    # For Excel where charts or new sheets were added, signal rendering the LAST pages (where new chart sheets land)
    prefer_last_pages = False
    for d in (da, db):
        for fname, info in (d.get("details") or {}).items():
            if isinstance(info, dict) and fname.lower().endswith((".xlsx", ".xlsm")):
                if info.get("chart_count", 0) > 0 or len(info.get("sheets_out") or []) > len(info.get("sheets_in") or []):
                    prefer_last_pages = True

    return {
        "A": da,
        "B": db,
        "render_plan": {
            "target_pages": target_pages,
            "prefer_last_pages": prefer_last_pages,
        },
    }
