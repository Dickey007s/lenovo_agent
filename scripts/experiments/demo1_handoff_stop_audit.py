"""Production Analyst and source resolver on the frozen D1 handoff exercise, not a live Run."""
import asyncio
import argparse
import hashlib
import inspect
import json
from datetime import datetime, timezone
from pathlib import Path

from services.api.app.application.harness_runtime import (
    HarnessModelError, HarnessPlan, HarnessRuntime, OpenAICompatibleHarnessAnalyst,
)
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

SOURCE = ROOT / "docs/设计方案/用户验收/三场景竞品同题-v1/受试材料.md"
REFS = ["forte-1111111111111111", "forte-2222222222222222"]


def materials():
    section = SOURCE.read_text(encoding="utf8").split("## 核对交接日期\n",1)[1].split("\n## ",1)[0]
    goal = next(s.removeprefix("任务：") for s in section.splitlines() if s.startswith("任务："))
    rule = next(s.split("“",1)[1].split("”",1)[0] for s in section.splitlines() if s.startswith("第一份记录"))
    cases = {}
    for s in section.splitlines():
        if s.startswith("| D1-"):
            case, record = [v.strip() for v in s.strip("|").split("|")]
            cases[case] = (goal,rule,record.replace("／","\n"))
    if set(cases) != {"D1-A","D1-B","D1-C"}:
        raise ValueError("Frozen participant exercise changed")
    cases["priority"] = ("核对 R7 批次中文版交接日期，指出当前排期及依据。",
        rule, "R7 中文版变更单：原周二排期已作废，正式改至周三。")
    return cases


def inputs(case):
    goal,rule,record=case
    files=[dict(file_ref=ref, kind="text", text=line, truncated=False)
           for ref,line in zip(REFS,[rule,record],strict=True)]
    plan=HarnessPlan(summary="核对交接日期",selection_reason="核对排期和交接记录",
        units=[dict(unit_id="handoff",title="查交接日期",objective=goal,
                    input_file_refs=REFS,tool="compare_sources")])
    return goal,plan,files


def check_output(result, files):
    resolution=HarnessRuntime._resolve_evidence_anchors(result,files)
    kept=resolution.result.findings if resolution.result else []
    return dict(summary=result.summary, proposed_questions=[
        f.review.question for f in result.findings if f.review and f.review.requires_human_decision],
        findings=[dict(title=f.title, fact=f.fact_summary or f.detail,
            excerpts=[dict(file_ref=a.file_ref,role=a.role,excerpt=a.excerpt) for a in f.evidence_anchors],
            locations=[dict(role=r.role,status=r.status) for r in f.evidence_resolutions],
            human_question=f.review.question if f.review and f.review.requires_human_decision else None)
            for f in kept], any_kept=bool(kept),
        has_business_question=any(f.review and f.review.requires_human_decision for f in kept))


async def run():
    cfg=load_env()
    analyst=OpenAICompatibleHarnessAnalyst(base_url=cfg["LLM_BASE_URL"],api_key=cfg["LLM_API_KEY"],
        model=cfg["LLM_MODEL"])
    cases=materials()
    root=ROOT/"outputs/research"/("demo1-handoff-stop-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True,exist_ok=False)
    def write(name,obj):
        with (root/name).open("x",encoding="utf8") as f:
            json.dump(obj,f,ensure_ascii=False,indent=2)
    write("freeze.json",dict(cases=cases,model=analyst.model,source_digest=digest(SOURCE.read_text(encoding="utf8")),
        analyst_sha256=hashlib.sha256(inspect.getsource(type(analyst).analyze).encode()).hexdigest(),
        expected={"D1-A":"business decision","D1-B":"no business decision; English record not a Chinese date",
        "D1-C":"business conflict; ambiguous generic quote alone must not admit a decision; paragraph-specific quotes may locate",
        "priority":"no business decision; Wednesday overrides Tuesday"},sampling="two rounds, second in reverse order"))
    for rep,order in enumerate([list(cases),list(reversed(cases))],1):
        for name in order:
            goal,plan,files=inputs(cases[name])
            try:
                result=await analyst.analyze(instruction=goal,plan=plan,files=files)
                row=dict(case=name,repeat=rep,parsed=True,**check_output(result,files))
            except HarnessModelError as exc:
                row=dict(case=name,repeat=rep,parsed=False,called=exc.called,failure=exc.failure_kind)
            write(f"{name}-{rep}.json",row)
            print(name,rep,row.get("has_business_question"),row.get("failure"),flush=True)
    print(root,flush=True)


def contrast(first,second):
    snapshots = [json.loads((p/"freeze.json").read_bytes()) for p in (first,second)]
    for key in ("cases","model","source_digest","expected","sampling"):
        if snapshots[0][key] != snapshots[1][key]:
            raise ValueError(f"Unmatched {key}")
    stages = {}
    for name,path in [("original",first),("candidate",second)]:
        runs = []
        for cond in snapshots[0]["cases"]:
            for rep in [1,2]:
                r = json.loads((path/f"{cond}-{rep}.json").read_bytes())
                if (cond,rep) != (r["case"],r["repeat"]):
                    raise ValueError("Mismatched run identity")
                runs.append(r)
        stages[name]=runs
    return dict(materials=snapshots[0],candidate_analyst_sha256=snapshots[1]["analyst_sha256"],
                receipts=stages)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contrast",nargs=2,type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    if args.contrast and args.out:
        with args.out.open("x",encoding="utf8") as stream:
            json.dump(contrast(*args.contrast),stream,ensure_ascii=False,indent=2)
    elif args.contrast or args.out:
        parser.error("--contrast and --out belong together")
    else:
        asyncio.run(run())
