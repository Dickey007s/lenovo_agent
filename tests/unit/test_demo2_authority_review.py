from scripts.experiments import demo2_authority_review as r
from scripts.experiments.demo2_authority_transfer import certificate, correct


def test_same_vote_but_different_body():
    body = {"status":"approved","refs":["P530","P531"]}
    rec = r.assess({"cologne":body},"psf",False)["cologne"]
    assert rec["false_approval"] and not rec["strict"]
    body["status"]="other_body"
    assert not r.assess({"cologne":body},"psf",False)["cologne"]["strict"]
    body["refs"].append("P529")
    assert r.assess({"cologne":body},"psf",False)["cologne"]["strict"]


def test_missing_vote_and_schema_failures_do_not_turn_green():
    old={"bylaw":{"status":"approved","refs":["A61","A131"]},"pres_team":{"status":"open","refs":["A187"]}}
    assert not r.valid({"items":old},old,{"A61":"","A187":""}).get("bylaw")
    assert r.assess(old,"asf",True)["bylaw"]["false_approval"]
    new=r.patch(old,{},"bylaw")
    assert "bylaw" not in new and old["pres_team"]==new["pres_team"] and "bylaw" in old


def test_certificate_does_not_jump_over_next_motion_or_across_headings():
    doc={"h":"5 Votes taken by PSF Work Groups","m":"RESOLVED, fund Rome",
         "next":"RESOLVED, fund Berlin","vote":"Approved on November 19."}
    assert certificate(doc,"Rome") is None
    assert certificate(doc,"Berlin")=={"status":"other_body","refs":["h","next","vote"]}
    assert certificate(dict(h="6 Resolutions Passed by the PSF Board",m="RESOLVED, fund Rome",
                            sub="7 Other Business",vote="Approved, 6-0-0."),"Rome") is None


def test_newer_report_needs_its_own_decision_and_actor():
    assert not correct({"status":"other_body","refs":["P529","D497","D499"]})
    assert not correct({"status":"approved","refs":["D487","D497","D499"]})
    assert correct({"status":"other_body","refs":["D487","D497","D499"]})
