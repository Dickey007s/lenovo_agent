"""Offline verification of the paired route responses against original source rows."""
import argparse
import json
from pathlib import Path

from . import demo2_agenda_intake_gate as gate
from . import demo2_intake_obligation_graph as graph


def load(p):
    return json.loads(p.read_bytes())


def audit(sources, final, initial, screenshots):
    for name,f,gold,when in (("first","minutes.html",gate.base.GOLD,"现在"),
                             ("second","second.html",graph.SECOND,"届时")):
        blocks=graph.sections(sources/f,name)
        index=graph.index(blocks)
        truth=graph.expected(index,gold,when)
        expected=[index[r]["text"] for r in truth]
        browser=load(screenshots[name]/"response.json")
        assert browser["method"]=="model" and load(screenshots[name]/"checks.json")==dict(fits=True,starts=0)
        assert (screenshots[name]/"confirmation.png").stat().st_size>1000
        for arm in ("provider","rules","browser"):
            if arm=="browser":
                now,later=browser["current"],browser["later"]
            else:
                r=load(final/f"{name}-{arm}.json")
                data=r["data"]
                assert r["http"]==200 and data["method"]==("model" if arm=="provider" else "rules")
                now,later=[t["source_quote"] for t in data["todos"]],data["deferred_checks"]
                assert data["is_multi"]==(len(now)>=2)
                if name=="first":
                    for t,k in zip(data["todos"],truth,strict=True):
                        assert blocks[index[k]["topic"]].splitlines()[0] in t["instruction"]
                assert not data["human_followups"]
            assert now==(expected if name=="first" else [])
            assert [c["source_quote"] for c in later]==(expected if name=="second" else [])
            for check,k in zip(later,truth if name=="second" else [],strict=True):
                assert check["topic_quote"]==blocks[index[k]["topic"]].splitlines()[0]
                assert check["trigger_quote"]=="毕业时" and check["trigger_quote"] in check["source_quote"]
                assert "instruction" not in check
    for arm in ("rules","provider"):
        assert load(final/f"openEuler-{arm}.json")["http"]==422
        assert len(load(initial/f"openEuler-{arm}.json")["data"]["todos"])==(8 if arm=="rules" else 0)
    print("Verified exact current rows, topic contexts, later triggers, both browser captures and retained transfer failure.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("sources","final","initial","desktop","mobile"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    audit(a.sources,a.final,a.initial,{"first":a.desktop,"second":a.mobile})
