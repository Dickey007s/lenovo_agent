"""Offline OCR transfer prototype for rasterized OfficeVal PowerPoint text."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from tempfile import TemporaryDirectory
from statistics import median
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Pt


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "outputs/officeval-cs02r-20261124/manifest.json"
DATA = ROOT / "outputs/ov-full-data/task_files"
OUT = ROOT / "outputs/officeval-editable-transfer-20261125"
MAX_SIDE = 2200


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def rasterized_candidates():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    result = []
    for task in manifest["tasks"]:
        units = manifest.get("contracts", {}).get(task, {}).get("units", [])
        public_request = " ".join(str(unit.get("goal", "")) for unit in units)
        request_match = bool(re.search(r"可编辑|编辑元素|文字.{0,8}编辑|editable", public_request, re.I))
        folder = DATA / task
        found = False
        for path in sorted(folder.glob("*.pptx")):
            found = True
            prs = Presentation(path)
            slide_facts = []
            for slide_no, slide in enumerate(prs.slides, 1):
                pictures = [s for s in slide.shapes if s.shape_type == 13]
                texts = [s for s in slide.shapes if getattr(s, "has_text_frame", False) and s.text.strip()]
                full = [s for s in pictures if s.left == 0 and s.top == 0 and s.width >= prs.slide_width * .98 and s.height >= prs.slide_height * .98]
                if full:
                    slide_facts.append({"slide": slide_no, "full_slide_pictures": len(full), "editable_text_shapes": len(texts)})
            result.append({"task": task, "file": path.name, "path": str(path.relative_to(ROOT)), "public_request_match": request_match, "eligible_raster_slides": slide_facts, "route": "candidate" if request_match and slide_facts else "abstain", "reason": "request_and_full_slide_raster" if request_match and slide_facts else "request_not_about_editable_text" if not request_match else "no_full_slide_raster"})
        if not found:
            result.append({"task": task, "public_request_match": request_match, "eligible_raster_slides": [], "route": "abstain", "reason": "no_pptx_input"})
    return result


def convert(source: Path, output: Path):
    with TemporaryDirectory(prefix="officeval-ocr-") as scratch:
        return _convert(source, output, Path(scratch))


def _convert(source: Path, output: Path, temp: Path):
    prs = Presentation(source)
    slide_receipts = []
    eligible = 0
    for slide_no, slide in enumerate(prs.slides, 1):
        # Recover source text shapes before considering raster OCR.
        if any(getattr(s, "has_text_frame", False) and s.text.strip() for s in slide.shapes):
            slide_receipts.append({"slide": slide_no, "status": "abstained_existing_text"})
            continue
        pictures = [s for s in slide.shapes if s.shape_type == 13]
        full = [s for s in pictures if s.left == 0 and s.top == 0 and s.width >= prs.slide_width * .98 and s.height >= prs.slide_height * .98]
        if len(full) != 1:
            slide_receipts.append({"slide": slide_no, "status": "abstained_no_unique_full_slide_image"})
            continue
        pic = full[0]
        import io
        image = Image.open(io.BytesIO(pic.image.blob)).convert("RGB")
        if max(image.size) > MAX_SIDE:
            slide_receipts.append({"slide": slide_no, "status": "abstained_image_bound", "image_size": image.size})
            continue
        source_image = temp / f"slide-{slide_no:02}.png"
        image.save(source_image)
        ps1 = Path(__file__).with_name("officeval_editable_transfer_ocr.ps1")
        proc = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1), "-ImagePath", str(source_image)], capture_output=True, text=True, timeout=90)
        if proc.returncode:
            slide_receipts.append({"slide": slide_no, "status": "abstained_ocr_error", "error": proc.stderr.strip()[-400:]})
            continue
        raw = json.loads(proc.stdout.strip().splitlines()[-1])
        lines = []
        for row in raw["lines"]:
            text = re.sub(r"\s+", "", row.get("text", ""))
            words = row.get("words", [])
            if not text or not words:
                continue
            x0 = max(0, int(min(w["x"] for w in words)))
            y0 = max(0, int(min(w["y"] for w in words)))
            x1 = min(image.width, int(max(w["x"] + w["width"] for w in words)))
            y1 = min(image.height, int(max(w["y"] + w["height"] for w in words)))
            if x1 > x0 and y1 > y0:
                lines.append({"text": text, "box": [x0, y0, x1, y1]})
        if not lines:
            slide_receipts.append({"slide": slide_no, "status": "abstained_no_ocr_text"})
            continue
        # Editable transfer is limited to text lines over a locally uniform background.
        draw = __import__("PIL.ImageDraw", fromlist=["ImageDraw"]).Draw(image)
        conversions = []
        for line in lines:
            x0, y0, x1, y1 = line["box"]
            pad = max(3, int((y1-y0)*.12))
            a,b,c,d = max(0,x0-pad),max(0,y0-pad),min(image.width,x1+pad),min(image.height,y1+pad)
            px = image.load()
            ring = [px[x,y] for x in range(a,c) for y in range(b,d) if x-a < 3 or y-b < 3 or c-1-x < 3 or d-1-y < 3]
            bg = tuple(int(median(p[i] for p in ring)) for i in range(3))
            spread = max(max(p[i] for p in ring)-min(p[i] for p in ring) for i in range(3))
            if spread > 28:
                line["status"] = "abstained_text_background_not_flat"
                continue
            crop = list(image.crop((x0,y0,x1,y1)).getdata())
            ink = [p for p in crop if sum(abs(p[i]-bg[i]) for i in range(3)) > 80]
            color = tuple(int(median(p[i] for p in ink)) for i in range(3)) if ink else (20,20,20)
            draw.rectangle((a,b,c,d), fill=bg)
            line.update(status="converted", color_rgb=list(color))
            conversions.append((line,color))
        if conversions:
            # Replace the raster itself with its cleaned pixels before adding native text shapes.
            buf = io.BytesIO()
            image.save(buf, format="PNG")
            old_element = pic._element
            slide.shapes.add_picture(io.BytesIO(buf.getvalue()), pic.left, pic.top, pic.width, pic.height)
            old_element.getparent().remove(old_element)
        slide_scale_x = pic.width / image.width
        slide_scale_y = pic.height / image.height
        for line,color in conversions:
            x0, y0, x1, y1 = line["box"]
            left, top = int(pic.left + x0 * slide_scale_x), int(pic.top + y0 * slide_scale_y)
            width, height = max(1, int((x1-x0) * slide_scale_x)), max(1, int((y1-y0) * slide_scale_y))
            shape = slide.shapes.add_textbox(left, top, width, height)
            tf = shape.text_frame
            tf.clear()
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            run = p.add_run()
            run.text = line["text"]
            run.font.name = "Microsoft YaHei"
            run.font.size = Pt(max(5, min(56, height / 12700 * .9)))
            run.font.color.rgb = RGBColor(*color)
            line["slide_box_emu"] = [left, top, width, height]
        if conversions:
            eligible += 1
        status = "converted" if conversions and len(conversions)==len(lines) else "partially_converted" if conversions else "abstained_no_safe_background"
        slide_receipts.append({"slide": slide_no, "status": status, "ocr_lines": lines, "text_shapes_added": len(conversions)})
    if eligible == 0:
        return {"status": "abstained", "reason": "No slide passed bounded offline OCR eligibility", "slides": slide_receipts}
    output.parent.mkdir(parents=True, exist_ok=True)
    prs.save(output)
    return {"status": "partial_conversion", "converted_slides": eligible, "slides": slide_receipts, "output": str(output.relative_to(ROOT))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=DATA / "officeval_072/Illuminating_the_Starry_Sky.pptx")
    ap.add_argument("--output", type=Path, default=OUT / "officeval_072_editable.pptx")
    ap.add_argument("--report", type=Path, default=OUT / "officeval_072_report.json")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    source = args.source.resolve()
    if args.report.exists() or args.output.exists():
        raise FileExistsError("Use new output and report paths; existing experiment records are immutable")
    report = {"task": "officeval_072", "request": "make text editable, preserve appearance", "engine": "Windows.Media.Ocr WinRT zh-Hans-CN local inference", "network_inference": False, "source": str(source.relative_to(ROOT)), "source_sha256": sha256(source), "fixed20_manifest_sha256": sha256(MANIFEST), "eligibility_sweep": rasterized_candidates()}
    report["conversion"] = convert(source, args.output.resolve())
    report["output_sha256"] = sha256(args.output.resolve()) if args.output.exists() else None
    report_path = args.report.resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({"report": str(report_path.relative_to(ROOT)), "conversion": report["conversion"], "sweep_candidates": len(report["eligibility_sweep"])}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
