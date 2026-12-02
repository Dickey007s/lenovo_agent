"""Compare one splitter on fixed meeting fixtures. No runs, dispatch, or model-based grading."""
import argparse
import hashlib
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.app.api.minutes_routes import router
from services.api.app.application import minutes_splitter
from services.api.app.config import get_settings

CASES = Path(__file__).with_name("demo2_commitment_cases.json")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def grounded_lines(quotes, lines):
    hits = set()
    for q in quotes:
        if not q:
            return None
        positions = [i for i, line in enumerate(lines) if q in line]
        if len(positions) != 1:
            return None
        hits.add(positions[0])
    return hits


def score(case, split):
    lines = case["lines"]
    witnesses = list(map(set, case["human"]))
    required = case.get("context_required", [[] for _ in witnesses])
    expected = set(range(len(witnesses)))
    notes = []
    identified = []
    for note in split["human_followups"]:
        pos = grounded_lines(note["quotes"], lines)
        ids = {i for i in expected if pos and pos & witnesses[i]}
        notes.append({"lines": sorted(pos or ()), "groups": sorted(ids)})
        if len(ids) == 1:
            i = next(iter(ids))
            if set(required[i]) <= pos:
                identified.append(i)
    human_ok = len(notes) == len(expected) and sorted(identified) == sorted(expected)
    anchors = [grounded_lines([t["source_quote"]], lines) for t in split["todos"]]
    agent_ok = (all(p and len(p) == 1 for p in anchors) and
                sorted(next(iter(p)) for p in anchors) == sorted(case["agent"]))
    return {"notes": notes, "agent_lines": [sorted(p or ()) for p in anchors],
            "human_ok": human_ok, "agent_ok": agent_ok, "pass": human_ok and agent_ok}


def run(group, target):
    settings = get_settings()
    if not settings.llm_api_key or not settings.llm_base_url:
        raise RuntimeError("No configured provider")
    raw = CASES.read_bytes()
    cases = [c for c in json.loads(raw)["cases"] if c["set"] == group]
    app = FastAPI()
    app.include_router(router)
    result = {"set": group, "model": settings.llm_model, "manifest_sha256": sha(raw),
              "prompt_sha256": sha(minutes_splitter._SYSTEM.encode()), "cases": []}
    with target.open("x", encoding="utf8") as f, TestClient(app) as client:
        for c in cases:
            text = "\n".join(c["lines"])
            r = client.post("/v1/harness/minutes/split", json={"minutes": text})
            entry = {"id": c["id"], "input_sha256": sha(text.encode()), "http": r.status_code}
            if r.is_success:
                s = r.json()
                entry.update(method=s["method"], human_followups=s["human_followups"], todos=s["todos"],
                             assessment=score(c, s))
            result["cases"].append(entry)
            f.seek(0)
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.truncate()
            f.flush()
            print(entry["id"], entry.get("method"), entry.get("assessment"), flush=True)


def audit(group, target):
    raw = CASES.read_bytes()
    result = json.loads(target.read_bytes())
    cases = [c for c in json.loads(raw)["cases"] if c["set"] == group]
    if (result["manifest_sha256"] != sha(raw) or result["set"] != group or
            [r["id"] for r in result["cases"]] != [c["id"] for c in cases]):
        raise ValueError("Receipt does not match the frozen cohort")
    passed = adopted = 0
    for c, row in zip(cases, result["cases"], strict=True):
        if row["input_sha256"] != sha("\n".join(c["lines"]).encode()):
            raise ValueError("Meeting changed")
        if row["http"] != 200:
            continue
        actual = score(c, row)
        if actual != row["assessment"]:
            raise ValueError("Recorded assessment differs from source-line reassessment")
        if row["method"] == "model":
            adopted += 1
            passed += int(actual["pass"])
    print(f"{group}: attempted={len(cases)}, model_adopted={adopted}, model_passed={passed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=["paired", "heldout"])
    parser.add_argument("new_output", type=Path)
    parser.add_argument("--audit", action="store_true", help="Re-score an existing receipt offline")
    args = parser.parse_args()
    (audit if args.audit else run)(args.group, args.new_output)
