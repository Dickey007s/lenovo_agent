"""One structured executable-edit opportunity for each FIX20 task."""

import argparse
import concurrent.futures
import hashlib
import json
import shutil
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import officeval_hg_mutate as executor
import officeval_lab_suite as lab

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "outputs/ov-full-data"
CS02R = REPO / "outputs/officeval-cs02r-20261124"
CS04 = REPO / "outputs/officeval-cs04-20261125/runs/v3/partial/C"
FIX01 = REPO / "outputs/officeval-fix20-01-20261125"
OUT = REPO / "outputs/officeval-fix20-02-20261125"
PROTOCOL = REPO / "docs/evidence/DEMO2-FIX20-02-GENERATION-PROTOCOL.md"
PATCH_SDK = REPO / "scripts/experiments/officeval_patch_sdk.py"
PATCH_TRANSPORT = REPO / "scripts/experiments/officeval_patch_transport.py"
MODEL_TOOL = {
    "name": "submit_artifact_patch",
    "description": "Submit concrete executable changes to the owned Office files, one mutation per target.",
    "parameters": {"type": "object", "properties": {"edits": {"type": "array", "items": {
        "type": "object", "properties": {"target": {"type": "string"},
        "mutation": {"type": "string", "description": "Python function body for mutate(obj, source_dir, target); modify obj with an actual requested change."}},
        "required": ["target", "mutation"]}}}, "required": ["edits"]}
}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def digest_files(folder):
    return {p.name: sha(p) for p in sorted(folder.iterdir()) if p.is_file()}


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_cfg():
    cfg = {}
    for line in (REPO / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith(("LLM_BASE_URL=", "LLM_MODEL=", "LLM_API_KEY=")):
            key, value = line.split("=", 1)
            cfg[key] = value.strip().strip("\"'")
    if cfg.get("LLM_MODEL") != "deepseek-v4-pro" or not all(cfg.get(k) for k in
            ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY")):
        raise ValueError("required model configuration unavailable")
    return cfg


def model_once(cfg, messages):
    body = json.dumps(dict(model=cfg["LLM_MODEL"], messages=messages, stream=False,
                           tools=[dict(type="function", function=MODEL_TOOL)],
                           tool_choice=dict(type="function", function={"name": MODEL_TOOL["name"]}),
                           max_tokens=12000, thinking={"type": "disabled"})).encode()
    req = urllib.request.Request(cfg["LLM_BASE_URL"].rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + cfg["LLM_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=240) as response:
            payload = json.load(response)
        message = payload["choices"][0]["message"]
        calls = message.get("tool_calls") or []
        meta = {"request_attempts": 1, "http_status": 200, "usage": payload.get("usage"),
                "tool_name": None, "tool_returned": bool(calls)}
        if not calls or calls[0].get("function", {}).get("name") != MODEL_TOOL["name"]:
            return None, meta, "invalid_or_missing_tool_call"
        args = json.loads(calls[0]["function"]["arguments"])
        edits = args.get("edits")
        if not isinstance(edits, list) or not edits:
            return None, {**meta, "tool_name": MODEL_TOOL["name"]}, "empty_or_invalid_edits"
        return edits, {**meta, "tool_name": MODEL_TOOL["name"]}, None
    except urllib.error.HTTPError as exc:
        return None, {"request_attempts": 1, "http_status": exc.code, "usage": None,
                      "tool_name": None, "tool_returned": False}, "http_error"
    except Exception as exc:
        return None, {"request_attempts": 1, "http_status": None, "usage": None,
                      "tool_name": None, "tool_returned": False}, type(exc).__name__


def observations(task_id):
    record = read_json(FIX01 / "tasks" / task_id / "attempt.json")
    result = read_json(FIX01 / "tasks" / task_id / "result.json")
    if record.get("request_attempts") != 1 or result.get("candidate_available"):
        raise ValueError("FIX20-01 observation is not the frozen no-candidate record: " + task_id)
    text = record.get("sandbox_output") or ""
    return {"text": text[:3000], "sha256": hashlib.sha256(text.encode()).hexdigest(),
            "characters_used": min(3000, len(text)), "usage": record.get("usage")}


def prompt(task, units, observation):
    system = (
        "Complete the user's Office task on the actual files. Your only action is the required "
        "submit_artifact_patch tool. Return a concrete mutation for each requested owned output. "
        "Each mutation must be a Python function BODY (not a def statement) that mutates obj in place; "
        "source_dir and target are pathlib.Path objects. The runtime opens obj as python-docx Document, "
        "python-pptx Presentation, or openpyxl Workbook, saves it only if it changed, and independently "
        "checks Office readability. If there is an existing draft, obj starts from that exact draft; "
        "otherwise it starts from the declared base file in the read-only original input. Make a useful "
        "task-grounded change now, not an inspection script, plan, listing, or unchanged copy. Work only "
        "from the task instruction and supplied source observations; do not invent missing facts, add "
        "placeholders, or fake signatures. No network or external action."
    )
    user = (
        task["instruction"] + "\n\nOwned output units (exact target, base source, and goal):\n" +
        json.dumps(units, ensure_ascii=False) +
        "\n\nPrior FIX20-01 source-inspection output (bounded, inspection only; not a quality score):\n" +
        observation["text"] +
        "\n\nSubmit one executable edit per output target. For each target, write a function body that "
        "uses the loaded Office object to implement the user's requested change. Common patterns: "
        "DOCX: obj.paragraphs / obj.tables / obj.sections; PPTX: obj.slides and slide.shapes; "
        "XLSX: obj.worksheets or obj.active. You may import standard or installed Office libraries inside "
        "a mutation (for example `obj.add_paragraph(...)`, adding a shape to `obj.slides[0]`, or "
        "assigning `obj.active['A1']`). Do not return Python scripts or prose. A target not returned remains unchanged."
    )
    return [dict(role="system", content=system), dict(role="user", content=user)]


def normalize_edits(edits, units):
    allowed = {u["name"]: u for u in units}
    seen, valid, rejected = set(), [], []
    for row in edits:
        if not isinstance(row, dict):
            rejected.append("non_object_edit")
            continue
        target, mutation = row.get("target"), row.get("mutation")
        if target not in allowed or target in seen or not isinstance(mutation, str) or not mutation.strip():
            rejected.append(str(target)[:180])
            continue
        seen.add(target)
        valid.append({"target": target, "mutation": mutation})
    return valid, rejected, sorted(set(allowed) - seen)


def complete_snapshot(task_id, units, seed, candidate, saved):
    if not saved:
        return {}, sorted(u["name"] for u in units), []
    # Keep every authorized output in the candidate snapshot, even when only part changed.
    for unit in units:
        name = unit["name"]
        dest = candidate / name
        if dest.is_file():
            continue
        old = seed / name
        base = DATA / "task_files" / task_id / unit["base"] if unit.get("base") else None
        src = old if old.is_file() else base if base and base.is_file() else None
        if src:
            shutil.copyfile(src, dest)
    files = digest_files(candidate)
    missing = sorted({u["name"] for u in units} - files.keys())
    return files, missing, sorted(set(files) - {u["name"] for u in units})


def solve(task_id, cfg, manifest):
    target = OUT / "tasks" / task_id
    target.mkdir(parents=True, exist_ok=False)
    delivery = target / "delivery"
    delivery.mkdir()
    seed = CS04 / task_id / "delivery"
    before = digest_files(seed)
    units = manifest["contracts"][task_id]["units"]
    task = read_json(DATA / "tasks" / f"{task_id}.json")
    observation = observations(task_id)
    edits, attempt, failure = model_once(cfg, prompt(task, units, observation))
    saved, executor_receipt, rejected, missing_requested = [], None, [], [u["name"] for u in units]
    if edits is not None:
        valid, rejected, missing_requested = normalize_edits(edits, units)
        attempt.update(returned_targets=[e.get("target") for e in edits if isinstance(e, dict)],
                       valid_targets=[e["target"] for e in valid],
                       rejected_edit_targets=rejected, missing_edit_targets=missing_requested,
                       mutation_sha256={e["target"]: hashlib.sha256(e["mutation"].encode()).hexdigest()
                                        for e in valid},
                       observation_sha256=observation["sha256"],
                       observation_characters=observation["characters_used"])
        if valid:
            try:
                executor_receipt = executor.execute(CS02R, task_id, [next(u for u in units if u["name"] == e["target"])
                                            for e in valid], seed, delivery,
                                            json.dumps({"edits": valid}, ensure_ascii=False))
                saved = executor_receipt.get("saved", [])
                attempt["executor"] = executor_receipt
                if executor_receipt.get("rc") != 0:
                    failure = "executor_nonzero_exit"
            except Exception as exc:
                failure = "executor_error:" + type(exc).__name__
                attempt["executor_error"] = str(exc)[:1000]
        elif not failure:
            failure = "no_valid_target_edits"
    files, missing_files, rejected_snapshot = complete_snapshot(task_id, units, seed, delivery, saved)
    if saved:
        status = "submitted" if not missing_files else "submitted_partial_snapshot"
    elif failure:
        status = "model_call_failed" if edits is None else "executor_failed"
    else:
        status = "no_change"
    attempt.update(failure_category=failure, observation_sha256=observation["sha256"],
                   observation_characters=observation["characters_used"],
                   executor_saved=saved, changed_files=saved, missing_files=missing_files,
                   rejected_snapshot_names=rejected_snapshot)
    dump(target / "attempt.json", attempt)
    dump(target / "result.json", {"task_id": task_id, "status": status, "files": files,
          "candidate_available": bool(saved), "changed_files": saved,
          "missing_files": missing_files, "rejected_snapshot_names": rejected_snapshot,
          "seed_files": before, "failure_category": failure})
    print(task_id, status, len(saved), flush=True)
    return {"status": status, "usage": attempt.get("usage"), "calls": attempt.get("request_attempts", 0)}


def smoke():
    manifest = read_json(CS02R / "manifest.json")
    cases = {
        "docx_empty_multi": ("officeval_001", lambda u: "obj.add_paragraph('FIX20-02 offline smoke')"),
        "pptx_empty": ("officeval_044", "from pptx.util import Inches\nif obj.slides:\n    shape = obj.slides[0].shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1))\n    shape.text_frame.text = 'FIX20-02 offline smoke'"),
        "xlsx_empty": ("officeval_084", "obj.active['ZZ100'] = 'FIX20-02 offline smoke'"),
    }
    receipts = {}
    with tempfile.TemporaryDirectory(prefix="fix20-02-smoke-") as tmp:
        root = Path(tmp)
        for label, (task_id, mutation) in cases.items():
            current, candidate = root / (label + "-current"), root / (label + "-candidate")
            current.mkdir()
            candidate.mkdir()
            units = manifest["contracts"][task_id]["units"]
            if callable(mutation):
                edits = [{"target": u["name"], "mutation": mutation(u)} for u in units]
            else:
                edits = [{"target": units[0]["name"], "mutation": mutation}]
            result = executor.execute(CS02R, task_id, units, current, candidate,
                                      json.dumps({"edits": edits}, ensure_ascii=False))
            files = digest_files(candidate)
            expected = {e["target"] for e in edits}
            if set(result.get("saved", [])) != expected or set(files) != expected or result.get("rc") != 0:
                raise RuntimeError("offline smoke failed: " + label + ": " + json.dumps(result, ensure_ascii=False))
            receipts[label] = {"task_id": task_id, "units": len(units), "saved": result["saved"],
                               "sha256": files, "gate_executor_rc": result["rc"]}
    methods = [Path(__file__), PROTOCOL, PATCH_SDK, PATCH_TRANSPORT,
               REPO / "scripts/experiments/officeval_hg_mutate.py",
               REPO / "scripts/experiments/officeval_rg_mutate.py"]
    record = {"smoke": "passed", "completed_at": datetime.now(timezone.utc).isoformat(),
              "model_calls": 0, "grader_calls": 0, "method_sha256": {p.name: sha(p) for p in methods},
              "cases": receipts}
    if OUT.exists():
        if set(p.name for p in OUT.iterdir()) != {"smoke.json"}:
            raise FileExistsError("unexpected FIX20-02 output before generation")
    else:
        OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "smoke.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False))


def freeze(manifest, image):
    prior_usage, prior_hashes, input_hashes, seed_hashes, task_hashes = {}, {}, {}, {}, {}
    for task_id in manifest["tasks"]:
        rec = read_json(FIX01 / "tasks" / task_id / "attempt.json")
        res = read_json(FIX01 / "tasks" / task_id / "result.json")
        if res.get("status") != "no_change" or res.get("files") or rec.get("request_attempts") != 1:
            raise ValueError("FIX20-01 must remain the verified no-candidate parent: " + task_id)
        prior_usage[task_id] = rec.get("usage")
        prior_hashes[task_id] = {"attempt": sha(FIX01 / "tasks" / task_id / "attempt.json"),
                                 "result": sha(FIX01 / "tasks" / task_id / "result.json")}
        instruction = DATA / "tasks" / f"{task_id}.json"
        task_hashes[task_id] = sha(instruction)
        actual = digest_files(DATA / "task_files" / task_id)
        if actual != manifest["inputs"][task_id]:
            raise ValueError("CS-02r input hash mismatch: " + task_id)
        input_hashes[task_id] = actual
        seed = CS04 / task_id / "delivery"
        seed_hashes[task_id] = digest_files(seed)
        if seed_hashes[task_id] != read_json(CS04 / task_id / "result.json").get("files", {}):
            raise ValueError("CS-04 C starting hash mismatch: " + task_id)
    methods = [Path(__file__), PROTOCOL, PATCH_SDK, PATCH_TRANSPORT,
               REPO / "scripts/experiments/officeval_hg_mutate.py",
               REPO / "scripts/experiments/officeval_rg_mutate.py",
               REPO / "scripts/experiments/officeval_lab_suite.py"]
    return {"created_at": datetime.now(timezone.utc).isoformat(), "tasks": manifest["tasks"],
            "model": "deepseek-v4-pro", "image": image, "protocol_sha256": sha(PROTOCOL),
            "method_sha256": {p.name: sha(p) for p in methods},
            "cs02r_manifest_sha256": sha(CS02R / "manifest.json"),
            "input_sha256": input_hashes, "instruction_sha256": task_hashes,
            "starting_C_delivery_sha256": seed_hashes,
            "fix20_01_observation_sha256": prior_hashes,
            "fix20_01_usage": prior_usage, "new_requests_per_task": 1,
            "smoke_receipt_sha256": sha(OUT / "smoke.json"),
            "official_evaluation_used": False, "smoke_model_calls": 0, "smoke_grader_calls": 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-only", action="store_true")
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args()
    if args.smoke_only:
        smoke()
        return
    cfg = load_cfg()
    manifest = read_json(CS02R / "manifest.json")
    if len(manifest["tasks"]) != 20:
        raise ValueError("expected the frozen 20-task panel")
    if not (OUT / "smoke.json").is_file() or set(p.name for p in OUT.iterdir()) != {"smoke.json"}:
        raise ValueError("offline smoke receipt is required; output must contain only smoke.json")
    smoke_receipt = read_json(OUT / "smoke.json")
    if smoke_receipt.get("smoke") != "passed":
        raise ValueError("offline structured-edit smoke did not pass")
    for name, digest in smoke_receipt["method_sha256"].items():
        current = next((p for p in [Path(__file__), PROTOCOL, PATCH_SDK, PATCH_TRANSPORT,
                     REPO / "scripts/experiments/officeval_hg_mutate.py",
                     REPO / "scripts/experiments/officeval_rg_mutate.py"] if p.name == name), None)
        if current is None or sha(current) != digest:
            raise ValueError("offline smoke method changed: " + name)
    image = manifest["image"]
    docker = lab.docker("image", "inspect", "--format={{.Id}}", image)
    docker.check_returncode()
    image = docker.stdout.decode().strip()
    frozen = freeze(manifest, image)
    dump(OUT / "freeze.json", frozen)
    freeze_sha = sha(OUT / "freeze.json")
    dump(OUT / "manifest.json", {"experiment": "FIX20-02", "tasks": manifest["tasks"],
         "model": cfg["LLM_MODEL"], "requests_per_task": 1, "max_tokens": 12000,
         "thinking": "disabled", "executor": "officeval_hg_mutate.execute",
         "freeze_sha256": freeze_sha, "protocol_sha256": sha(PROTOCOL),
         "official_evaluation_used": False})
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        rows = list(pool.map(lambda task_id: solve(task_id, cfg, manifest), manifest["tasks"]))
    new_totals = {"requests": sum(x["calls"] for x in rows), "prompt_tokens": 0,
                  "completion_tokens": 0, "total_tokens": 0, "usage_missing_tasks": 0}
    for row in rows:
        usage = row["usage"] or {}
        if not usage:
            new_totals["usage_missing_tasks"] += 1
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            if isinstance(usage.get(key), (int, float)):
                new_totals[key] += usage[key]
    prior_totals = {"requests": 0, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
                    "usage_missing_tasks": 0}
    for usage in frozen["fix20_01_usage"].values():
        if usage:
            prior_totals["requests"] += 1
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                if isinstance(usage.get(key), (int, float)):
                    prior_totals[key] += usage[key]
        else:
            prior_totals["usage_missing_tasks"] += 1
    dump(OUT / "usage-totals.json", {"FIX20-01_observation": prior_totals,
                                     "FIX20-02_structured_edit": new_totals,
                                     "monetary_cost": "not available in provider usage"})
    dump(OUT / "execution-counts.json", {status: sum(x["status"] == status for x in rows)
         for status in sorted({x["status"] for x in rows})})


if __name__ == "__main__":
    main()
