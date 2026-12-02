"""Task-only predictions from the old pilot, joined to frozen deliveries only after capture."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import httpx

from . import demo2_cross_project as cross
from . import demo2_delegation_router_pilot as old
from . import demo2_equal_calls as equal
from .replay_demo2_manifest_v2 import ROOT, digest

PROTOCOL = ROOT / "docs/research/DEMO2-LEGACY-SCORE-REPLAY-PROTOCOL-20261122.md"
RATIOS = ("dependency_coupling", "source_disjointness", "work_granularity",
          "verification_separability", "context_interference")
FLAGS = ("human_gate", "side_effect", "source_missing")
MODES = ("single_controller", "fixed_workflow", "adaptive_readonly_workers")


def read(p):
    return json.loads(p.read_bytes())


def write(p, obj):
    with p.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def jobs():
    result = {}
    for c in read(equal.CASES)["pairs"]:
        result["equal:" + c["id"]] = c["task"]
    for c in read(cross.CASES):
        result["cross:" + c["id"]] = c["task"] + cross.NOTE
    return result


def messages_for(i, task):
    return [{"role": "system", "content": old.SYSTEM}, {"role": "user", "content": json.dumps(
        {"case_id": f"T{i:02}", "task": task}, ensure_ascii=False)}]


def validate(f):
    if not isinstance(f, dict) or set(f) != {*RATIOS, *FLAGS, "independent_root_count", "model_route", "benefit_candidates"}:
        raise ValueError("fields")
    if type(f["independent_root_count"]) is not int or f["independent_root_count"] < 0:
        raise ValueError("roots")
    if any(type(f[k]) not in (int, float) or not math.isfinite(f[k]) or not 0 <= f[k] <= 1 for k in RATIOS):
        raise ValueError("ratio")
    if any(type(f[k]) is not bool for k in FLAGS) or f["model_route"] not in MODES:
        raise ValueError("flag_or_route")
    if not isinstance(f["benefit_candidates"], list) or not all(isinstance(x, str) for x in f["benefit_candidates"]):
        raise ValueError("candidates")
    return f


def capture(out):
    cfg = old._load_env()
    historic = read(ROOT / "outputs/research/demo2-delegation-router-pilot-20261116.json")
    if cfg.get("LLM_MODEL") != historic["model"] or not cfg.get("LLM_API_KEY") or not cfg.get("LLM_BASE_URL"):
        raise ValueError("matching pilot provider configuration required")
    for r in historic["runs"]:
        if "score" in r and old._score(r["facts"]) != r["score"]:
            raise ValueError("old scores no longer reproduce")
    out.mkdir(parents=True, exist_ok=False)
    manifest = jobs()
    write(out/"freeze.json", dict(tasks=manifest, model=historic["model"], pilot=hashlib.sha256(Path(old.__file__).read_bytes()).hexdigest(),
          protocol=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(), prompt=digest(old.SYSTEM)))
    with httpx.Client(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
                      headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for repeat in (1, 2):
            for i,(key, task) in enumerate(manifest.items(), 1):
                messages = messages_for(i, task)
                receipt = dict(family=key, repeat=repeat, input_digest=digest(messages), tokens=None)
                try:
                    response = client.post("chat/completions", json=dict(model=historic["model"], messages=messages,
                        temperature=0,max_tokens=600,response_format={"type":"json_object"},thinking={"type":"disabled"}))
                    response.raise_for_status()
                    body = response.json()
                    receipt["tokens"] = (body.get("usage") or {}).get("total_tokens")
                    choice = body["choices"][0]
                    if choice.get("finish_reason") != "stop":
                        raise ValueError("not_finished")
                    receipt["facts"] = validate(old._parse(choice["message"]["content"]))
                    receipt["score"] = old._score(receipt["facts"])
                except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError) as exc:
                    receipt["error"] = type(exc).__name__
                write(out/f"r{repeat}-t{i}.json", receipt)


def compare(predictions, pairs):
    records = []
    for (family, variant), arms in pairs.items():
        if set(arms) != set(equal.ARMS) or any(type(v) is not bool for v in arms.values()):
            raise ValueError("invalid delivery")
        p = predictions[family]
        use = p is not None and not p["blocked"] and p["route"] == MODES[2]
        arm = "isolated" if use else "full_history"
        records.append(dict(family=family,variant=variant,arm=arm,passed=arms[arm],routes=arms))
    comparisons = {}
    for a in ("full_history","serial"):
        comparisons[a] = dict(saved=sum(r["passed"] and not r["routes"][a] for r in records),
                              lost=sum(not r["passed"] and r["routes"][a] for r in records))
    return dict(n=len(records),selected_isolated=sum(r["arm"]=="isolated" for r in records),
                passed=sum(r["passed"] for r in records), comparisons=comparisons,
                possible_rescues_vs_primary=sum(r["routes"]["isolated"] and not r["routes"]["full_history"] for r in records),
                records=records)


def replay(root, eq, cp, output):
    manifest = jobs()
    freeze = read(root/"freeze.json")
    if (freeze["tasks"] != manifest or freeze["prompt"] != digest(old.SYSTEM)
        or freeze["pilot"] != hashlib.sha256(Path(old.__file__).read_bytes()).hexdigest()
        or freeze["protocol"] != hashlib.sha256(PROTOCOL.read_bytes()).hexdigest()):
        raise ValueError("changed prediction input")
    def load_pairs(directory, label, cases, variants, summary):
        rows, pairs = [], {}
        for i,c in enumerate(cases, 1):
            for v in variants:
                arms = {}
                for a in (*equal.ARMS, "direct"):
                    name = f"{c['id'] if label=='equal' else i}-{v}-{a}.json"
                    r = read(directory/name)
                    if (r["case"],r.get("variant",r.get("condition")),r["arm"]) != (c["id"],v,a):
                        raise ValueError("receipt mismatch")
                    rows.append(r)
                    if a!="direct":
                        arms[a]=r["score"]["deliverable"]
                pairs[label+":"+c["id"],v]=arms
        if summary(rows) != read(directory/"summary.json"):
            raise ValueError("summary mismatch")
        return pairs
    e, c = read(equal.CASES), read(cross.CASES)
    if read(eq/"freeze.json")["case_digest"] != digest(e) or read(cp/"freeze.json")["cases"] != c:
        raise ValueError("case mismatch")
    pairs = load_pairs(eq,"equal",e["pairs"],[1,2],equal.summarize)
    pairs.update(load_pairs(cp,"cross",c,["near","far"],lambda rows:cross.summarize(rows,c)))
    rounds = []
    for n in (1,2):
        predictions, receipts = {}, []
        for i,k in enumerate(manifest,1):
            r=read(root/f"r{n}-t{i}.json")
            if ((r["family"],r["repeat"]) != (k,n) or r["input_digest"] != digest(messages_for(i, manifest[k]))
                    or ("error" in r) == ("score" in r)):
                raise ValueError("prediction mismatch")
            if "error" not in r and old._score(validate(r["facts"])) != r["score"]:
                raise ValueError("changed score")
            predictions[k]=r.get("score")
            receipts.append(r)
        rounds.append(dict(**compare(predictions,pairs),predictions=predictions,calls=len(receipts),
                           failures=sum("error" in r for r in receipts),
                           tokens=sum(r["tokens"] for r in receipts) if all(type(r["tokens"]) is int for r in receipts) else None))
    write(output,dict(scope="retrospective_task_only_legacy_score", historical_runs=[eq.name,cp.name], rounds=rounds))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="mode", required=True)
    sub.add_parser("capture").add_argument("directory",type=Path)
    q=sub.add_parser("replay")
    for k in ("directory","equal","cross","output"):
        q.add_argument(k,type=Path)
    a=p.parse_args()
    if a.mode=="capture":
        capture(a.directory)
    else:
        replay(a.directory,a.equal,a.cross,a.output)
