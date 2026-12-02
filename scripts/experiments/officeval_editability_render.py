"""Read-only PowerPoint render comparison; use after editability_score.py."""
import argparse
import csv
import io
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image, ImageChops, ImageStat, ImageDraw
from win32com.client import DispatchEx

from officeval_fix20_generate03 import dump, sha


def safe(path):
    with ZipFile(path) as z:
        if any(n.lower().endswith((".bin", ".exe")) or "/embeddings/" in n.lower()
               for n in z.namelist() if not n.endswith("/")):
            raise ValueError("active or embedded content")
        if any(r.get("TargetMode") == "External" for n in z.namelist() if n.endswith(".rels")
               for r in ET.fromstring(z.read(n))):
            raise ValueError("external relationship")


def render(root, task):
    files = {a: next((root / a / task / "delivery").glob("*.pptx")).resolve() for a in ["source", "native"]}
    for path in files.values():
        safe(path)
    proc = subprocess.check_output(["tasklist", "/fi", "imagename eq POWERPNT.EXE", "/fo", "csv", "/nh"])
    if any(row and row[0].lower() == "powerpnt.exe" for row in csv.reader(io.StringIO(proc.decode(errors="replace")))):
        raise RuntimeError("PowerPoint already open; leave existing user session untouched")
    dest = root.resolve() / "render"
    dest.mkdir(exist_ok=False)
    app = DispatchEx("PowerPoint.Application")
    counts = {}
    try:
        app.AutomationSecurity = 3
        for arm, file in files.items():
            doc = app.Presentations.Open(str(file), True, False, False)
            try:
                counts[arm] = doc.Slides.Count
                for i in range(1, doc.Slides.Count + 1):
                    doc.Slides(i).Export(str(dest / f"{arm}-{i:02}.png"), "PNG", 1280, 720)
            finally:
                doc.Close()
    finally:
        app.Quit()
    assert counts["source"] == counts["native"]
    contact = Image.new("RGB", (640, counts["source"] * 202), "white")
    draw = ImageDraw.Draw(contact)
    diffs = []
    for i in range(1, counts["source"] + 1):
        images = [Image.open(dest / f"{arm}-{i:02}.png").convert("RGB") for arm in files]
        delta = ImageChops.difference(*images)
        diffs.append(sum(ImageStat.Stat(delta).mean) / (3 * 255))
        for j, image in enumerate(images):
            contact.paste(image.resize((320, 180)), (320 * j, 202 * (i - 1) + 20))
            draw.text((320 * j + 2, 202 * (i - 1) + 1), f"{i}: {list(files)[j]}", fill="black")
    contact.save(dest / "contact.png")
    dump(dest / "visual.json", {"input_hashes": {k: sha(v) for k, v in files.items()},
        "slide_count": counts, "pixel_mean_absolute_difference_0_to_1": diffs,
        "note": "Whole-frame pixel difference is not a text accuracy or visual legibility measure."})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("task")
    args = p.parse_args()
    render(args.root, args.task)
