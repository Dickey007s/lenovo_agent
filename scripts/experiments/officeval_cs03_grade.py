"""Officially regrade the three CS03 final Excel artifacts once each."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SUITE = ROOT / "outputs/officeval-cs03-20261125/recovery-run"
UPSTREAM = ROOT / "outputs/officeval-full-20261123/upstream"
TASKS = ("officeval_089", "officeval_097", "officeval_099")

sys.path.insert(0, str(UPSTREAM.resolve()))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import config
from core.worker import run_verifier
from officeval_score_lab import check_document


def main():
    (SUITE / "D/grader").mkdir(parents=True, exist_ok=True)
    for task in TASKS:
        result_path = SUITE / "D" / task / "result.json"
        run = json.loads(result_path.read_text(encoding="utf-8"))
        item = {"task": task, "execution": run["status"], "normalized": None}
        if run["status"] == "submitted":
            folder = (result_path.parent / "delivery").resolve()
            for name, expected in run["files"].items():
                artifact = folder / name
                if hashlib.sha256(artifact.read_bytes()).hexdigest() != expected:
                    raise ValueError(f"artifact changed: {task}/{name}")
                check_document(artifact, task[-3:] in config.COM_REQUIRED_VERIFIER_IDS)
            outcome = run_verifier(task[-3:], UPSTREAM / "verifiers" / f"{task}_verifier.py",
                                   folder, datetime.now(timezone.utc).isoformat())
            item["official"] = outcome
            if outcome.get("status") == "ok":
                item["normalized"] = max(0, outcome["total_score"]) / outcome["max_score"] if outcome["dim1_pass"] else 0.0
        target = SUITE / "D/grader" / f"{task}.json"
        if target.exists():
            raise FileExistsError(target)
        target.write_text(json.dumps(item, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(task, item["official"]["status"] if "official" in item else item["execution"], item["normalized"], flush=True)


if __name__ == "__main__":
    main()
