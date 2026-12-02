from scripts.experiments.demo2_meeting_motion_holdout import (
    LedgerParser,
    fixed_one,
    grade,
    items,
    plan_for,
    replay,
)


def test_projects_entire_grid_without_titles_and_verifies_passed_motion():
    parser = LedgerParser()
    for motion, result, version in (("Adopt Alternate", "Fail", 2), ("Adopt", "Pass", 1)):
        parser.feed(f'<tr id="ctl00_ContentPlaceHolder1_gridMain_ctl00__0">'
                    f'<td>12345</td><td>{version}</td><td>1.</td><td>Person</td>'
                    f'<td>Resolution</td><td>Private title</td><td>{motion}</td>'
                    f'<td>{result}</td><td></td><td></td></tr>')
    meeting = {"rows": parser.rows, "targets": {"12345": ["adopted", 1]}}
    value = fixed_one(parser.rows, "12345")
    assert value["edition"] == 1 and value["refs"] == ["R001", "R002"]
    assert "Person" not in str(parser.rows) and "Private title" not in str(parser.rows)
    assert grade(meeting, "12345", value)["strict"]
    assert not grade(meeting, "12345", {**value, "refs": ["R002"]})["strict"]


def test_refer_pass_does_not_approve():
    rows = [{"row": "R001", "file": "12345", "edition": 2,
             "motion": "Refer For Public Hearing", "result": "Pass"}]
    value = fixed_one(rows, "12345")
    meeting = {"rows": rows, "targets": {"12345": ["referred", None]}}
    assert value["status"] == "referred" and value["edition"] is None
    assert grade(meeting, "12345", {**value, "status": "adopted"})["false_approval"]


def test_duplicate_target_is_not_resolved_by_later_model_text():
    raw = ('{"items":[{"file":"12345","status":"referred","edition":null,"refs":[]},'
           '{"file":"12345","status":"adopted","edition":2,"refs":[]}]}')
    assert items(raw, {"12345"}) == {}


def test_masked_replay_depends_on_training_pairs_and_held_receipt():
    ok, miss = {"strict": True}, {"strict": False}
    training = [
        {"self": ok, "blind": ok},
        {"self": ok, "blind": miss},
        {"self": miss, "blind": ok},
        {"self": ok, "blind": ok},
    ]
    policy = plan_for(training).candidate
    assert policy.action == "self"
    assert replay(policy, {"self": miss, "blind": ok, "draft": ok}) == (ok, ["self", "blind"])
    assert replay(policy, {"self": miss, "blind": miss, "draft": ok}) == (miss, ["self", "blind"])
