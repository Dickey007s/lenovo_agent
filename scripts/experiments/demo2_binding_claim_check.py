"""Direct check of scope-binding claims on fixed candidate proposals, not model extraction."""
import argparse
import json
from pathlib import Path

from services.api.app.application import minutes_splitter as ms

A = "从《灯光单》摘录开灯时间。"
B = "从《布置表》列出布展窗口。"
C = "从《仓单》核对箱数。"
COUNTED = "交付时，前两项合成一份布场摘要"
NAMED = "场务只验收一份包含开灯时间和布展窗口的摘要"
EXPECTED = sorted([sorted([A,B]),[C]])

# Each proposal is evaluated under the same two-recipient contract.
CASES = [
    ("counted_correct", COUNTED, [A,B],[C],""),
    ("reversed_members", COUNTED, [B,A],[C],""),
    ("named_correct", NAMED, [A,B],[C],""),
    ("wrong_counted_member", COUNTED, [B,C],[A],""),
    ("one_missing_member", COUNTED, [A],[C],""),
    ("member_also_ordered", COUNTED, [A,B],[C,A],""),
    ("unmentioned_member", COUNTED, [A,"从工单确认载重。"],[C],""),
    ("missing_other_delivery", COUNTED, [A,B],[],""),
    ("wrong_named_member", NAMED, [A,C],[B],""),
    ("preface_before_list", COUNTED, [A,B],[C],"主持人：先确认收件范围。"),
]


def evaluate(case):
    name, agreement, members, extras, preface = case
    text = "\n".join(filter(None, ["会务记录",preface,A,B,C,agreement+"；箱数另交仓库。"]))
    blocks = ms._current_sections(text)
    group = dict(title="布场摘要", instruction="准备只读布场摘要", source_quote=agreement, member_quotes=members)
    other = [dict(title="另交事项",instruction="另行核对"+q,source_quote=q,member_quotes=[]) for q in extras]
    raw = dict(todos=[group,*other])
    quotes = [agreement,*members,*extras]
    anchored = all(text.count(q)==1 and any(k=="ordinary" and q in b for k,b in blocks) for q in quotes)
    # Gold checks which source clauses belong to each delivery. Order is not business meaning.
    correct = sorted(members)==sorted([A,B]) and sorted(extras)==[C]
    try:
        todo = ms._parse_model_output(raw,text,blocks)
        notes = ms._human_notes(raw,text,blocks)
        bound = ms._bind_deliveries(raw,ms._separate_lists(todo,notes,text),notes,text,blocks)
        projected = [t.member_quotes or [t.source_quote] for t in bound]
    except ms.MinutesSplitError as e:
        return dict(case=name,correct_proposal=correct,unique_quotes=anchored,accepted=False,
                    output_groups=None,reason=str(e))
    return dict(case=name,correct_proposal=correct,unique_quotes=anchored,accepted=True,
                output_groups=projected,partition_matches=sorted(sorted(g) for g in projected)==EXPECTED)


def report():
    rows = [evaluate(c) for c in CASES]
    def tally(key):
        return {label:sum(r["correct_proposal"]==want and r[key]==got for r in rows)
                for label,want,got in [("correct_accept",True,True),("correct_reject",False,False),
                                        ("false_accept",False,True),("false_reject",True,False)]}
    return dict(input_kind="constructed proposals, two intended recipients, no model or Run",
                expected_groups=EXPECTED,counts={k:tally(k) for k in ("unique_quotes","accepted")},rows=rows)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_output",type=Path)
    args = parser.parse_args()
    result=report()
    with args.new_output.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
    print(result["counts"])
