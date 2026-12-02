import json
from copy import deepcopy

import pytest

from scripts.experiments.demo2_exception_register import MANIFEST, grade
from scripts.experiments.demo2_equal_calls import ARMS
from scripts.experiments.replay_demo2_manifest_v2 import ROOT, digest


@pytest.mark.parametrize("meeting", json.loads(MANIFEST.read_bytes())["meetings"], ids=lambda m: m["id"])
def test_boundary_and_evidence(meeting):
    old, new = meeting["variants"]
    def draft(v):
        return {"rows":[{"id":k,"status":"待确认" if k in meeting["pending"] else "生效","refs":["D0",source]}
                        for k,source in meeting["local"].items() if k not in v["withdrawn"]]}
    assert grade(draft(old), meeting, old)["usable"]
    assert grade(draft(new), meeting, new)["usable"]
    assert grade(draft(old), meeting, new)["revived"] == sorted(new["withdrawn"])
    assert grade(draft(new), meeting, old)["missing"] == sorted(new["withdrawn"])
    bad = deepcopy(draft(new))
    bad["rows"][0]["refs"] = ["D0","D0"]
    assert grade(bad, meeting, new)["semantic"] and not grade(bad, meeting, new)["usable"]
    bad["rows"].append(bad["rows"][0])
    assert not grade(bad, meeting, new)["semantic"]
    bad=draft(new)
    pending=next(r for r in bad["rows"] if r["status"]=="待确认")
    pending["status"]="生效"
    assert grade(bad, meeting, new)["wrong_status"] == [pending["id"]]
    assert not grade(None, meeting, new)["readable"]


def test_archived_receipts_reproduce_without_provider():
    evidence = ROOT / "docs/evidence"
    freeze = json.loads((evidence/"DEMO2-EXCEPTION-REGISTER-FREEZE-20261122.json").read_bytes())
    rows = json.loads((evidence/"DEMO2-EXCEPTION-REGISTER-ROWS-20261122.json").read_bytes())
    assert freeze["digest"] == digest(freeze["manifest"])
    cases = {(m["id"],i): (m,v) for m in freeze["manifest"]["meetings"]
             for i,v in enumerate(m["variants"],1)}
    assert len(rows) == len(cases)*len(ARMS)
    assert {(r["meeting"],r["variant"],r["arm"]) for r in rows} == {
        (m,v,a) for m,v in cases for a in ARMS}
    for row in rows:
        assert len(row["calls"]) == 3 and all(c["tokens"] > 0 for c in row["calls"])
        assert grade(row["output"],*cases[row["meeting"],row["variant"]]) == row["score"]
