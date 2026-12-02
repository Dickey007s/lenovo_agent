"""Post-hoc only: grade changed, rejected RG20 proposals against their exact pre-state."""
import json
import shutil
import tempfile
from pathlib import Path

from officeval_rg_grade import grade_new, read, sha256


ROOT = Path("outputs/officeval-rg20-20261124")
UPSTREAM = Path("outputs/officeval-full-20261123/upstream")


def main():
    panel = read(ROOT / "manifest.json")
    result = {"events": [], "scores": {}}
    for task in panel["tasks"]:
        events = []
        for arm in ("S", "D"):
            path = ROOT / arm / task / "result.json"
            for i, e in enumerate(read(path)["events"], 1):
                if e["accepted"] is False and e["before"] != e["candidate"]:
                    events.append((arm, i, e))
        if not events:
            continue
        dirs = list((ROOT / "traces" / task).glob("*/candidate-*"))
        dirs += [ROOT / a / task / "delivery" for a in ("B", "S", "D")]
        dirs += list((Path(panel["parent"])).glob(f"*/{task}/delivery"))
        blobs = {}
        for folder in dirs:
            for f in folder.glob("*"):
                if f.is_file():
                    blobs[(f.name, sha256(f))] = f
        cache = {}

        def score(mapping):
            signature = tuple(sorted(mapping.items()))
            if signature not in cache:
                with tempfile.TemporaryDirectory() as tmp:
                    delivery = Path(tmp) / "delivery"
                    delivery.mkdir()
                    for name, digest in signature:
                        shutil.copy2(blobs[(name, digest)], delivery / name)
                    grade = grade_new(task, {"status": "submitted", "files": mapping}, Path(tmp), UPSTREAM)
                    if grade["normalized"] is None:
                        raise RuntimeError(str(grade))
                receipt = f"{task}-{len(cache) + 1}"
                result["scores"][receipt] = {"files": mapping, "grade": grade}
                cache[signature] = receipt
            return cache[signature]

        for arm, i, e in events:
            b, c = score(e["before"]), score(e["candidate"])
            result["events"].append(dict(task=task, arm=arm, step=i, before=b, candidate=c,
                                         fixed=e["fixed"], regressed=e["regressed"], target=e["ids"]))
    target = ROOT / "rejection-audit-official.json"
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    for e in result["events"]:
        b, c = (result["scores"][e[k]]["grade"]["normalized"] * 100 for k in ("before", "candidate"))
        print(e["task"], e["arm"], e["step"], f"{b:.4f} -> {c:.4f} ({c-b:+.4f})")


if __name__ == "__main__":
    main()
