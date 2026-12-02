"""One genuine model candidate attempt for each frozen FIX20 task."""

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import officeval_lab_suite as lab

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "outputs/ov-full-data"
CS02R = REPO / "outputs/officeval-cs02r-20261124"
CS04 = REPO / "outputs/officeval-cs04-20261125/runs/v3/partial/C"
OUT = REPO / "outputs/officeval-fix20-01-20261125"
PROTOCOL = REPO / "docs/evidence/DEMO2-FIX20-01-GENERATION-PROTOCOL.md"
MODEL_TOOL = dict(name="execute_python", description="Run an executable Python script in the office sandbox.",
                  parameters=dict(type="object", properties=dict(code=dict(type="string")), required=["code"]))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_cfg():
    cfg = {}
    for line in (REPO / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith(("LLM_BASE_URL=", "LLM_MODEL=", "LLM_API_KEY=")):
            key, value = line.split("=", 1)
            cfg[key] = value.strip().strip("\"'")
    if cfg.get("LLM_MODEL") != "deepseek-v4-pro" or not all(cfg.get(k) for k in
            ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")):
        raise ValueError("required model configuration unavailable")
    return cfg


def model_once(cfg, messages):
    body = json.dumps(dict(model=cfg["LLM_MODEL"], messages=messages, stream=False,
                           tools=[dict(type="function", function=MODEL_TOOL)],
                           tool_choice=dict(type="function", function={"name": "execute_python"}),
                           max_tokens=12000, thinking={"type": "disabled"})).encode()
    req = urllib.request.Request(cfg["LLM_BASE_URL"].rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + cfg["LLM_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=240) as response:
            obj = json.load(response)
        message = obj["choices"][0]["message"]
        calls = message.get("tool_calls") or []
        meta = {"request_attempts": 1, "http_status": 200, "usage": obj.get("usage"),
                "tool_name": None, "tool_returned": bool(calls)}
        if not calls or calls[0].get("function", {}).get("name") != "execute_python":
            return None, meta, "invalid_or_missing_tool_call"
        try:
            code = json.loads(calls[0]["function"]["arguments"])["code"]
        except (ValueError, KeyError, TypeError):
            return None, {**meta, "tool_name": calls[0].get("function", {}).get("name")}, "invalid_tool_arguments"
        if not isinstance(code, str) or not code.strip():
            return None, {**meta, "tool_name": "execute_python"}, "empty_tool_code"
        return code, {**meta, "tool_name": "execute_python"}, None
    except urllib.error.HTTPError as exc:
        return None, {"request_attempts": 1, "http_status": exc.code, "usage": None,
                      "tool_name": None, "tool_returned": False}, "http_error"
    except Exception as exc:
        return None, {"request_attempts": 1, "http_status": None, "usage": None,
                      "tool_name": None, "tool_returned": False}, type(exc).__name__


def safe_files(folder):
    result = []
    for entry in folder.iterdir():
        mode = entry.lstat().st_mode
        if not stat.S_ISREG(mode):
            raise ValueError("seed contains non-regular entry")
        result.append(entry)
    return result


def run_sandbox(task_id, task, image, code, seed, dest, allowed, initial):
    name = "ov-fix20-" + uuid.uuid4().hex
    input_dir = DATA / "task_files" / task_id
    args = ["run", "-d", "--name", name, "--network", "none", "--read-only", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--user=65534:65534", "--memory=1200m", "--cpus=1",
            "--pids-limit=96", "--ulimit", "fsize=134217728:134217728", "--log-driver=none",
            "--mount", f"type=bind,src={input_dir.resolve()},dst=/input,readonly",
            "--mount", f"type=bind,src={seed.resolve()},dst=/seed,readonly",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=256m,mode=1777", "--tmpfs",
            "/out:rw,nosuid,nodev,noexec,size=128m,mode=1777", "-e", "HOME=/tmp", "-e", "LANG=C.UTF-8",
            "-w", "/tmp", image, "sleep", "300"]
    lab.docker(*args).check_returncode()
    try:
        lab.docker("exec", name, "python3", "-I", "-c",
                   "from pathlib import Path; import shutil; [shutil.copyfile(p, Path('/out')/p.name) for p in Path('/seed').iterdir() if p.is_file()]").check_returncode()
        clean = re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$", "", code).strip()
        proc = lab.docker("exec", "-i", name, "bash", "-c",
                          "timeout -k 2 80 python3 - 2>&1 | head -c 10000; exit ${PIPESTATUS[0]}",
                          data=clean.encode())
        output = proc.stdout.decode(errors="replace")[-10000:]
        lab.docker("pause", name).check_returncode()
        inspect = lab.docker("inspect", "--format={{.State.Pid}}", name)
        inspect.check_returncode()
        mount = Path("/proc") / str(int(inspect.stdout.strip())) / "root/out"
        snapshot = {}
        rejected = []
        for member in mount.iterdir():
            if not stat.S_ISREG(member.lstat().st_mode):
                continue
            if not re.fullmatch(r"[^<>:/\\|?*\x00-\x1f]{1,180}", member.name):
                continue
            if member.suffix.lower() not in {".docx", ".xlsx", ".xlsm", ".pdf", ".pptx", ".csv", ".txt"}:
                continue
            if member.name not in allowed:
                rejected.append(member.name)
                continue
            payload = member.read_bytes()
            digest = hashlib.sha256(payload).hexdigest()
            snapshot[member.name] = (payload, digest)
        changed = sorted(name for name, (_, digest) in snapshot.items() if digest != initial.get(name))
        deleted = sorted(set(initial) - set(snapshot))
        if changed or deleted:
            for name, (payload, _) in snapshot.items():
                (dest / name).write_bytes(payload)
        files = {name: digest for name, (_, digest) in snapshot.items()} if changed or deleted else {}
        return proc.returncode, output, files, changed, deleted, rejected
    finally:
        lab.docker("rm", "-f", name)


def solve(task_id, cfg, image):
    target = OUT / "tasks" / task_id
    target.mkdir(parents=True, exist_ok=False)
    delivery = target / "delivery"
    delivery.mkdir()
    seed = target / "seed"
    seed.mkdir()
    seed_source = CS04 / task_id / "delivery"
    initial = {}
    for src in safe_files(seed_source):
        digest = sha(src)
        shutil.copyfile(src, seed / src.name)
        initial[src.name] = digest
    task = json.loads((DATA / "tasks" / f"{task_id}.json").read_text(encoding="utf-8"))
    allowed = {u["name"] for u in json.loads((CS02R / "manifest.json").read_text(encoding="utf-8"))
               ["contracts"][task_id]["units"]}
    targets = sorted(allowed)
    task_files = [entry["dest"] for entry in task.get("origin_files", [])]
    messages = [dict(role="system", content=lab.SYSTEM),
                dict(role="user", content=task["instruction"] + "\nFiles: " +
                     json.dumps(task_files, ensure_ascii=False) +
                     "\nMake one best-effort delivery now. Revise the supplied draft files in /out if present; "
                     "otherwise create the requested deliverables there. Preserve existing useful content. "
                     "Authorized output filenames: " + json.dumps(targets, ensure_ascii=False) + ". "
                     "Do not return a plan or copy an unchanged source. Use only the actual task inputs.")]
    code, attempt, failure = model_once(cfg, messages)
    if code is not None:
        try:
            rc, output, files, changed, deleted, rejected = run_sandbox(task_id, task, image, code, seed, delivery,
                                                                         allowed, initial)
            attempt.update(sandbox_exit_code=rc, sandbox_output=output, rejected_output_names=rejected,
                           changed_files=changed, deleted_files=deleted)
            status = "submitted" if changed or deleted else "no_change"
            if rc != 0:
                failure = "sandbox_nonzero_exit"
                status = "sandbox_failed" if not (changed or deleted) else "submitted_after_sandbox_error"
        except Exception as exc:
            files = {}
            rc = None
            failure = "sandbox_error:" + type(exc).__name__
            attempt.update(sandbox_exit_code=rc, sandbox_output=str(exc)[:1000])
            status = "sandbox_error"
    else:
        files = {}
        status = "model_call_failed"
    file_rows = [{"name": n, "sha256": digest} for n, digest in sorted(files.items())]
    dump(target / "attempt.json", {**attempt, "failure_category": failure})
    dump(target / "result.json", {"task_id": task_id, "status": status,
                                   "files": {row["name"]: row["sha256"] for row in file_rows},
                                   "changed_files": attempt.get("changed_files", []),
                                   "deleted_files": attempt.get("deleted_files", []),
                                   "candidate_available": bool(attempt.get("changed_files") or attempt.get("deleted_files")),
                                   "failure_category": failure})
    shutil.rmtree(seed)
    print(task_id, status, len(file_rows), flush=True)
    return status


def freeze(image, tasks):
    mpath = CS02R / "manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    if manifest["tasks"] != tasks or len(tasks) != 20:
        raise ValueError("CS-02r task list mismatch")
    inputs, instructions, seeds = {}, {}, {}
    for task_id in tasks:
        actual = {p.name: sha(p) for p in sorted((DATA / "task_files" / task_id).iterdir()) if p.is_file()}
        if actual != manifest["inputs"][task_id]:
            raise ValueError("frozen input hash mismatch: " + task_id)
        inputs[task_id] = actual
        instructions[task_id] = sha(DATA / "tasks" / f"{task_id}.json")
        seeds[task_id] = {p.name: sha(p) for p in safe_files(CS04 / task_id / "delivery")}
        c_result = json.loads((CS04 / task_id / "result.json").read_text(encoding="utf-8"))
        if seeds[task_id] != c_result.get("files", {}):
            raise ValueError("C parent artifact hash mismatch: " + task_id)
    return {"protocol_sha256": sha(PROTOCOL), "runner_sha256": sha(Path(__file__)),
            "cs02r_manifest_sha256": sha(mpath), "image": image, "tasks": tasks,
            "instruction_sha256": instructions, "input_sha256": inputs,
            "cs04_c_delivery_sha256": seeds,
            "cs04_c_result_sha256": {task_id: sha(CS04 / task_id / "result.json") for task_id in tasks},
            "api_attempts_per_task": 1, "evaluation_used_for_generation": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--concurrency", type=int, default=2)
    args = parser.parse_args()
    cfg = load_cfg()
    cs04_manifest = json.loads((REPO / "outputs/officeval-cs04-20261125/runs/v3/manifest.json").read_text())
    tasks = cs04_manifest["tasks"]
    if tasks != json.loads((CS02R / "manifest.json").read_text())["tasks"]:
        raise ValueError("task manifest divergence")
    image = lab.docker("image", "inspect", "--format={{.Id}}", "officeval-lab:noble-v1")
    image.check_returncode()
    image = image.stdout.decode().strip()
    if OUT.exists():
        raise FileExistsError("FIX20-01 output already exists; refusing to overwrite")
    frozen = freeze(image, tasks)
    OUT.mkdir(parents=True, exist_ok=False)
    dump(OUT / "freeze.json", frozen)
    frozen_sha = sha(OUT / "freeze.json")
    dump(OUT / "manifest.json", {"experiment": "FIX20-01", "model": cfg["LLM_MODEL"],
         "tasks": tasks, "api_attempts_per_task": 1, "freeze_sha256": frozen_sha,
         "protocol": PROTOCOL.relative_to(REPO).as_posix(), "evaluation_used_for_generation": False})
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        statuses = list(pool.map(lambda task_id: solve(task_id, cfg, image), tasks))
    dump(OUT / "execution-counts.json", {status: statuses.count(status) for status in sorted(set(statuses))})


if __name__ == "__main__":
    main()
