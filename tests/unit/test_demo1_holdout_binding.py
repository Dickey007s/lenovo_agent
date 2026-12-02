import json

from scripts.experiments.demo1_holdout_binding import ask, bind, cases, forecast, oracle


def fabricate(case):
    scopes = case["packet"]["规范标识"]
    rows = []
    for r in oracle(case["facts"]):
        scope = next(k for k, s in scopes.items() if tuple(s.values()) ==
                     (r.scope.object_id, r.scope.batch, r.scope.edition, r.scope.field))
        rows.append(dict(id=r.record_id, scope=scope, source=r.source, quote=r.quote,
                         value=r.value, approval=r.approval, replaces=list(r.replaces)))
    return {"records": rows}


def test_gold_fields_reproduce_frozen_expected_and_never_enter_requests():
    examples = list(cases())
    assert len(examples) == 7
    for case in examples:
        result = forecast(case, {"extract": json.dumps(fabricate(case)), "direct": "{}"})
        assert result["ideal_ok"] and result["shadow_ok"] and result["exact_binding"]["exact"]
        assert "p_new" not in ask(case, "extract")[-1]["content"]
        assert '"expected"' not in ask(case, "direct")[-1]["content"]


def test_real_quote_with_right_date_but_wrong_scope_is_not_exact_binding():
    case = next(c for c in cases() if c["id"] == "f43_target")
    patch = fabricate(case)
    patch["records"][0]["quote"] = case["packet"]["资料"]["f_sep"]["内容"].splitlines()[0]
    review = forecast(case, {"extract": json.dumps(patch), "direct": "{}"})
    assert review["shadow_ok"] and not review["exact_binding"]["exact"]
    assert review["exact_binding"]["missing"] == review["exact_binding"]["extra"] == 1


def test_bound_value_must_exist_in_exact_unique_line():
    case = next(c for c in cases() if c["id"] == "pycon_poster")
    patch = fabricate(case)
    patch["records"][1]["value"] = "2025-08-18"
    assert bind(json.dumps(patch), case["packet"]) is None
    review = forecast(case, {"extract": json.dumps(patch), "direct": "{}"})
    assert review["shadow"] is None and not review["shadow_ok"]
