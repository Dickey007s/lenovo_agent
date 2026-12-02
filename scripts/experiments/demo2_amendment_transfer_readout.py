"""Independently replay live choices, reference closure, scores and call accounting."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .demo2_amendment_pairs import BASE, REVIEWS, VERSIONS, packet, review_messages, score, write
from .demo2_amendment_readout import bounded_entry
from .demo2_amendment_transfer import SPEC, dispatch, stand_alone
from .demo2_split_exception import messages
from .replay_demo2_manifest_v2 import digest


def readout(folder):
    get = lambda name: json.loads((folder / name).read_bytes())
    f = get("freeze.json")
    if f["spec"] != json.loads(SPEC.read_bytes()) or any(
            sha256(SPEC.with_name(n).read_bytes()).hexdigest() != h for n, h in f["sha256"].items()):
        raise ValueError("Freeze mismatch")
    totals = {a: Counter() for a in ("draft", "local", *REVIEWS, "policy")}
    choices = Counter()
    actual = Counter()
    for m in f["spec"]["meetings"]:
        versions = {}
        for v in VERSIONS:
            prefix = m["meeting"]+"-"+v
            c, result = get(prefix+"-choice.json"), get(prefix+".json")
            p, draft = packet(m, v), c["draft"]
            route, reason = dispatch(p, draft)
            choices[reason] += 1
            if ((c["route"], c["reason"]) != (route,reason)
                    or c["call"]["input_digest"] != digest(messages(BASE, p))):
                raise ValueError("Recorded choice does not match available draft")
            out = dict(draft=draft, local=stand_alone(p, draft))
            calls = {"draft": c["call"]}
            for a in REVIEWS:
                row = result["shadows"][a]
                kept, why = bounded_entry(p, draft, row["patch"])
                if why != row["disposition"] or row["call"]["input_digest"] != digest(review_messages(p, draft, a)):
                    raise ValueError("Shadow input or adoption mismatch")
                out[a] = stand_alone(p, kept)
                calls[a] = row["call"]
            out["policy"] = out[route]
            scores = {a:score(m, v, x) for a,x in out.items()}
            if out != result["out"] or scores != result["scores"]:
                raise ValueError("Output or verdict mismatch")
            versions[v] = {a:s["passed"] for a,s in scores.items()}
            for call in calls.values():
                actual.update(calls=1,tokens=call.get("tokens") or 0,missing=int(call.get("tokens") is None))
            for a,s in scores.items():
                arm = route if a=="policy" else a
                used = [c["call"]] + ([calls[arm]] if arm in REVIEWS else [])
                totals[a].update(passed=int(s["passed"]), values=int(all(vv["value"] for vv in s["fields"].values())),
                    false_approval=int(s["false_approval"]), calls=len(used), tokens=sum(x.get("tokens") or 0 for x in used),
                    rescue_vs_local=int(s["passed"] and not scores["local"]["passed"]),
                    spoil_vs_local=int(not s["passed"] and scores["local"]["passed"]))
        for a,t in totals.items():
            t.update(state_pair=int(versions["before"][a] and versions["after"][a]),
                     wording_pair=int(versions["after"][a] and versions["reworded"][a]))
    return dict(meetings=len(f["spec"]["meetings"]),actual=actual, live_choices=choices,routes=totals)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("new_output",type=Path)
    a=p.parse_args()
    data=readout(a.folder)
    write(a.new_output,data)
    print(json.dumps(data,indent=2))
