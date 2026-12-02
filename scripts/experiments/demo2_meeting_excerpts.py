"""Read-only HTTP extraction audit. Count located action lines separately from finished-work intrusions."""
import argparse
import hashlib
import json
import re
from pathlib import Path

import httpx

SPEC = Path(__file__).with_name("demo2_meeting_excerpts.json")


def material(blocks, names):
    lines, sections = {}, []
    for name in names:
        block = blocks[name]
        sections.append(block["heading"]+"\n\n"+"\n".join(("- " if block["bulleted"] else "")+s for s in block["lines"]))
        lines.update({f"{name}:{i}":s for i,s in enumerate(block["lines"],1)})
    return "\n\n".join(sections), lines


def assess(todos, lines, expected):
    found, matches = set(), []
    for item in todos:
        q = re.sub(r"\s+", "", item["source_quote"])
        candidates = [k for k,s in lines.items() if q and q in re.sub(r"\s+", "",s)]
        witness = candidates[0] if len(candidates)==1 else None
        if witness:
            found.add(witness)
        matches.append(witness)
    return dict(proposed=len(todos), distinct_expected=len(found & set(expected)), expected=len(expected),
                matching_lines=matches, missing=sorted(set(expected)-found),
                nonagenda_candidates=sum(k is not None and k not in expected for k in matches),
                unlocated_candidates=matches.count(None))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("api",help="Local base URL or 'in-process' for the current checkout")
    p.add_argument("new_report",type=Path)
    p.add_argument("--model-repeats",type=int,choices=range(4),default=0)
    a=p.parse_args()
    spec=json.loads(SPEC.read_bytes())
    if a.new_report.exists():
        raise FileExistsError(a.new_report)
    rows=[]
    if a.api == "in-process":
        from fastapi.testclient import TestClient
        from services.api.app.main import app
        transport = TestClient(app)
        url = "/v1/harness/minutes/split"
    else:
        transport = httpx.Client(timeout=90,trust_env=False)
        url = a.api.rstrip("/")+"/v1/harness/minutes/split"
    with transport as client:
        for c in spec["cases"]:
            notes, lines=material(spec["blocks"],c["blocks"])
            for i in range(1+a.model_repeats):
                record=dict(case=c["id"],requested="rules" if i==0 else "model-enabled",repeat=i or 1)
                try:
                    r=client.post(url,json={"minutes":notes,"simulated":i==0})
                    record["http"]=r.status_code
                    r.raise_for_status()
                    body=r.json()
                    record.update(method=body["method"],todos=body["todos"],audit=assess(body["todos"],lines,c["expected"]))
                except (httpx.HTTPError,ValueError,KeyError) as e:
                    record["error"]=type(e).__name__
                rows.append(record)
                print(c["id"],record["requested"],record.get("method"),record.get("audit",record.get("error")),flush=True)
    with a.new_report.open("x",encoding="utf-8") as f:
        json.dump(dict(scope="line_membership_not_semantic_completion",spec_sha256=hashlib.sha256(SPEC.read_bytes()).hexdigest(),rows=rows),
                  f,ensure_ascii=False,indent=2)


if __name__=="__main__":
    main()
