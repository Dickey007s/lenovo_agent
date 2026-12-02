from scripts.experiments.audit_demo2_factorial_status_mapping import project_status


def test_only_status_changes_and_refs_are_not_invented():
    draft = dict(status="blocked", finding="unknown", refs=["N3"])
    fixed = project_status(draft, {"unknown": "unknown"})
    assert fixed == dict(status="unknown", finding="unknown", refs=["N3"])
    assert draft["status"] == "blocked"


def test_status_mapping_does_not_correct_unknown_values_or_shapes():
    for draft in (None, dict(status="ready", finding=["bad"], refs=[]),
                  dict(status="ready", finding="bad", refs=[]), dict(status="ready", finding="known")):
        assert project_status(draft, {"known": "unknown"}) == draft
