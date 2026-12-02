"""Paired FIX20 C-history and D-handoff structured writer opportunities."""
import argparse
import concurrent.futures
import hashlib
import json
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import officeval_hg_mutate as executor

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "outputs/ov-full-data"
CS02R = REPO / "outputs/officeval-cs02r-20261124"
CS04 = REPO / "outputs/officeval-cs04-20261125/runs/v3/partial/C"
FIX01 = REPO / "outputs/officeval-fix20-01-20261125"
OUT = REPO / "outputs/officeval-fix20-03-20261125"
PROTOCOL = REPO / "docs/evidence/DEMO2-FIX20-03-GENERATION-PROTOCOL.md"
PATCH_SDK = REPO / "scripts/experiments/officeval_patch_sdk.py"
PATCH_TRANSPORT = REPO / "scripts/experiments/officeval_patch_transport.py"
TOOL = {"name": "submit_artifact_patch", "description": "Submit concrete executable changes to the owned Office files, one mutation per target.", "parameters": {"type": "object", "properties": {"edits": {"type": "array", "items": {"type": "object", "properties": {"target": {"type": "string"}, "mutation": {"type": "string", "description": "Python function body for mutate(obj, source_dir, target); modify obj with an actual requested change."}}, "required": ["target", "mutation"]}}}, "required": ["edits"]}}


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


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def config():
    cfg = {}
    for line in (REPO / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith(("LLM_BASE_URL=", "LLM_MODEL=", "LLM_API_KEY=")):
            k, v = line.split("=", 1)
            cfg[k] = v.strip().strip("\"'")
    if cfg.get("LLM_MODEL") != "deepseek-v4-pro" or not all(cfg.get(k) for k in ("LLM_BASE_URL", "LLM_API_KEY")):
        raise ValueError("required deepseek-v4-pro config unavailable")
    return cfg


def call_once(cfg, messages):
    body = json.dumps(dict(model=cfg["LLM_MODEL"], messages=messages, stream=False,
        tools=[dict(type="function", function=TOOL)],
        tool_choice=dict(type="function", function={"name": TOOL["name"]}),
        max_tokens=12000, thinking={"type": "disabled"})).encode()
    req = urllib.request.Request(cfg["LLM_BASE_URL"].rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + cfg["LLM_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=240) as response:
            raw = response.read()
        try:
            payload = json.loads(raw)
        except Exception:
            return None, {"request_attempts": 1, "http_status": 200, "usage": None,
                          "tool_returned": False, "tool_name": None}, "response_json_error"
        msg = payload["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        meta = {"request_attempts": 1, "http_status": 200, "usage": payload.get("usage"),
                "tool_returned": bool(calls), "tool_name": None}
        if not calls or calls[0].get("function", {}).get("name") != TOOL["name"]:
            return None, meta, "invalid_or_missing_tool_call"
        try:
            args = json.loads(calls[0]["function"]["arguments"])
        except Exception:
            return None, {**meta, "tool_name": TOOL["name"]}, "tool_arguments_json_error"
        if not isinstance(args.get("edits"), list) or not args["edits"]:
            return None, {**meta, "tool_name": TOOL["name"]}, "empty_or_invalid_edits"
        return args["edits"], {**meta, "tool_name": TOOL["name"]}, None
    except urllib.error.HTTPError as exc:
        usage = None
        try:
            usage = json.loads(exc.read()).get("usage")
        except Exception:
            pass
        return None, {"request_attempts": 1, "http_status": exc.code, "usage": usage,
                      "tool_returned": False, "tool_name": None}, "http_error"
    except Exception as exc:
        return None, {"request_attempts": 1, "http_status": None, "usage": None,
                      "tool_returned": False, "tool_name": None}, type(exc).__name__


def prepare(manifest):
    packet_dir = OUT / "packets"
    if packet_dir.exists():
        expected = {f"{task_id}.json" for task_id in manifest["tasks"]}
        if {p.name for p in packet_dir.iterdir()} != expected:
            raise ValueError("prepared packet set is incomplete or has unexpected files")
        packets = {}
        for task_id in manifest["tasks"]:
            path = packet_dir / f"{task_id}.json"
            packet = read(path)
            claimed = packet.pop("packet_sha256")
            actual = hashlib.sha256(json.dumps(packet, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
            packet["packet_sha256"] = claimed
            if claimed != actual or packet["task_id"] != task_id:
                raise ValueError("prepared packet integrity error: " + task_id)
            seed = digest_files(CS04 / task_id / "delivery")
            observation = read(FIX01 / "tasks" / task_id / "attempt.json").get("sandbox_output", "")[:3000]
            task = read(DATA / "tasks" / f"{task_id}.json")
            if (packet["starting_C_files"] != seed or packet["fix20_01_observation"] != observation
                    or packet["input_files"] != manifest["inputs"][task_id]
                    or packet["units"] != manifest["contracts"][task_id]["units"]
                    or packet["instruction"] != task["instruction"]):
                raise ValueError("prepared packet no longer matches frozen seed/observation: " + task_id)
            packets[task_id] = {"packet": packet, "packet_file_sha256": sha(path)}
        return packets
    packet_dir.mkdir(parents=True, exist_ok=False)
    packets = {}
    for task_id in manifest["tasks"]:
        task = read(DATA / "tasks" / f"{task_id}.json")
        units = manifest["contracts"][task_id]["units"]
        seed = CS04 / task_id / "delivery"
        seed_hashes = digest_files(seed)
        if seed_hashes != read(CS04 / task_id / "result.json").get("files", {}):
            raise ValueError("C seed hash mismatch: " + task_id)
        prior = read(FIX01 / "tasks" / task_id / "attempt.json")
        prior_result = read(FIX01 / "tasks" / task_id / "result.json")
        if prior.get("request_attempts") != 1 or prior_result.get("candidate_available"):
            raise ValueError("FIX20-01 observation does not match frozen no-candidate state: " + task_id)
        observation = (prior.get("sandbox_output") or "")[:3000]
        inputs = DATA / "task_files" / task_id
        if digest_files(inputs) != manifest["inputs"][task_id]:
            raise ValueError("input hash mismatch: " + task_id)
        with tempfile.TemporaryDirectory(prefix="fix20-03-observe-") as temp:
            facts = executor.describe(inputs, seed)
        record = {"task_id": task_id, "instruction": task["instruction"], "units": units,
            "starting_C_files": seed_hashes, "input_files": manifest["inputs"][task_id],
            "fix20_01_observation": observation,
            "fix20_01_observation_sha256": hashlib.sha256(observation.encode()).hexdigest(),
            "fix20_01_attempt_sha256": sha(FIX01 / "tasks" / task_id / "attempt.json"),
            "fix20_01_result_sha256": sha(FIX01 / "tasks" / task_id / "result.json"),
            "bounded_pre_edit_observation": facts,
            "protected_item_rule": "Preserve all observable pre-edit content and structure except explicitly requested edits; targets listed in units are intended edits, not protected from the requested change.",
            "official_evaluation_used": False}
        record["packet_sha256"] = hashlib.sha256(json.dumps(record, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        dump(packet_dir / f"{task_id}.json", record)
        packets[task_id] = {"packet": record, "packet_file_sha256": sha(packet_dir / f"{task_id}.json")}
    return packets


def system_prompt():
    return ("Complete the user's Office task on the actual files. Your only action is the required "
        "submit_artifact_patch tool. Return one concrete mutation per requested owned output. Each "
        "mutation must be a Python function BODY that mutates obj in place; source_dir and target are "
        "pathlib.Path. The runtime opens obj as python-docx Document, python-pptx Presentation, or "
        "openpyxl Workbook and saves only if changed; an existing C draft is used when present, otherwise "
        "the declared base file is opened from read-only input. Make a useful task-grounded requested edit, "
        "not an inspection script, plan, listing, or unchanged copy. Follow the public preservation notes. "
        "Do not invent missing facts, placeholders, signatures, or use network/external actions.")


def messages(packet, arm):
    evidence = json.dumps({"bounded FIX20-01 source observation": packet["fix20_01_observation"],
        "hash": packet["fix20_01_observation_sha256"],
        "deterministic pre-edit facts": packet["bounded_pre_edit_observation"]}, ensure_ascii=False)
    prelude = "Use the frozen prior source observation and public requirements as bounded context only; do not infer scores or quality from inspection."
    task_body = ("PUBLIC REQUIREMENT PACKET (identical content for C and D):\n" +
        json.dumps({k: packet[k] for k in ("instruction", "units", "starting_C_files", "input_files", "protected_item_rule")}, ensure_ascii=False) +
        "\n\nSubmit one executable edit for every output target. Use actual requested changes; do not return prose/scripts. A target not returned remains unchanged.")
    receipt = "[Reconstructed placement, not original assistant wording; FIX20-01 bounded inspection receipt, inspection only and no quality signal] " + evidence
    if arm == "C":
        # The content is a reconstructed receipt; only its message position differs from D.
        history = [{"role": "user", "content": prelude}, {"role": "assistant", "content": receipt}]
    else:
        history = [{"role": "user", "content": prelude}, {"role": "user", "content": receipt}]
    return [{"role": "system", "content": system_prompt()}, *history, {"role": "user", "content": task_body}]


def normalize(edits, units):
    allowed = {u["name"] for u in units}; seen = set(); valid = []; rejected = []
    for row in edits:
        if not isinstance(row, dict):
            rejected.append("non_object_edit"); continue
        target, mutation = row.get("target"), row.get("mutation")
        if target not in allowed or target in seen or not isinstance(mutation, str) or not mutation.strip():
            rejected.append(str(target)[:180]); continue
        seen.add(target); valid.append({"target": target, "mutation": mutation})
    return valid, rejected, sorted(allowed-seen)


def solve(task_id, arm, cfg, manifest, packet, order):
    root = OUT / arm / "tasks" / task_id
    root.mkdir(parents=True, exist_ok=False)
    delivery = root / "delivery"; delivery.mkdir()
    seed = CS04 / task_id / "delivery"; seed_hashes = digest_files(seed)
    units = manifest["contracts"][task_id]["units"]
    edits, attempt, failure = call_once(cfg, messages(packet, arm))
    saved = []; executor_receipt = None; rejected = []; missing_targets = [u["name"] for u in units]
    attempt.update(task_id=task_id, arm=arm, order=order,
                  packet_sha256=packet["packet_sha256"],
                  request_messages_sha256=hashlib.sha256(json.dumps(messages(packet, arm), ensure_ascii=False).encode()).hexdigest())
    if edits is not None:
        valid, rejected, missing_targets = normalize(edits, units)
        attempt.update(returned_targets=[e.get("target") for e in edits if isinstance(e, dict)],
            valid_targets=[e["target"] for e in valid], rejected_edit_targets=rejected,
            missing_edit_targets=missing_targets,
            mutation_sha256={e["target"]: hashlib.sha256(e["mutation"].encode()).hexdigest() for e in valid})
        if valid:
            try:
                executor_receipt = executor.execute(CS02R, task_id, [next(u for u in units if u["name"] == e["target"]) for e in valid], seed, delivery, json.dumps({"edits": valid}, ensure_ascii=False))
                saved = executor_receipt.get("saved", []); attempt["executor"] = executor_receipt
                if executor_receipt.get("rc") != 0: failure = "executor_nonzero_exit"
            except Exception as exc:
                failure = "executor_error:" + type(exc).__name__; attempt["executor_error"] = str(exc)[:1000]
        elif not failure: failure = "no_valid_target_edits"
    if saved:
        for unit in units:
            name = unit["name"]
            dest = delivery / name
            if dest.is_file(): continue
            old = seed / name
            base = DATA / "task_files" / task_id / unit["base"] if unit.get("base") else None
            src = old if old.is_file() else base if base and base.is_file() else None
            if src: shutil.copyfile(src, dest)
        files = digest_files(delivery); missing = sorted({u["name"] for u in units} - files.keys())
        extra = sorted(set(files) - {u["name"] for u in units})
        status = "submitted" if not missing else "submitted_partial_snapshot"
    else:
        files = {}; missing = sorted(u["name"] for u in units); extra = []
        status = "model_call_failed" if edits is None else ("executor_failed" if failure else "no_change")
    attempt.update(failure_category=failure, executor_saved=saved, changed_files=saved,
        missing_files=missing, rejected_snapshot_names=extra, seed_files=seed_hashes)
    dump(root / "attempt.json", attempt)
    dump(root / "result.json", {"task_id": task_id, "arm": arm, "status": status, "files": files,
        "candidate_available": bool(saved), "changed_files": saved, "missing_files": missing,
        "rejected_snapshot_names": extra, "seed_files": seed_hashes, "failure_category": failure,
        "packet_sha256": packet["packet_sha256"], "official_evaluation_used": False})
    print(task_id, arm, status, len(saved), flush=True)
    return {"task_id": task_id, "arm": arm, "status": status, "usage": attempt.get("usage"),
            "calls": attempt.get("request_attempts", 0), "failure": failure}


def smoke():
    manifest = read(CS02R / "manifest.json")
    cases = {"docx": ("officeval_001", "obj.add_paragraph('FIX20-03 offline smoke')"),
        "pptx": ("officeval_044", "from pptx.util import Inches\nif obj.slides:\n    s=obj.slides[0].shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1))\n    s.text_frame.text='FIX20-03 offline smoke'"),
        "xlsx": ("officeval_084", "obj.active['ZZ100']='FIX20-03 offline smoke'")}
    out = {}
    with tempfile.TemporaryDirectory(prefix="fix20-03-smoke-") as temp:
        for label, (task_id, code) in cases.items():
            units = manifest["contracts"][task_id]["units"][:1]
            current, candidate = Path(temp) / (label+"-current"), Path(temp) / (label+"-candidate")
            current.mkdir(); candidate.mkdir()
            receipt = executor.execute(CS02R, task_id, units, current, candidate,
                json.dumps({"edits": [{"target": units[0]["name"], "mutation": code}]}))
            hashes = digest_files(candidate)
            if receipt.get("rc") != 0 or receipt.get("saved") != [units[0]["name"]] or set(hashes) != {units[0]["name"]}:
                raise RuntimeError("offline smoke failed: " + label + ": " + json.dumps(receipt, ensure_ascii=False))
            out[label] = {"task_id": task_id, "saved": receipt["saved"], "sha256": hashes, "rc": receipt["rc"]}
    methods = [Path(__file__), PROTOCOL, PATCH_SDK, PATCH_TRANSPORT,
        REPO / "scripts/experiments/officeval_hg_mutate.py", REPO / "scripts/experiments/officeval_rg_mutate.py"]
    if OUT.exists():
        if not set(p.name for p in OUT.iterdir()) <= {"smoke.json", "packets"}: raise FileExistsError("unexpected pre-generation output")
    else: OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "smoke.json").write_text(json.dumps({"smoke": "passed", "model_calls": 0, "grader_calls": 0,
        "completed_at": datetime.now(timezone.utc).isoformat(), "method_sha256": {p.name: sha(p) for p in methods}, "cases": out}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def freeze(manifest, packets, image):
    tasks = manifest["tasks"]
    return {"created_at": datetime.now(timezone.utc).isoformat(), "tasks": tasks, "model": "deepseek-v4-pro",
        "requests_per_task_arm": 1, "arms": ["C", "D"], "counterbalance": "manifest even index C then D; odd index D then C",
        "max_concurrent_task_pairs": 1, "max_inflight_calls": 2, "image": image,
        "protocol_sha256": sha(PROTOCOL), "method_sha256": {p.name: sha(p) for p in [Path(__file__), PATCH_SDK, PATCH_TRANSPORT, REPO / "scripts/experiments/officeval_hg_mutate.py", REPO / "scripts/experiments/officeval_rg_mutate.py"]},
        "cs02r_manifest_sha256": sha(CS02R / "manifest.json"), "packets": {k: v["packet_file_sha256"] for k,v in packets.items()},
        "fix20_01_observations": {k: {"attempt": v["packet"]["fix20_01_attempt_sha256"], "result": v["packet"]["fix20_01_result_sha256"], "observation": v["packet"]["fix20_01_observation_sha256"]} for k,v in packets.items()},
        "starting_C_delivery_sha256": {k: v["packet"]["starting_C_files"] for k,v in packets.items()},
        "smoke_sha256": sha(OUT / "smoke.json"), "official_evaluation_used": False, "grader_calls": 0}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--smoke-only", action="store_true"); parser.add_argument("--concurrency", type=int, default=1)
    args = parser.parse_args()
    if args.smoke_only: smoke(); return
    if args.concurrency != 1: raise ValueError("protocol freezes one task pair at a time")
    cfg = config(); manifest = read(CS02R / "manifest.json")
    if len(manifest["tasks"]) != 20: raise ValueError("expected fixed 20-task panel")
    if not (OUT / "smoke.json").is_file() or not set(p.name for p in OUT.iterdir()) <= {"smoke.json", "packets"}: raise ValueError("require clean preflight output root")
    packets = prepare(manifest)
    image = manifest["image"]
    docker = subprocess.run(["wsl.exe", "-d", "OfficeVal-Ubuntu-24.04", "-u", "root", "--", "docker", "image", "inspect", "--format={{.Id}}", image], capture_output=True, timeout=60)
    docker.check_returncode(); image = docker.stdout.decode().strip()
    frozen = freeze(manifest, packets, image); dump(OUT / "freeze.json", frozen)
    dump(OUT / "manifest.json", {"experiment": "FIX20-03", "tasks": manifest["tasks"], "arms": ["C", "D"],
        "model": cfg["LLM_MODEL"], "requests_per_task_arm": 1, "max_tokens": 12000, "thinking": "disabled",
        "executor": "officeval_hg_mutate.execute", "freeze_sha256": sha(OUT / "freeze.json"),
        "protocol_sha256": sha(PROTOCOL), "official_evaluation_used": False})
    ledger = OUT / "request-ledger.jsonl"
    if ledger.exists(): raise FileExistsError(ledger)
    # Each pair is serialized and written to the append-only ledger before and after each no-retry request.
    def pair(index_task):
        index, task_id = index_task
        order = ["C", "D"] if index % 2 == 0 else ["D", "C"]
        rows = []
        for arm in order:
            with ledger.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"event":"request_start", "task_id":task_id, "arm":arm, "order":order, "time":datetime.now(timezone.utc).isoformat()}, ensure_ascii=False)+"\n")
            row = solve(task_id, arm, cfg, manifest, packets[task_id]["packet"], order)
            rows.append(row)
            with ledger.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"event":"request_done", **row, "time":datetime.now(timezone.utc).isoformat()}, ensure_ascii=False)+"\n")
        return rows
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        pairs = list(pool.map(pair, enumerate(manifest["tasks"])))
    rows = [r for pair_rows in pairs for r in pair_rows]
    totals = {"requests": sum(r["calls"] for r in rows), "prompt_tokens":0, "completion_tokens":0, "total_tokens":0, "usage_missing_calls":0}
    for r in rows:
        u = r["usage"] or {}
        if not u: totals["usage_missing_calls"] += 1
        for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
            if isinstance(u.get(k), (int,float)): totals[k] += u[k]
    dump(OUT / "usage-totals.json", totals)
    dump(OUT / "execution-counts.json", {arm: {status: sum(r["arm"]==arm and r["status"]==status for r in rows) for status in sorted({x["status"] for x in rows if x["arm"]==arm})} for arm in ("C","D")})


if __name__ == "__main__": main()
