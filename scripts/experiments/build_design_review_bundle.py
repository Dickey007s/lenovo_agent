"""Package immutable teammate originals alongside a small, explicit review supplement."""
import argparse
import hashlib
import json
import os
import posixpath
import re
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = "docs/设计方案/"
SUPPLEMENT = {
    "review/design.pdf": DESIGN + "个人办公及移动办公场景交互设计方案_v2.0.pdf",
    "review/levels.pdf": "docs/design/DEMO3-SIX-LEVEL-QUICK-REFERENCE.pdf",
    "review/meeting.html": DESIGN + "figma/demo2-review/review.html",
    "review/meeting.mp4": DESIGN + "演示视频/Demo2-纪要到逐项执行.mp4",
    "review/handoff.pdf": DESIGN + "图11增补_同批待办与人工判断.pdf",
    "review/live-receipts.json": "docs/evidence/DEMO2-HANDOFF-LIVE-RECEIPTS-20261122.json",
    "review/paired.csv": "docs/evidence/DEMO2-DELIVERY-TRANSITIONS-20261121.csv",
    "review/acceptance.pdf": DESIGN + "Demo2委派收益验收增补_评审稿.pdf",
    "review/masrouter.png": "docs/research/delegation-figures/masrouter.png",
    "review/agentdropout.png": "docs/research/delegation-figures/agentdropout.png",
}

BOOK = DESIGN + "三场景会议验收台账_v1.xlsx"
# A workbook hyperlink is not permission to put an arbitrary repository file in a handoff.
BOOK_TARGETS = {
    DESIGN + "个人办公及移动办公场景交互设计方案_v2.0.docx", DESIGN + "设计方案交付核对清单.md",
    DESIGN + "用户验收/Demo2-同调用盲评-v1/主持人说明.md",
    DESIGN + "用户验收/Demo3-设计师独立判级-v1/主持人说明.md",
    DESIGN + "用户验收/三场景竞品同题-v1/主持与判分.md",
    *("docs/" + p + ".md" for p in (
        "todos/DELEGATION-BENEFIT-DEFINITION-ACCEPTANCE-20261113", "todos/PROTOTYPE-SELECTION-REVIEW-20261121",
        "research/DEMO2-DELEGATION-VERDICT-20261122", "research/DEMO2-WHAT-DELEGATION-BUYS-20261121",
        "research/THREE-DEMO-COMPETITIVE-CLAIM-CHECK-20261122", "design/DEMO1-STOP-CONDITIONS-20261121",
        "design/OFFICE-RULE-DICTIONARY-20261121", "evidence/DEMO2-CONFIRM-GROUP-20261122",
        "evidence/DEMO2-MEETING-HUMAN-HANDOFF-20261122", "evidence/DEMO2-HANDOFF-LIVE-CONTRAST-20261122",
        "evidence/DEMO3-L0-AND-LEVEL-GUIDE-20261121", "evidence/DEMO3-L4-SESSION-20261122",
        "evidence/THREE-DEMO-PORTABLE-REVIEW-20261122")),
}
V2 = {
    BOOK: BOOK,
    "review/acceptance-v2.pdf": DESIGN + "Demo2委派收益验收增补_评审稿_v2.pdf",
    "review/stops.html": DESIGN + "figma/demo2-two-stops/review.html",
    "review/long.png": "docs/evidence/DEMO2-LONG-DOCUMENT-20261122.png",
    "review/long.json": "docs/evidence/DEMO2-LONG-DOCUMENT-20261122.json",
    "review/notices.json": "docs/evidence/DEMO2-NOTICE-SCOPE-20261122.json",
    "review/missing.json": "docs/evidence/DEMO2-NOTICE-PREFLIGHT-20261122.json",
    "review/human-notes.png": "docs/evidence/DEMO2-ROLE-NOTES-20261122.png",
    "review/l4.png": "docs/evidence/DEMO3-CURRENT-CHECKS-MOBILE-20261122.png",
}


def workbook_targets(book):
    with zipfile.ZipFile(book) as archive:
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet2.xml"))
    targets = []
    for node in sheet.findall(".//{*}f"):
        expr = node.text or ""
        if expr.startswith("HYPERLINK"):
            m = re.fullmatch(r'HYPERLINK\("([^"]+)","[^"]+"\)', expr)
            if not m:
                raise ValueError("Unsupported workbook link")
            p = posixpath.normpath(posixpath.join(posixpath.dirname(BOOK), m[1]))
            if p not in BOOK_TARGETS:
                raise ValueError("Not an approved handoff document: " + p)
            targets.append(p)
    if len(targets) != 21 or set(targets) != BOOK_TARGETS:
        raise ValueError("Workbook review links changed; recheck before packaging")
    return targets


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(revision, index, dest, meeting_v2=False):
    commit = git("rev-parse", "--verify", revision + "^{commit}").decode().strip()
    tree = git("ls-tree", "-r", "-z", commit, "--", DESIGN).split(b"\0")
    records = []
    if dest.exists():
        raise FileExistsError(dest)
    if not any(tree):
        raise ValueError("Missing remote design directory")
    # Fail without leaving an apparently complete ZIP at the published path.
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staging = Path(tmp) / "stage.zip"
        with zipfile.ZipFile(staging, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as out:
            for entry in filter(None, tree):
                meta, name = entry.split(b"\t", 1)
                mode, kind, oid = meta.decode().split()
                source = name.decode("utf-8")
                if kind != "blob" or mode not in {"100644", "100755"} or not source.startswith(DESIGN):
                    raise ValueError(source)
                arc = "original/" + source[len(DESIGN):]
                blob = git("cat-file", "blob", oid)
                work = ROOT / source
                local = work.read_bytes() if work.is_file() and not work.is_symlink() else None
                comparison = ("missing_or_not_regular" if local is None else "identical" if local == blob
                              else "line_endings" if b"\x00" not in blob and
                              local.replace(b"\r\n", b"\n") == blob.replace(b"\r\n", b"\n") else "different")
                out.writestr(arc, blob)
                records.append(dict(path=arc, bytes=len(blob), sha256=sha(blob), git_blob=oid,
                                    worktree=comparison, local_sha256=sha(local) if local is not None else None))
            supplements = SUPPLEMENT.copy()
            if meeting_v2:
                supplements.update(V2)
                supplements.update({p:p for p in workbook_targets(ROOT / BOOK)})
            for name, file in [("index.html", index), *((k, ROOT / v) for k, v in supplements.items())]:
                data = file.read_bytes()
                out.writestr(name, data)
                records.append(dict(path=name, sha256=sha(data), bytes=len(data)))
            out.writestr("manifest.json", json.dumps(dict(source_commit=commit, original_directory=DESIGN,
                records=records), ensure_ascii=False, indent=2))
        with zipfile.ZipFile(staging) as z:
            assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist())) == len(records)+1
            for r in records:
                if sha(z.read(r["path"])) != r["sha256"]:
                    raise ValueError(r["path"])
        os.link(staging, dest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("commit")
    p.add_argument("index", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--meeting-v2", action="store_true")
    args = p.parse_args()
    build(args.commit, args.index, args.dest, args.meeting_v2)
