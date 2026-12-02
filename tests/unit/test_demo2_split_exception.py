import asyncio
import json

import pytest

from scripts.experiments.demo2_split_blind_packets import allocate
from scripts.experiments.demo2_split_exception import ARMS, CASES, route, score, summary

PAIRS = json.loads(CASES.read_bytes())["pairs"]


@pytest.mark.parametrize("case", PAIRS, ids=lambda c: c["id"])
def test_scoring_requires_applicable_exception_and_sources(case):
    fields = case["fields"]
    changed = sum(a != b for a, b in zip(*(v["values"] for v in case["variants"]), strict=True))
    assert changed == 1
    for gold in case["variants"]:
        result = {"items": {f: {"value": opts[gold["values"][i]], "refs": gold["required"][i]}
                            for i, (f, opts) in enumerate(fields.items())}}
        assert score(result, fields, gold)["deliverable"]
        field = next(f for f, row in result["items"].items() if "S4" in row["refs"])
        result["items"][field]["refs"] = [r for r in result["items"][field]["refs"] if r != "S4"]
        scores = score(result, fields, gold)
        assert scores["all_values"] and not scores["deliverable"]
        assert not score(None, fields, gold)["deliverable"]


@pytest.mark.parametrize("arm", ARMS)
def test_route_source_visibility_and_no_gold(arm):
    seen = []

    async def call(msg):
        data = json.loads(msg[-1]["content"])
        seen.append(data)
        assert not {"required", "optional", "values", "variants"} & data.keys()
        return None, {"note": list(data["sources"])}, {"tokens": 12}

    case = PAIRS[0]
    _, receipts = asyncio.run(route(call, arm, case, case["variants"][0]))
    assert len(receipts) == len(seen) == (1 if arm == "direct" else 3)
    assert set(seen[-1]["sources"]) == {"S1", "S2", "S3", "S4", "S5"}
    if arm != "direct":
        assert set(seen[0]["sources"]) == {"S1", "S2"}
        assert set(seen[1]["sources"]) == {"S3", "S4", "S5"}
        assert ("prior_note" in seen[1]) == (arm == "serial")
        assert len(seen[-1]["notes"]) == 2


def test_pairing_counts_opposite_directions_and_preserves_failures():
    rows = [{"case": "x", "variant": j, "arm": arm, "score": {"all_values": True,
             "deliverable": (arm == "isolated") == bool(j)}, "calls": [{}]}
            for j in range(2) for arm in ARMS]
    out = summary(rows[::-1])
    assert out["isolated_vs"]["serial"] == {"rescued": 1, "lost": 1, "tied": 0}
    assert out["routes"]["direct"]["missing_usage"] == 2


def test_blind_assignments_cover_all_outputs_without_showing_contrastive_twins():
    assignments = list(allocate(PAIRS, "fixed"))
    assert len({(c, v, a) for _, _, c, v, a in assignments}) == len(assignments) == 18
    for form in range(1, 7):
        group = [r for r in assignments if r[0] == form]
        assert len({r[2] for r in group}) == 3
        assert {r[4] for r in group} == set(ARMS)
