"""Offline upper bounds for routing several confirmed to-dos under one shared budget."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path


def options(batch, arms, *, uniform=False):
    """Minimum cost per exact number delivered, with no free unattempted to-do."""
    if not batch or not arms or len(set(arms)) != len(arms):
        raise ValueError("Need distinct routes and a nonempty batch")
    if uniform:
        fronts = [options(batch, [a]) for a in arms]
        return {n: min(f[n] for f in fronts if n in f) for n in set().union(*fronts)}
    frontier = {0: (0, ())}
    for todo in batch:
        after = {}
        for a in arms:
            obs = todo["routes"][a]
            cost, passed = obs["tokens"], obs["passed"]
            if type(cost) is not int or cost <= 0 or type(passed) is not bool:
                raise ValueError("Invalid observed cost or verdict")
            for n, (spent, choices) in frontier.items():
                k = n + int(passed)
                entry = (spent + cost, choices + (a,))
                if k not in after or entry < after[k]:
                    after[k] = entry
        frontier = after
    return frontier


def frontier_table(batch, baselines):
    fronts = {
        "uniform_nonisolated": options(batch, baselines, uniform=True),
        "uniform_all": options(batch, [*baselines, "isolated"], uniform=True),
        "adaptive_nonisolated": options(batch, baselines),
        "adaptive_all": options(batch, [*baselines, "isolated"]),
    }
    caps = sorted({0} | {cost for f in fronts.values() for cost, _ in f.values()})
    rows = []
    for cap in caps:
        scores = {key: max((k for k, (cost, _) in f.items() if cost <= cap), default=None)
                  for key, f in fronts.items()}
        if not rows or scores != rows[-1]["delivered"]:
            rows.append(dict(from_inclusive=cap, delivered=scores))
    for ix, r in enumerate(rows):
        r["to_exclusive"] = rows[ix+1]["from_inclusive"] if ix+1 < len(rows) else None
    return dict(tasks=[f"{t['case']}-{t['variant']}" for t in batch], intervals=rows,
                cheapest_for_each_exact_count={key: {n: dict(tokens=cost, routes=routes)
                    for n, (cost, routes) in sorted(f.items())} for key, f in fronts.items()})


def analyze(data, groups=("equal_including_direct", "holdout")):
    result = {}
    for group in groups:
        cohort = data[group]
        families = {}
        for t in cohort["entries"]:
            variants = families.setdefault(t["case"], {})
            if t["variant"] in variants or set(t["routes"]) != {*cohort["baselines"], "isolated"}:
                raise ValueError("Duplicate variant or incomplete pairing")
            variants[t["variant"]] = t
        if len(families) != 3 or any(set(v) != {1, 2} for v in families.values()):
            raise ValueError("Expected three task families, each with two alternatives")
        batches = itertools.product(*[[families[f][v] for v in (1, 2)] for f in sorted(families)])
        result[group] = [frontier_table(b, cohort["baselines"]) for b in batches]
    return result


def supplemented(archive, directory):
    from .demo2_holdout_self_check import CRITIQUE, REVISE, digest, pair_inputs, score
    from .demo2_route_headroom import analyze as pair_routes

    spec = json.loads(Path(__file__).with_name("demo2_rework_holdout.json").read_bytes())
    freeze = json.loads((directory / "freeze.json").read_bytes())
    if (freeze["archive_digest"], freeze["model"], freeze["prompts"]) != (
            digest(archive), archive["model"], digest([CRITIQUE, REVISE])):
        raise ValueError("Supplement does not match the original cohort")
    new = []
    for case, v, gold, direct, history in pair_inputs(archive, spec):
        r = json.loads((directory / f"{case['id']}-{v}.json").read_bytes())
        if (r["case"], r["variant"], r["arm"]) != (case["id"], v, "full_history"):
            raise ValueError("Incorrect case identity")
        if (not 2 <= len(r["calls"]) <= 3 or r["calls"][0] != direct["calls"][0]
                or r["calls"][1]["input_digest"] != digest(history)
                or r["score"] != score(r["answer"], case["fields"], gold)):
            raise ValueError("Unmatched draft, prompt or final verdict")
        new.append(r)
    return pair_routes(archive["rows"] + new, spec, ("direct", "full_history", "serial"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("paired_evidence", type=Path)
    p.add_argument("new_output", type=Path)
    p.add_argument("--self-check", nargs=2, type=Path, metavar=("ARCHIVE", "RECEIPTS"))
    args = p.parse_args()
    raw = args.paired_evidence.read_bytes()
    data = json.loads(raw)
    groups = ["equal_including_direct", "holdout"]
    if args.self_check:
        original, receipts = args.self_check
        if original.name != data["holdout_input"]:
            raise ValueError("Wrong holdout archive")
        checked = supplemented(json.loads(original.read_bytes()), receipts)
        old = data["holdout"]
        baseline = {(e["case"], e["variant"]): e["routes"] for e in old["entries"]}
        if baseline != {(e["case"], e["variant"]): {a: m for a, m in e["routes"].items()
                        if a != "full_history"} for e in checked["entries"]}:
            raise ValueError("Old and new baseline receipts differ")
        groups.append("holdout_with_self_check")
        data[groups[-1]] = checked
    out = dict(source_sha256=hashlib.sha256(raw).hexdigest(), scope="retrospective_synthetic_batches",
               batches=analyze(data, groups))
    if args.self_check:
        out["supplement"] = dict(directory=receipts.name, archive=original.name, entries=checked["entries"])
    with args.new_output.open("x", encoding="utf8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
