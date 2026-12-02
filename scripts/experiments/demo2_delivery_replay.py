"""Replay two frozen delivery layouts through the current ASGI API and real provider."""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from services.api.app.config import get_settings
from services.api.app.main import create_app


def main():
    root = Path(__file__).resolve().parents[2]
    spec = json.loads(Path(__file__).with_name("demo2_delivery_groups.json").read_text(encoding="utf8"))
    assert get_settings().state_store_mode == "memory"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = root / "outputs/research" / ("demo2-delivery-replay-" + stamp)
    out.mkdir()
    def save(name, obj):
        with (out / name).open("x", encoding="utf8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
    save("freeze.json", {"spec": spec, "hashes": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
        (Path(__file__), root / "services/api/app/application/minutes_splitter.py",
         root / "docs/research/DEMO2-DELIVERY-GROUPS-PROTOCOL-20261122.md")}})
    with TestClient(create_app(), headers={"x-user-id": "qa-delivery-" + stamp}) as client:
        for layout in ("grouped", "separate"):
            clauses = spec["clauses"]
            minutes = "\n".join(["周会交接记录", *(c["text"] for c in clauses), spec[layout]["closing"]])
            r = client.post("/v1/harness/minutes/split", json={"minutes": minutes})
            split = r.json()
            save(layout + "-split.json", {"http": r.status_code, "result": split})
            todos = split.get("todos", [])
            def bindings(t):
                return [i for i,c in enumerate(clauses) if all(v in t["instruction"] for v in c["files"] + c["scope"])]
            groups = [bindings(t) for t in todos]
            ok = (r.is_success and split["method"] == "model" and not split.get("human_followups")
                  and sorted(groups) == sorted(spec[layout]["groups"])
                  and all(t.get("candidate_kind") == "task" and t["source_quote"] and t["source_quote"] in minutes for t in todos)
                  and all(all((c["files"][0] in t["instruction"]) == (i in group)
                              for i,c in enumerate(clauses)) for t,group in zip(todos, groups)))
            receipts = []
            if ok:
                for i, todo in enumerate(todos):
                    resp = client.post("/v1/harness/runs", json={
                        "instruction": todo["instruction"], "idempotency_key": f"{layout}-{stamp}-{i}",
                        "execution_policy":"automatic_readonly", "output_preference":"analysis_only",
                        "loop":{"max_rounds":3,"max_files_per_round":8,"max_model_calls":8,"deadline_seconds":600}})
                    resp.raise_for_status()
                    run = resp.json()["run"]
                    receipts.append({"id":run["run_id"],"group":groups[i],"http":resp.status_code})
                save(layout + "-starts.json", receipts)
                deadline = time.monotonic() + 635
                while True:
                    rows = []
                    for receipt in receipts:
                        response = client.get("/v1/harness/runs/" + receipt["id"])
                        response.raise_for_status()
                        run = response.json()
                        workers = run["worker_runs"]
                        rows.append({**receipt,"status":run["status"],"simulated":run["simulated"],
                            "mode":(run.get("topology_admission") or {}).get("mode"),
                            "calls":run["budget"]["model_calls_used"],
                            "worker_calls":sum(bool(w["model_called"]) for w in workers),
                            "worker_used":sum(bool(w["output_used"]) for w in workers),
                            "last_event":(run.get("events") or [{}])[-1].get("event_name"),
                            "decision":((run.get("rounds") or [{}])[-1].get("next_step") or {}).get("decision"),
                            "findings":[{"fact":f["fact_summary"],"anchors":[[a["file_ref"],a["start"],a["end"]]
                                for a in f["evidence_anchors"]]} for f in (run.get("result") or {}).get("findings",[])]})
                    if all(row["status"] in {"completed","stopped","failed"} or
                           (row["status"] == "waiting_input" and (row["last_event"] == "automatic_scope_blocked" or
                            row["decision"] not in {None,"dispatch_workers"})) for row in rows) or time.monotonic() >= deadline:
                        save(layout + "-observed.json", rows)
                        break
                    time.sleep(1)
            print(layout, r.status_code, groups, "started", len(receipts), out, flush=True)


if __name__ == "__main__":
    main()
