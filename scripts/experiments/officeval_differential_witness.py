"""Offline comparison of alternative Office files; selection never reads grades."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
O = ROOT / "outputs"
DATA = O / "ov-full-data"
M = O / "officeval-cs02r-20261124/manifest.json"
BASE = O / "officeval-cs04-20261125/runs/v3/partial/C"
COPY = O / "officeval-fix20-02-20261125/copy-control"
PAIR = O / "officeval-fix20-03-20261125"
FULL = O / "officeval-fix20-04-20261125"
ARMS = {"C": PAIR / "C/tasks", "D": PAIR / "D/tasks", "F": FULL / "F/tasks"}
POOLS = {"reference": "", "single": "C", "assistant": "D", "two_main": "CF", "team": "CD"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def hashes(folder):
    return {p.name: sha(p) for p in sorted(folder.glob("*")) if p.is_file()}


def witnesses(instruction, path):
    """Necessary observable conditions only, never a score for visual fidelity."""
    with ZipFile(path) as z:
        names = set(z.namelist())
        parts = sorted(n for n in names if re.fullmatch(
            r"word/document.xml|ppt/slides/slide\d+.xml|xl/workbook.xml|xl/charts/chart\d+.xml|xl/worksheets/sheet\d+.xml|xl/sharedStrings.xml", n))
        if not parts:
            return set(), False
        roots = {n: ET.fromstring(z.read(n)) for n in parts}
        for n, root in roots.items():
            p = Path(n)
            relfile = (p.parent / "_rels" / (p.name + ".rels")).as_posix()
            ids = {e.get("Id") for e in ET.fromstring(z.read(relfile))} if relfile in names else set()
            if any(v not in ids for e in root.iter() for k, v in e.attrib.items() if k.startswith(REL)):
                return set(), False
        seen = set()
        for n, root in roots.items():
            texts = [e.text for e in root.iter() if e.tag.endswith("}t") and e.text]
            joined = "".join(texts)
            for match in re.finditer(r"[“「]([^”」\n]{1,80})[”」]", instruction):
                left = re.split(r"[。；，,\n]", instruction[:match.start()])[-1]
                if re.search(r"加|增|写|叫|标题|设为|改为", left) and not re.search(r"不|删除|参考|示例", left):
                    if match[1] in joined:
                        seen.add("literal:" + match[1])
            if n.startswith("ppt/slides") and re.search(r"可.*?编辑|还能编辑", instruction) and texts:
                seen.add("editable-text:" + n)
            if "边框" in instruction and n == "word/document.xml":
                for i, tbl in enumerate(root.findall(".//{*}tbl")):
                    if tbl.find("./{*}tblPr/{*}tblBorders") is not None:
                        seen.add(f"table-borders:{i}")
            if n == "word/document.xml" and re.search(r"删.{0,50}(?:所有|全部)图片", instruction):
                if not any(e.tag.endswith(("}drawing", "}pict")) for e in root.iter()):
                    seen.add("no-images")
            if n == "xl/workbook.xml":
                actual = {s.get("name", "").casefold() for s in root.findall(".//{*}sheet")}
                seen.update("sheet:" + s for s in re.findall(r"\bsheet\d+", instruction.casefold(), re.ASCII) if s in actual)
            if "切换" in instruction and n.startswith("ppt/slides"):
                if root.find(".//{*}transition") is not None:
                    seen.add("transition:" + n)
        return seen, True


def choose(pool, options):
    # Accept only a strict superset of witnessed facts, not the largest file.
    current = "reference"
    for arm in pool:
        x, old = options.get(arm), options[current]
        if x and x["valid"] and x["facts"] and set(x["facts"]) > set(old["facts"]):
            current = arm
    return current


def freeze():
    m = read(M)
    rows = {}
    for t in m["tasks"]:
        units = m["contracts"][t]["units"]
        expected = {x["name"] for x in units}
        ref = BASE / t / "delivery"
        if not hashes(ref):
            ref = COPY / t / "delivery"
        instruction = read(DATA / "tasks" / (t + ".json"))["instruction"]
        options = {}
        for arm, folder in {"reference": ref, **{k: v / t / "delivery" for k, v in ARMS.items()}}.items():
            files = hashes(folder)
            if arm != "reference":
                result = read(folder.parent / "result.json")
                if not result.get("candidate_available"):
                    continue
                if result["files"] != files:
                    raise ValueError((t, arm, "files differ"))
            facts, valid = set(), set(files) == expected
            for name in sorted(files):
                f, ok = witnesses(instruction, folder / name)
                facts.update(name + ":" + s for s in f)
                valid &= ok
            options[arm] = dict(facts=sorted(facts), valid=valid, files=files)
        rows[t] = {"options": options, "routes": {k: choose(v, options) for k, v in POOLS.items()}}
    return {"manifest_sha256": sha(M), "method_sha256": sha(Path(__file__)), "rows": rows}


def score(frozen):
    rows = []
    for t, row in frozen["rows"].items():
        scores = {}
        for arm, opt in row["options"].items():
            if arm == "reference":
                base = read(BASE / t / "result.json")
                grd = read(BASE / "grader" / (t + ".json")) if base["files"] else read(COPY / t / "grade.json")
                if opt["files"] != (base["files"] or grd.get("files", {})):
                    raise ValueError((t, arm, "reference differs"))
                if not opt["files"] and grd.get("execution") == "source_unavailable":
                    scores[arm] = 0.0
                    continue
            else:
                root = FULL / "formal" if arm == "F" else PAIR / "formal-v2"
                ds = [read(p) for p in (root / "candidate-grader" / t).glob("*.json")]
                grd, = [d for d in ds if d["files"] == opt["files"]]
            scores[arm] = None if grd["normalized"] is None else grd["normalized"] * 100
        row_scores = {key: scores[arm] for key, arm in row["routes"].items()}
        rows.append(dict(task=t, picks=row["routes"], scores=row_scores, available=scores,
                         ceilings={k: max((scores[a] for a in ["reference", *v] if scores.get(a) is not None), default=None)
                                   for k, v in POOLS.items()}))
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["freeze", "score"])
    p.add_argument("path", type=Path)
    args = p.parse_args()
    dst = args.path / (args.action + ".json")
    args.path.mkdir(parents=True, exist_ok=True)
    if args.action == "freeze":
        data = freeze()
    else:
        snapshot = read(args.path / "freeze.json")
        if snapshot["method_sha256"] != sha(Path(__file__)) or snapshot["manifest_sha256"] != sha(M):
            raise ValueError("frozen method or manifest changed")
        data = score(snapshot)
    with dst.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
