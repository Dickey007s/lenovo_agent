"""Grade frozen single-task deliveries with pinned OfficeVal workers, not agent prose."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import zipfile


def save(path, data):
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def check_document(path, com):
    if path.suffix.lower() == ".pdf":
        return
    if not zipfile.is_zipfile(path):
        # The official verifier owns normal file/format failures.
        return
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        if len(entries) > 20000 or sum(i.file_size for i in entries) > 300_000_000:
            raise ValueError("archive requires isolated inspection")
        if not com:
            return
        for info in entries:
            name = info.filename.lower()
            if any(x in name for x in ("vbaproject", "activex/", "embeddings/", "customui/")):
                raise ValueError("active Office content requires separate grading")
            if name.endswith((".rels", ".xml")):
                raw = z.read(info).lower()
                if any(x in raw for x in (b'targetmode="external"', b"targetmode='external'", b"ddeauto",
                                           b"<!doctype", b"includetext ", b"includepicture ")):
                    raise ValueError("external Office content requires separate grading")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("suite", type=Path)
    p.add_argument("upstream", type=Path)
    p.add_argument("--await-manifest", action="store_true")
    args = p.parse_args()
    sys.path.insert(0, str(args.upstream.resolve()))
    from core import config
    from core.worker import run_verifier
    if args.await_manifest:
        while not (args.suite / "manifest.json").exists():
            time.sleep(8)
    ids = json.loads((args.suite / "manifest.json").read_text())["tasks"]
    scores = args.suite / "grader"
    scores.mkdir(exist_ok=True)
    seen = {}
    while True:
        for key in ids:
            receipt = args.suite / key / "result.json"
            record = scores / (key + ".json")
            if key in seen or not receipt.exists():
                continue
            if record.is_file():
                seen[key] = json.loads(record.read_text(encoding="utf-8"))
                continue
            try:
                run = json.loads(receipt.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            item = dict(task=key, execution=run["status"], normalized=None)
            try:
                if run["status"] == "submitted":
                    num = key[-3:]
                    folder = (receipt.parent / "delivery").resolve()
                    for name, digest in run["files"].items():
                        path = folder / name
                        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                            raise ValueError("changed artifact")
                        check_document(path, num in config.COM_REQUIRED_VERIFIER_IDS)
                    outcome = run_verifier(num, args.upstream.resolve() / "verifiers" / (key + "_verifier.py"),
                                           folder, datetime.now(timezone.utc).isoformat())
                    item["official"] = outcome
                    if outcome["status"] == "ok":
                        item["normalized"] = (max(0, outcome["total_score"]) / outcome["max_score"]
                                              if outcome["dim1_pass"] else 0.0)
                elif run["status"] == "no_submission":
                    item["normalized"] = 0.0
            except Exception as exc:
                item["grade_error"] = str(exc)[:500]
            save(record, item)
            seen[key] = item
        vals = [v["normalized"] for v in seen.values() if v["normalized"] is not None]
        save(scores / "progress.json", dict(expected=len(ids), executed=len(seen), scored=len(vals),
             counts=dict(Counter(v["execution"] for v in seen.values())), pending_grade=len(seen)-len(vals),
             partial_mean_percent=(100*sum(vals)/len(vals) if vals else None),
             whole_mean_percent=(100*sum(vals)/len(ids) if len(vals)==len(ids) else None)))
        if len(seen) == len(ids):
            break
        time.sleep(8)


if __name__ == "__main__":
    main()
