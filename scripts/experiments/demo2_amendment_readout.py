"""Recompute outputs and compare the two joint outcomes from a frozen replay."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from .demo2_amendment_pairs import BASE, FIELD, FULL, REVIEWS, VERSIONS, merge, packet, review_messages, score, valid_row, write
from .demo2_split_exception import messages
from .replay_demo2_manifest_v2 import digest


def diagnosis(m, v, row, arm, draft):
    p = packet(m, v)
    out = row["out"]
    # Separate sensitivity analysis; never replace the frozen primary verdict.
    wanted = {"M"} if v == "before" else {"M", "V"}
    joined = False
    if isinstance(out, dict) and set(out) == set(p["fields"]) and all(
            valid_row(out[k], opts, p["records"]) for k, opts in p["fields"].items()):
        joined = (all(f["value"] for f in score(m, v, out)["fields"].values()) and
                  set(out["content"]["refs"]) | set(out["entry"]["refs"]) == wanted and
                  "M" in out["content"]["refs"] and
                  (v == "before" or "V" in out["entry"]["refs"]))
    redundant = (arm in ("serial", "blind") and isinstance(row.get("patch"), dict)
                 and set(row["patch"]) == {"content", "entry"} and
                 isinstance(draft, dict) and row["patch"]["content"] == draft.get("content"))
    return joined, redundant


def bounded_entry(p, draft, reply):
    """No labels: a reviewer may change one field, never erase an available draft."""
    if not isinstance(draft, dict) or set(draft) != set(p["fields"]):
        return draft, "no_base"
    if not isinstance(reply, dict) or set(reply) not in ({"entry"}, {"entry", "content"}):
        return draft, "outside_scope"
    if "content" in reply and reply["content"] != draft["content"]:
        return draft, "neighbor_changed"
    if not valid_row(reply["entry"], p["fields"]["entry"], p["records"]):
        return draft, "invalid_entry"
    return dict(content=draft["content"], entry=reply["entry"]), "adopted"


def readout(folder):
    freeze = json.loads((folder / "freeze.json").read_bytes())
    for name, expected in freeze["modules_sha256"].items():
        if sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() != expected:
            raise ValueError("Frozen inputs or generator changed")
    if freeze["prompts"] != [BASE, FULL, FIELD] or freeze["chosen_arm"] != "draft":
        raise ValueError("Incorrect protocol")
    families = freeze["spec"]["meetings"]
    if freeze["spec"] != json.loads(Path(__file__).with_name("demo2_amendment_pairs.json").read_bytes()):
        raise ValueError("Frozen specification mismatch")
    totals = {}
    bounded = {a: dict(passed=0, rescued=0, spoiled=0, disposition={}) for a in REVIEWS}
    for a in ("draft", *REVIEWS):
        totals[a] = dict(passed=0, values=0, false_approval=0, state_pair=0, wording_pair=0,
                         rescued=0, spoiled=0, calls=0, tokens=0, missing_usage=0,
                         joint_evidence_diagnostic=0, repeated_unchanged_neighbor=0)
    for m in families:
        by_version = {}
        for v in VERSIONS:
            p = packet(m, v)
            r = json.loads((folder / f"{m['meeting']}-{v}.json").read_bytes())
            if (r["meeting"], r["version"]) != (m["meeting"], v) or set(r["arms"]) != set(totals):
                raise ValueError("Incomplete or permuted route pairing")
            draft = r["arms"]["draft"]["out"]
            by_version[v] = {}
            for arm, t in totals.items():
                row = r["arms"][arm]
                out = draft if arm == "draft" else (row["patch"] if arm == "self" else merge(draft, row["patch"]))
                msgs = messages(BASE, p) if arm == "draft" else review_messages(p, draft, arm)
                s = score(m, v, out)
                if (out != row["out"] or s != row["score"] or row["call"]["input_digest"] != digest(msgs)):
                    raise ValueError("Recorded input, output or grade mismatch")
                ok = s["passed"]
                by_version[v][arm] = ok
                t["passed"] += ok
                t["values"] += all(f["value"] for f in s["fields"].values())
                t["false_approval"] += s["false_approval"]
                initial = r["arms"]["draft"]["score"]["passed"]
                t["rescued"] += ok and not initial
                t["spoiled"] += initial and not ok
                joined, redundant = diagnosis(m, v, row, arm, draft)
                t["joint_evidence_diagnostic"] += joined
                t["repeated_unchanged_neighbor"] += redundant
                if arm != "draft":
                    kept, why = bounded_entry(p, draft, row["patch"])
                    b = bounded[arm]
                    b["disposition"][why] = b["disposition"].get(why, 0) + 1
                    good = score(m, v, kept)["passed"]
                    b["passed"] += good
                    b["rescued"] += good and not initial
                    b["spoiled"] += initial and not good
                calls = [row["call"]] + ([r["arms"]["draft"]["call"]] if arm != "draft" else [])
                t["calls"] += len(calls)
                t["tokens"] += sum(c.get("tokens") or 0 for c in calls)
                t["missing_usage"] += sum(c.get("tokens") is None for c in calls)
        for a, t in totals.items():
            t["state_pair"] += by_version["before"][a] and by_version["after"][a]
            t["wording_pair"] += by_version["after"][a] and by_version["reworded"][a]
    return dict(meetings=len(families), policy=freeze["chosen_arm"], routes=totals,
                posthoc_bounded_entry=bounded,
                distinct_requests=sum(t["calls"] for t in totals.values())-len(REVIEWS)*totals["draft"]["calls"],
                distinct_tokens=sum(t["tokens"] for t in totals.values())-len(REVIEWS)*totals["draft"]["tokens"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("new_output", type=Path)
    a = p.parse_args()
    data = readout(a.folder)
    write(a.new_output, data)
    print(json.dumps(data, indent=2))
