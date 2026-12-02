from scripts.experiments.demo2_full_minutes_repair import extend,field,focus,parse,public,score
from scripts.experiments.audit_demo2_full_minutes_repair import delta


def test_no_label_leak_and_real_sentence_identity():
    x={"sentenceId":0,"displayText":"Answer.","speakerFaceId":2,"question":{"answerSpan":[9]}}
    assert public([x])==[(0,"2","Answer.")]
    for bad in ([True],[3],[1,1],["1"]):
        assert parse({"answers":{"A":bad}},"A",3) is None
    assert parse({"answers":{"A":[]}},"A",3)=={"A":[]}
    assert parse({"answers":{"A":[],"B":[]}},"A",3) is None
    assert field(None,[])["exact"]==0
    assert field([],[])["exact"]==1


def test_extension_and_question_local_scoring():
    rows=[(0,"A","Question?"),(1,"B","Decision."),(2,"B","Reason."),(3,"B","Next?"),(4,"C","Other.")]
    a={"A":[],"B":[1]}
    assert focus(a,rows)=="B"
    assert extend(a["B"],rows)==[1,2]
    assert extend([3],rows)==[3]
    assert score(a,{"A":[],"B":[1,2]})["packet"]==0
    assert score({**a,"B":[1,2]},{"A":[],"B":[1,2]})["packet"]==1
    assert delta([1,4],[1,2,3],[1,2])==dict(added_right=1,added_wrong=1,dropped_right=0,dropped_wrong=1)
