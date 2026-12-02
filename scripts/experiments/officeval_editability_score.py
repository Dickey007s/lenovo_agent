"""Grade the byte-identical source control and a frozen editable PPT side by side."""
import argparse
import shutil
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from officeval_differential_witness import DATA, M, O, read, sha
from officeval_fix20_generate03 import dump
from officeval_rg_grade import grade_new


def slide_text(path):
    with ZipFile(path) as z:
        ns = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
              "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
        pages = [n for n in z.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
        return {n: sum(any(t.text and t.text.strip() for t in s.findall(".//a:t", ns))
                       for s in ET.fromstring(z.read(n)).findall(".//p:sp", ns)) for n in pages}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("generated", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    m, t = read(M), args.task
    u, = m["contracts"][t]["units"]
    src = DATA / "task_files" / t / u["base"]
    assert sha(src) == m["inputs"][t][u["base"]]
    frozen = {"task": t, "panel": sha(M), "input_sha256": sha(src), "arms": {}}
    for arm, candidate in (("source", src), ("native", args.generated)):
        folder = args.out / arm / t / "delivery"
        folder.mkdir(parents=True, exist_ok=False)
        target = folder / u["name"]
        shutil.copyfile(candidate, target)
        assert sha(target) == sha(candidate)
        frozen["arms"][arm] = {"files": {u["name"]: sha(target)}, "text_shapes": slide_text(target)}
    dump(args.out / "freeze.json", frozen)
    for arm, rec in frozen["arms"].items():
        folder = args.out / arm / t
        grade = grade_new(t, {"status": "submitted", "files": rec["files"]}, folder, O / "officeval-full-20261123/upstream")
        dump(folder / "grade.json", grade)
        print(arm, sum(rec["text_shapes"].values()), grade["normalized"], grade.get("grade_error"))


if __name__ == "__main__":
    main()
