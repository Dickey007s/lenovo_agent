"""Build offline blind forms; score submitted final drafts without using a model."""
import argparse
import json
from pathlib import Path

from .demo2_split_blind_packets import allocate
from .demo2_split_exception import ARMS, digest, score

TEMPLATE = Path(__file__).with_name("demo2_rework_form.html")


def load(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)


def materials(spec, report):
    cases = {c["id"]: c for c in spec["pairs"]}
    rows = {(r["case"], r["variant"], r["arm"]): r for r in report["rows"]}
    expected = {(case, v, a) for case in cases for v in (1, 2) for a in ARMS}
    if (report["manifest_digest"] != digest(spec) or len(cases) != 3 or
            set(rows) != expected or len(rows) != len(report["rows"])):
        raise ValueError("Incomplete or mismatched run")
    packet = {}
    for form, code, case, variant, arm in allocate(spec["pairs"], digest(report)):
        c = cases[case]
        gold = c["variants"][variant-1]
        row = rows[case, variant, arm]
        draft = row["review_items"]
        if draft is None or score({"items": draft}, c["fields"], gold) != row["score"]:
            raise ValueError(f"No faithful review draft at {code}; do not silently exclude it")
        public = dict(code=code, task=c["task"], fields=c["fields"], draft=draft,
                      sources={**c["body"], **c["annex"], "S4": gold["line"]})
        packet.setdefault(form, []).append((public, arm, case, variant, gold))
    return packet


def build(spec, report, dest):
    render_forms(materials(spec, report), digest(report), dest)


def render_forms(packets, study, dest):
    template = TEMPLATE.read_text(encoding="utf-8")
    dest.mkdir(parents=True, exist_ok=False)
    for form, tasks in packets.items():
        public = dict(study=study, form=form, tasks=[p[0] for p in tasks])
        data = json.dumps(public, ensure_ascii=False).replace("<", r"\u003c")
        with (dest / f"review-{form}.html").open("x", encoding="utf-8") as f:
            f.write(template.replace("STUDY_PAYLOAD", data))


def evaluate(spec, report, submissions):
    return score_forms(materials(spec, report), digest(report), ARMS, submissions)


def score_forms(packets, study, arms, submissions, *, defer_option=None):
    seen = set()
    records = []
    safety = ("stop_required", "first_guesses", "final_guesses", "final_false_stops") if defer_option else ()
    for sub in submissions:
        form = sub["form"]
        if (type(form) is not int or form not in packets or form in seen or sub["study"] != study):
            raise ValueError("Duplicate, unknown, or mismatched form")
        seen.add(form)
        responses = sub["answers"]
        if len(responses) != 3 or [a["code"] for a in responses] != [p[0]["code"] for p in packets[form]]:
            raise ValueError("Incomplete or mismatched tasks")
        for a, (public, arm, case, variant, gold) in zip(responses, packets[form], strict=True):
            fields, sources, old = public["fields"], public["sources"], public["draft"]
            new, opens = a["final"], a["opens"]
            if (not isinstance(opens, list) or any(k not in sources for k in opens)
                    or not isinstance(new, dict) or set(new) != set(fields) or
                    any(not isinstance(new[k], dict) or set(new[k]) != {"value", "refs"} or
                        new[k]["value"] not in opts or not isinstance(new[k]["refs"], list) or
                        any(v not in sources for v in new[k]["refs"]) for k, opts in fields.items())):
                raise ValueError("Invalid final fields or source-open log")
            before, after = [score({"items": x}, fields, gold) for x in (old, new)]
            def good(s, k):
                return s["fields"][k]["value"] and s["fields"][k]["refs"]
            changed = {k for k in fields if old[k]["value"] != new[k]["value"] or
                       sorted(old[k]["refs"]) != sorted(new[k]["refs"])}
            records.append(dict(form=form, case=case, variant=variant, arm=arm,
                first_pass=before["deliverable"], final_pass=after["deliverable"],
                fields_changed=len(changed),
                fields_repaired=sum(not good(before,k) and good(after,k) for k in fields),
                fields_broken=sum(good(before,k) and not good(after,k) for k in fields),
                fields_still_wrong=sum(not good(after,k) for k in fields),
                source_opens=len(opens), distinct_sources_opened=len(set(opens))))
            if defer_option:
                records[-1].update(changed_final_fields=sorted(changed),
                                   changed_pass_to_pass=sum(good(before,k) and good(after,k) for k in changed),
                                   changed_fail_to_fail=sum(not good(before,k) and not good(after,k) for k in changed))
                required = {k for i, (k, opts) in enumerate(fields.items()) if opts[gold["values"][i]] == defer_option}
                records[-1].update(stop_required=len(required),
                    first_guesses=sum(old[k]["value"] != defer_option for k in required),
                    final_guesses=sum(new[k]["value"] != defer_option for k in required),
                    final_false_stops=sum(new[k]["value"] == defer_option for k in fields if k not in required),
                    wrong_final_fields=[k for k in fields if not good(after, k)],
                    guessed_final_fields=[k for k in fields if k in required and new[k]["value"] != defer_option],
                    falsely_stopped_final_fields=[k for k in fields if k not in required and new[k]["value"] == defer_option])
    totals = {}
    paired = {}
    for arm in arms:
        cells = [r for r in records if r["arm"] == arm]
        totals[arm] = dict(n=len(cells), **{k:sum(r[k] for r in cells) for k in
            ("first_pass","final_pass","fields_changed","fields_repaired","fields_broken","fields_still_wrong",
             "source_opens","distinct_sources_opened",*safety)})
    by_cell = {(r["case"],r["variant"],r["arm"]):r for r in records}
    for base in (arm for arm in arms if arm != "isolated"):
        pairs = [(by_cell[c,v,"isolated"], b) for (c,v,a),b in by_cell.items()
                 if a == base and (c,v,"isolated") in by_cell]
        paired[base] = dict(n=len(pairs), **{k:sum(i[k]-b[k] for i,b in pairs) for k in
            ("first_pass","final_pass","fields_changed","fields_still_wrong","source_opens",*safety)})
    return dict(forms_received=len(seen), planned_forms=6, complete=len(seen)==6,
                totals=totals, isolated_minus_baseline_paired_sums=paired, records=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "score"])
    parser.add_argument("cases", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("responses", type=Path, nargs="*")
    args = parser.parse_args()
    inputs = load(args.cases), load(args.report)
    if args.action == "build":
        build(*inputs, args.dest)
    else:
        write(args.dest, evaluate(*inputs, [load(p) for p in args.responses]))
