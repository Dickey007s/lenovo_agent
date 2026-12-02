"""Count manually scored first answers. Never treat rehearsal as participant data."""

import argparse
from collections import Counter
import csv
import json
import re


FIELDS = {
    "done": ("done_stage", "done_actor", "done_basis"),
    "stop": ("stop_stage", "stop_reason", "stop_next"),
}
ANSWERS = {"ok", "wrong", "unsure", "omitted"}
FLAGS = ("help_done", "help_stop", "receipt_as_delegate", "implied_approved")
HEADER = ("reviewer", "form", "familiarity", "end", *FLAGS[:2], *FIELDS["done"], *FIELDS["stop"], *FLAGS[2:])


def read_rows(stream):
    reader = csv.DictReader(stream)
    if reader.fieldnames != list(HEADER):
        raise ValueError("CSV header must match the blank recording form")
    rows = []
    seen = set()
    for lineno, row in enumerate(reader, 2):
        if None in row or any(x is None for x in row.values()):
            raise ValueError(f"incomplete CSV row at line {lineno}")
        if not any(row.values()):
            continue
        reviewer = row["reviewer"]
        if re.fullmatch(r"p\d{2,6}", reviewer) is None or reviewer in seen:
            raise ValueError(f"missing, non-anonymous or repeated reviewer at line {lineno}")
        if row["form"] not in {"A", "B"} or row["familiarity"] not in {"first", "familiar"}:
            raise ValueError(f"unknown study group at line {lineno}")
        if row["end"] not in {"finished", "stopped"} or any(row[key] not in {"yes", "no"} for key in FLAGS):
            raise ValueError(f"invalid completion/help/critical flag at line {lineno}")
        for field in (*FIELDS["done"], *FIELDS["stop"]):
            row[field] = row[field] or "omitted"
            if row[field] not in ANSWERS:
                raise ValueError(f"unknown first answer at line {lineno}")
        if (row["receipt_as_delegate"] == "yes" and row["done_actor"] == "ok"
            or row["implied_approved"] == "yes" and all(row[f] == "ok" for f in FIELDS["stop"])):
            raise ValueError(f"critical error conflicts with an all-correct score at line {lineno}")
        seen.add(reviewer)
        rows.append(row)
    return rows


def summarize(rows):
    first = [row for row in rows if row["familiarity"] == "first"]
    any_help = [row for row in first if any(row[k] == "yes" for k in FLAGS[:2])]

    def okay(row, card):
        return row["help_" + card] == "no" and all(row[k] == "ok" for k in FIELDS[card])

    def describe(group):
        return dict(
            n=len(group),
            unfinished=sum(row["end"] == "stopped" for row in group),
            unaided_done=sum(okay(row, "done") for row in group),
            unaided_stop=sum(okay(row, "stop") for row in group),
            unaided_both=sum(row["end"] == "finished" and okay(row, "done") and okay(row, "stop") for row in group),
            first_answer_categories={k: dict(Counter(row[k] for row in group)) for k in (*FIELDS["done"], *FIELDS["stop"])},
            critical_flags={k: sum(row[k] == "yes" for row in group) for k in FLAGS[2:]},
        )

    return dict(
        state="awaiting_participants" if not first else "descriptive_only",
        returned=len(rows), first=describe(first), familiar=len(rows) - len(first), received_help=len(any_help),
        first_by_form={v: describe([row for row in first if row["form"] == v]) for v in ("A", "B")},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("response_csv")
    args = p.parse_args()
    with open(args.response_csv, encoding="utf-8-sig", newline="") as file:
        print(json.dumps(summarize(read_rows(file)), indent=2))
