from scripts.experiments import demo2_meetingbank_review as study
from scripts.experiments.audit_demo2_meetingbank_review import evaluate, contrast
from scripts.experiments.demo2_meetingbank_patch import patch


def test_crossed_conditions_keep_the_same_record():
    c={"draft":{"1":"decision"},"blocks":["old","new","other"],"focus":[0],"topic":"handoff"}
    base=study.frames(c)
    for scope in ("local","full"):
        retained=study.review(base,c,"keep_"+scope,{"labels":{"1":"more"}})
        fresh=study.review(base,c,"fresh_"+scope,None)
        assert retained[:-2]==fresh[:-1]==base
        assert retained[-1]==fresh[-1] and retained[-2]["role"]=="assistant"
    assert study.labels({"labels":{"1":"more","2":"injected"}},c["draft"]) is None


def test_patching_missing_source_is_not_an_extra_reader():
    c={"draft":{"1":"venue opens on day 20"},"blocks":["venue opens","fee 20","venue opens day 20"],
       "focus":[0],"off_window":["20"]}
    assert patch(c)==2 and study.route({"1":"pass"},c["off_window"])=="keep_full"
    assert study.route({"1":"flag","2":"pass"},[])=="fresh_local"
    assert study.route(None,[])=="stop_invalid"


def test_more_invalid_and_false_accepts_have_different_business_meanings():
    gold={"1":"flag","2":"pass"}
    a=evaluate({"1":"more","2":"flag"},gold)
    b=evaluate({"1":"pass","2":"pass"},gold)
    assert a["more"]==a["false_return"]==b["miss"]==1
    assert (a["miss"],b["more"],a["exact"],b["exact"])==(0,0,0,0)
    assert evaluate(None,gold)["invalid"]==2
    effect=contrast([{"blind":b,"retain":a}],"blind","retain")
    assert (effect["delta_more"],effect["delta_miss"],effect["rescued"])==(-1,1,0)
