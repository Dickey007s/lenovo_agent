"""Fixed-proposal contrast against the current location gate; zero model calls."""

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path

from services.api.app.application.harness_runtime import HarnessTaskResult

from .demo1_handoff_stop_audit import check_output, materials
from .demo1_scoped_stop import Record, Scope, decide
from .demo2_long_document import save


TARGET = Scope("交接说明", "R7", "中文版", "交接日")


def cases():
    old = materials()
    base = Record("base", TARGET, "周二", "schedule", old["D1-A"][1])
    clash = Record("handoff", TARGET, "周三", "handoff", old["D1-A"][2])
    other = replace(clash, scope=replace(TARGET, edition="英文版"), quote=old["D1-B"][2])
    corrected = replace(clash, record_id="change", quote=old["priority"][2], replaces=("base",))
    next_change = Record("change2", TARGET, "周四", "amendment", "R7 中文版第二次变更单：已确认，周三作废，周四生效。",
                         replaces=("change",))
    sibling = replace(next_change, replaces=("base",))
    copied = old["D1-C"][2]
    loose_quote = replace(clash, quote="R7 中文版交接在周三。")
    exact_quote = replace(clash, quote=copied.splitlines()[0])
    same_value = replace(clash, value="周二", quote="交接联第一段：R7 中文版交接在周二。")

    def trial(key, records, expected, *, override=None, required=("schedule", "handoff"), role="contradiction"):
        sources = {r.source: r.quote for r in records}
        sources.update(override or {})
        return dict(id=key, records=records, sources=sources, required=required, role=role, expected=expected)

    yield trial("two_current", (base, clash), "business_conflict")
    yield trial("two_current_mislabeled", (base, clash), "business_conflict", role="observed")
    yield trial("wrong_edition", (base, other), "resolved")
    yield trial("repeated_quote", (base, loose_quote), "source_location", override={"handoff": copied})
    yield trial("paragraph_specific_quote", (base, exact_quote), "business_conflict", override={"handoff": copied})
    yield trial("confirmed_supersession", (base, corrected), "resolved")
    yield trial("unapproved_supersession", (base, replace(corrected, approval="not_confirmed")), "unverified_change")
    yield trial("missing_required_document", (base,), "missing_fact")
    yield trial("supersession_chain", (base, corrected, next_change), "resolved")
    yield trial("two_amendments_same_predecessor", (base, corrected, sibling), "business_conflict")
    yield trial("missing_predecessor", (base, replace(corrected, replaces=("unknown",))), "unverified_change")
    yield trial("same_value", (base, same_value), "resolved")


def existing_gate(case):
    refs = {name: f"forte-{i:016x}" for i, name in enumerate(sorted(case["sources"]), 1)}
    files = [{"file_ref": refs[name], "kind": "text", "text": text} for name, text in case["sources"].items()]
    quotes = [{"file_ref": refs[r.source], "role": "observed" if i == 0 else case["role"],
               "label": r.record_id, "quote": r.quote} for i, r in enumerate(case["records"])]
    options = [dict(option_id=opt, label=val, meaning="核对口径", agent_next_step="定位材料",
                    next_instruction="按此口径复核") for opt, val in (("A", "口径一"), ("B", "口径二"))]
    finding = {
        "title": "核对交接日期", "detail": "有两种待复核口径。", "file_refs": list(refs.values()),
        "evidence_quotes": quotes, "review": dict(requires_human_decision=True, question="采用哪项安排？",
            why_human="模型提名，待事实校验。", options=options, recommended_option_id="A",
            recommendation_reason="固定对照", after_confirmation="只读核对"),
    }
    return check_output(HarnessTaskResult(summary="冻结模型提名", findings=[finding]), files)


def run():
    rows = []
    for case in cases():
        scoped = decide(TARGET, case["records"], case["sources"], required_sources=case["required"])
        baseline = existing_gate(case)
        rows.append(dict(id=case["id"], expected=case["expected"], scoped=asdict(scoped), baseline=baseline,
                         inputs={**case, "records": [asdict(r) for r in case["records"]]}))
    return dict(
        scope=asdict(TARGET), records=rows, model_calls=0,
        scope_exact=sum(r["expected"] == r["scoped"]["state"] for r in rows),
        location_gate_asks=[r["id"] for r in rows if r["baseline"]["has_business_question"]],
        location_gate_false_prompt=[r["id"] for r in rows if r["expected"] != "business_conflict"
                                    and r["baseline"]["has_business_question"]],
        location_gate_missed_conflict=[r["id"] for r in rows if r["expected"] == "business_conflict"
                                       and not r["baseline"]["has_business_question"]],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = run()
    save(args.destination, result)
    print(json.dumps({k: v for k, v in result.items() if k != "records"}, ensure_ascii=False, indent=2))
