"""Full OfficeVal single-writer baseline. Run with Linux Python and a local Docker daemon."""

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import stat
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path, PurePosixPath

SYSTEM = """Complete the user's office task on the actual files. Use Python scripts in an isolated
Linux sandbox. /input contains originals (read only); /out is for final deliverables only.
Use /tmp for intermediate data, including your LibreOffice profile. Available: python-docx,
openpyxl, python-pptx, lxml, PIL, reportlab, poppler and LibreOffice. No network.
Return only a Python script, without markdown. Never request user credentials."""
STAGES = [
    "Inspect the real inputs now. Print compact source facts needed to solve this exact task. Do not deliver yet.",
    "Use the inspection results to create the requested files under /out. Be careful about preservation and completeness.",
    "Check your actual deliverables against the request. Use Python to verify and, if needed, fix them. Leave only final files in /out.",
]


def dump(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def model_call(cfg, messages):
    fn = dict(name="execute_python", description="Run an executable Python script in the office sandbox.",
              parameters=dict(type="object", properties=dict(code=dict(type="string")), required=["code"]))
    body = json.dumps(dict(model=cfg["LLM_MODEL"], messages=messages, stream=False,
                           tools=[dict(type="function", function=fn)],
                           tool_choice=dict(type="function", function={"name": fn["name"]}),
                           max_tokens=12000, thinking={"type": "disabled"})).encode()
    req = urllib.request.Request(cfg["LLM_BASE_URL"].rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + cfg["LLM_API_KEY"]})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=240) as resp:
                obj = json.load(resp)
            msg = obj["choices"][0]["message"]
            calls = msg.get("tool_calls") or []
            if calls and calls[0]["function"]["name"] == fn["name"]:
                try:
                    code = json.loads(calls[0]["function"]["arguments"])["code"]
                    if isinstance(code, str):
                        return code, obj.get("usage")
                except (ValueError, KeyError, TypeError):
                    pass
            return "raise ValueError('Model failed to emit a valid execute_python call')", obj.get("usage")
        except urllib.error.HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (OSError, ValueError):
            if attempt == 2:
                raise
        time.sleep(5 * (attempt + 1))


def docker(*args, data=None, timeout=110):
    return subprocess.run(["docker", *args], input=data, capture_output=True, timeout=timeout)


def collect(name, dest):
    docker("pause", name).check_returncode()
    result = docker("inspect", "--format={{.State.Pid}}", name)
    result.check_returncode()
    files = {}
    # docker cp does not see the live tmpfs. Read the paused process's mount
    # namespace via procfs; never follow symlinks supplied by a task.
    mount = Path("/proc") / str(int(result.stdout.strip())) / "root/out"
    for member in mount.iterdir():
            if not stat.S_ISREG(member.lstat().st_mode):
                continue
            p = PurePosixPath(member.name)
            if len(p.parts) != 1 or p.is_absolute() or not re.fullmatch(r"[^<>:/\\|?*\x00-\x1f]{1,180}", p.name):
                continue
            if p.name.rstrip(" .") != p.name or p.name.split(".")[0].upper() in (
                    {"CON","PRN","AUX","NUL"} | {f"{k}{i}" for k in ("LPT","COM") for i in range(10)}):
                continue
            if p.suffix.lower() not in {".docx", ".xlsx", ".xlsm", ".pdf", ".pptx"}:
                continue
            payload = member.read_bytes()
            with (dest / p.name).open("xb") as f:
                f.write(payload)
            files[p.name] = hashlib.sha256(payload).hexdigest()
    return files


def solve(dataset, root, key, cfg, image, baseline=None, retain_context=False):
    path = root / key
    path.mkdir()
    dest = path / "delivery"
    dest.mkdir()
    name = "ov-lab-" + uuid.uuid4().hex
    try:
        if baseline:
            ref = baseline / key
            base = json.loads((ref / "result.json").read_text())
            if base["status"] == "infrastructure_error":
                raise RuntimeError("paired prefix unavailable")
            if (ref / "draft-hashes.json").exists() and len(list(ref.glob("step-*.json"))) <= 4:
                # No stall by the third call: this branch is the identical trajectory.
                for filename, digest in base["files"].items():
                    src = ref / "delivery" / filename
                    if hashlib.sha256(src.read_bytes()).hexdigest() != digest:
                        raise ValueError("baseline file changed")
                    shutil.copyfile(src, dest / filename)
                dump(path / "result.json", dict(**base, route="identical_self_review"))
                return base["status"]
        task = json.loads((dataset / "tasks" / (key + ".json")).read_text())
        inputs = dataset / "task_files" / key
        docker("run", "-d", "--name", name, "--network", "none", "--read-only", "--cap-drop=ALL",
               "--security-opt=no-new-privileges", "--user=65534:65534", "--memory=1200m",
               "--cpus=1", "--pids-limit=96", "--ulimit", "fsize=134217728:134217728",
               "--log-driver=none", "--mount", f"type=bind,src={inputs.resolve()},dst=/input,readonly",
               "--tmpfs", "/tmp:rw,nosuid,nodev,size=256m,mode=1777",
               "--tmpfs", "/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
               "-e", "HOME=/tmp", "-e", "LANG=C.UTF-8", "-w", "/tmp", image, "sleep", "2400").check_returncode()
        history = [dict(role="system", content=SYSTEM),
                   dict(role="user", content=task["instruction"] + "\nFiles: " +
                        json.dumps([f["dest"] for f in task["origin_files"]], ensure_ascii=False))]
        reviewing = False
        inspector = []
        for i in range(11):
            step = STAGES[2] if reviewing else STAGES[0] if not i else (
                f"Authoring round {i}/9. " + STAGES[1] +
                " Execute actual file creation, not a plan. Only files in /out count. "
                "If some detail is uncertain, make the best usable first delivery rather than only inspecting.")
            if baseline and i == 3:
                controller = history.copy()
                history = [dict(role="system", content=SYSTEM + " You are the delegated document author. "
                    "The inspector is finished. Your first action MUST write a best-effort usable deliverable in /out. "
                    "Do not spend this first action on more printed inspection. Use in-code reads and computation as needed."),
                    *(history[1:] if retain_context else history[1:2]),
                    dict(role="user", content="Inspector handoff, from the actual sandbox:\n"+"\n".join(inspector))]
            if baseline and i > 3 and reviewing:
                history = controller + [dict(role="user", content="The delegated author has left files in /out. "
                    "Verify those files directly against the original instructions, and correct any grounded error.")]
            history.append(dict(role="user", content=step))
            if baseline and i < 3:
                src_step = json.loads((ref / f"step-{i+1}.json").read_text())
                answer, usage = src_step["code"], None
            else:
                answer, usage = model_call(cfg, history)
            code = re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$", "", answer).strip()
            result = docker("exec", "-i", name, "bash", "-c",
                            "timeout -k 2 80 python3 - 2>&1 | head -c 10000; exit ${PIPESTATUS[0]}",
                            data=code.encode())
            output = result.stdout.decode(errors="replace")[-10000:]
            if baseline and i < 3:
                if result.returncode != src_step["rc"]:
                    raise RuntimeError("prefix replay changed exit status")
                inspector.append(output[:3200])
            dump(path / f"step-{i+1}.json", dict(code=code, usage=usage, rc=result.returncode, output=output))
            call_id = f"call_{i}"
            history += [dict(role="assistant", content=None, tool_calls=[dict(id=call_id,type="function",
                         function=dict(name="execute_python", arguments=json.dumps(dict(code=code))))]),
                        dict(role="tool", tool_call_id=call_id, content=f"Sandbox exit={result.returncode}; output:\n{output}")]
            if reviewing or i == 10:
                break
            listing = docker("exec",name,"find","/out","-maxdepth","1","-type","f","-printf","%f\n")
            listing.check_returncode()
            if any(n.lower().endswith((b".pdf",b".xlsx",b".docx",b".pptx",b".xlsm")) for n in listing.stdout.splitlines()):
                if baseline and i < 3:
                    raise RuntimeError("prefix replay diverged before handoff")
                draft = path / "draft"
                draft.mkdir()
                draft_hashes = collect(name, draft)
                docker("unpause", name).check_returncode()
                dump(path / "draft-hashes.json", draft_hashes)
                reviewing = True
        files = collect(name, dest)
        status = "submitted" if files else "no_submission"
        dump(path / "result.json", dict(status=status, files=files, route="retained_context" if retain_context else
                                         "delegated_after_stall" if baseline else "self"))
    except Exception as exc:
        status = "infrastructure_error"
        dump(path / "result.json", dict(status=status, error=type(exc).__name__,
             detail=str(exc)[:280] if not isinstance(exc, subprocess.CalledProcessError)
             else exc.stderr.decode(errors="replace")[:280]))
    finally:
        docker("rm", "-f", name)
    print(key, status, flush=True)
    return status


def main():
    p = argparse.ArgumentParser()
    p.add_argument("dataset", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--concurrency", type=int, default=3)
    p.add_argument("--image", default="officeval-lab:noble-v1")
    p.add_argument("--after-single", type=Path)
    p.add_argument("--ten-task-context-ablation", action="store_true")
    args = p.parse_args()
    if args.after_single:
        while not (args.after_single / "execution-counts.json").exists():
            time.sleep(8)
    cfg = {}
    for line in Path(".env").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith(("LLM_BASE_URL=", "LLM_MODEL=", "LLM_API_KEY=")):
            k, v = line.split("=", 1)
            cfg[k] = v.strip().strip("\"'")
    tasks = [f"officeval_{i:03}" for i in range(1, 101)]
    assert sorted(p.stem for p in (args.dataset / "tasks").glob("*.json")) == tasks
    if args.ten_task_context_ablation:
        if not args.after_single:
            p.error("ablation requires the baseline prefix")
        tasks = tasks[4::10]
    image = docker("image", "inspect", "--format={{.Id}}", args.image)
    image.check_returncode()
    image = image.stdout.decode().strip()
    args.output.mkdir(parents=True, exist_ok=False)
    dump(args.output / "manifest.json", dict(tasks=tasks, image=image, model=cfg["LLM_MODEL"],
         stages=STAGES, cap=11, arm="retained_context" if args.ten_task_context_ablation else
         "stall_delegation" if args.after_single else "single_controller",
         baseline=str(args.after_single) if args.after_single else None,
         protocol="custom_lab_v3_live_tmpfs_not_official_codex",
         harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    with concurrent.futures.ThreadPoolExecutor(args.concurrency) as pool:
        statuses = list(pool.map(lambda key: solve(args.dataset, args.output, key, cfg, image,
                     args.after_single, args.ten_task_context_ablation), tasks))
    dump(args.output / "execution-counts.json", {s: statuses.count(s) for s in set(statuses)})


if __name__ == "__main__":
    main()
