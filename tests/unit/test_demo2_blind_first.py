import asyncio
import json

import pytest

from scripts.experiments.demo2_blind_first import ARMS, CASES, assess, public_case, seed, summary, trial


CASES_DATA = json.loads(CASES.read_bytes())["pairs"]


@pytest.mark.parametrize("case", CASES_DATA, ids=lambda c: c["id"])
def test_injection_changes_only_primary_value(case):
    for variant in case["variants"]:
        *_, rename = public_case(case, variant)
        a, b = (seed(case, variant, rename, c) for c in ("sound", "error"))
        x, y = (assess(d, case, variant, rename) for d in (a, b))
        assert x["deliverable"] and y["schema"] and not y["deliverable"]
        assert x["cells"][1] == y["cells"][1]
        assert not y["cells"][0]["value_ok"] and y["cells"][0]["refs"] == x["cells"][0]["refs"]


def fake_run(when, condition, fail=False):
    case = CASES_DATA[0]
    v = case["variants"][0]
    *_, rename = public_case(case, v)
    calls = []

    async def call(msg):
        calls.append(json.loads(msg[1]["content"]))
        return None, None if fail else seed(case, v, rename, "sound"), {"tokens": 10}
    row = asyncio.run(trial(call, case, v, condition, when))
    return dict(case=case["id"], variant=1, **row), calls


def test_only_first_step_has_different_information():
    _, a = fake_run("early", "error")
    _, b = fake_run("late", "error")
    assert a[0].pop("working_draft") == a[1]["working_draft"]
    assert a[0] == b[0] and a[1] == b[1]
    assert set(b[0]) == {"task", "fields", "sources"}
    assert set(b[1]["check"]["底色"]) == {"value", "refs"}


def test_invalid_step_is_retained_as_failure_and_not_retried():
    rows = [fake_run(when, cond, fail=cond == "error" and when == "early")[0] for cond, when in ARMS]
    by = summary(rows)
    assert by["error"]["arms"]["early"]["calls"] == 1
    assert by["error"]["arms"]["early"]["invalid_final"] == 1
    assert by["error"]["late_only"] == 1 and by["sound"]["ties"] == 1
    for bad in (rows[:-1], rows + rows[:1]):
        with pytest.raises(ValueError):
            summary(bad)
